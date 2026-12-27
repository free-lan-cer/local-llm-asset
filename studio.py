import json
import os
import sys
import queue
import time
import traceback
import webbrowser
import threading
import subprocess
import mimetypes
import psutil
import re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit


import engine
import resources
import avatar
from assets import STATE, DEFAULT, TYPES, AUDIO, MUSIC, STYLES, NEG, MAX_LYRICS, Spec, new_job, batch_jobs, create

HOST = '127.0.0.1'
PORT = 8765
BASE = f'http://{HOST}:{PORT}'
CONFIG = STATE/'config.json'
config = json.loads(CONFIG.read_text('utf8')) if CONFIG.exists() else dict(root=str(DEFAULT),presets={})
jobs = {}
pending = queue.Queue()
lock = threading.RLock()

health = dict(gemma=False,comfy=False,gpu='',free=0,total=0)
child = None
stopping = False
writing_lyrics = False


def save():
    tmp = CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(CONFIG)


def load():
    for path in sorted(STATE.glob('????????????????.json'),key=lambda f:(json.loads(f.read_text("utf8"))["created"],f.stat().st_mtime)):
        j = json.loads(path.read_text('utf8'))
        if j['id']==path.stem and Path(j['file']).is_file():
            jobs[j['id']] = j


def monitor():
    while True:
        tags = engine.available(engine.OLLAMA+'/api/tags')
        stats = engine.available(engine.COMFY+'/system_stats')
        device = (stats.get('devices') or [{}])[0]
        ready = False
        if device:
            ckpts = engine.available(engine.COMFY+'/models/checkpoints')
            ready = engine.CHECKPOINT in ckpts
        health.update(gemma=any(m['name']==engine.MODEL for m in tags.get('models',[])),
                      comfy=ready,gpu=device.get('name','').split('NVIDIA GeForce ')[-1].split(' :')[0],
                      total=round(device.get('vram_total',0)/2**30,1),
                      free=round(device.get('vram_free',0)/2**30,1))
        time.sleep(5)


def work():
    while True:
        j = pending.get()
        with lock:
            if j['status']!='queued':
                continue
            j['status']='running'
        try:
            create(j, lambda s:j.update(stage=s))
        except Exception as exc:
            traceback.print_exc()
            j.update(status='error',stage=str(exc)[:480] or '생성 실패')
        if pending.empty() and engine.available(engine.COMFY+'/system_stats'):
            try:
                engine.call(engine.COMFY+'/free',dict(unload_models=True,free_memory=True),raw=True)
            except Exception:
                traceback.print_exc()


def select_folder():
    import tkinter as tk
    from tkinter import filedialog
    window = tk.Tk()
    window.withdraw()
    window.attributes('-topmost',True)
    try:
        return filedialog.askdirectory(parent=window,title='에셋을 저장할 폴더 선택',mustexist=True)
    finally:
        window.destroy()


def post(route,data):
    global stopping, writing_lyrics
    if route=='/api/lyrics':
        spec = Spec.model_validate(data)
        if spec.kind!='music':
            raise ValueError('음악 설명을 입력해 주세요.')
        with lock:
            if stopping or writing_lyrics or any(j['status'] in ('queued','running') for j in jobs.values()):
                raise ValueError('현재 생성이 끝난 뒤 가사를 만들어 주세요.')
            writing_lyrics = True
        try:
            result = engine.gemma(
                f'{spec.prompt}\nDuration {spec.music_seconds or 120:g} seconds',
                'Write original singable lyrics in the requested language, default Korean. '
                'Use short lines with [Verse] and [Chorus] tags. Fit the duration. '
                'Use no existing songs, quotations or commentary. Return JSON with lyrics.',
                {'type':'object','properties':{'lyrics':{'type':'string'}},'required':['lyrics']},
                spec.seed or 0, context=8192, output_tokens=2048)
        finally:
            with lock:
                writing_lyrics = False
        lyrics = result['lyrics'].strip()
        if not lyrics or len(lyrics)>MAX_LYRICS:
            raise ValueError('가사 길이를 확인해 주세요.')
        return {'lyrics':lyrics}
    if route=='/api/music-plan':
        from music_plan import make_plan
        spec = Spec.model_validate(data)
        if spec.kind not in MUSIC or spec.music_model=='stable_audio':
            raise ValueError('ACE-Step 음악 설정이 필요합니다.')
        return make_plan(new_job(spec,config['root'])['spec'])
    if route=='/api/avatar/export':
        spec=avatar.Avatar.model_validate(data)
        return avatar.export(spec,Path(config['root']))
    if route=='/api/avatar/open':
        path=Path(config['root'])/'avatar'
        if path.is_dir() and path.resolve().parent==Path(config['root']).resolve():
            os.startfile(str(path))
            return {'ok':True}
        raise ValueError('아바타를 먼저 저장하세요.')
    if route=='/api/pick':
        result = subprocess.run([sys.executable,'-c','from studio import select_folder; print(select_folder())'],
                                env=dict(os.environ,PYTHONUTF8='1'),cwd=engine.ROOT,encoding='utf8',
                                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise ValueError('폴더 선택기를 실행할 수 없습니다. 경로를 직접 입력하세요.')
        return dict(path=result.stdout.strip())
    if route=='/api/open':
        path = Path(jobs[data['id']]['file']).parent if data.get('id') else Path(config['root'])
        if path.is_dir() and path.drive and len(path.drive)==2:
            os.startfile(str(path))
            return {'ok':True}
        raise ValueError('저장 폴더를 찾을 수 없습니다.')
    with lock:
        if stopping:
            raise ValueError('종료 중입니다.')
        if route in ('/api/jobs','/api/music-variant'):
            if writing_lyrics:
                raise ValueError('가사 작성이 끝난 뒤 생성해 주세요.')
            source = None
            if route=='/api/music-variant':
                source = jobs.get(data.get('id'))
                if not source or source['status']!='done' or not source['details'].get('music_plan'):
                    raise ValueError('완성된 ACE-Step 음악을 선택해 주세요.')
                for existing in jobs.values():
                    if existing.get('variant_of')==source['id'] and existing['status'] in ('queued','running'):
                        return {'ids':[existing['id']]}
                details = source['details']
                data = dict(source['spec'], count=1, music_compare=False,
                            seed=details.get('render_seed',source['spec']['seed']),
                            music_planner=not details['music_plan']['planner'])
            spec = Spec.model_validate(data)
            if pending.qsize()+spec.count>48:
                raise ValueError('대기열이 가득 찼습니다.')
            ids = []
            for j in batch_jobs(spec,config['root']):
                if source:
                    j['variant_of'] = source['id']
                jobs[j['id']] = j
                ids.append(j['id'])
                pending.put(j)
            return {'ids':ids}
        if route=='/api/cancel':
            j = jobs[data['id']]
            if j['status']!='queued':
                raise ValueError('대기 중인 작업만 취소할 수 있습니다.')
            j.update(status='cancelled',stage='취소됨')
        elif route=='/api/preset':
            name = str(data['name']).strip()
            if not 1<=len(name)<=48:
                raise ValueError('이름을 1~48자로 입력하세요.')
            if 'spec' not in data:
                config['presets'].pop(name,None)
            else:
                config['presets'][name] = Spec.model_validate(data['spec']).model_dump()
            save()
        elif route=='/api/root':
            path = Path(data['path'])
            if not path.is_absolute() or len(path.drive)!=2 or not path.is_dir() or len(path.resolve().drive)!=2:
                raise ValueError('이 PC에 있는 폴더를 선택해 주세요.')
            config['root'] = str(path.resolve())
            save()
        elif route=='/api/stop':
            if writing_lyrics or any(j['status'] in ('queued','running') for j in jobs.values()):
                raise ValueError('생성이 끝난 뒤 종료해 주세요.')
            stopping = True
            threading.Timer(.6,server.shutdown).start()
        else:
            raise ValueError('잘못된 요청입니다.')
        return {'ok':True}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,body,code=200,mime='application/json'):
        if not isinstance(body,bytes):
            body = json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8' if mime=='application/json' else mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store' if mime=='application/json' else 'private, max-age=0')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        return self.headers.get('Host')==f'{HOST}:{PORT}' and self.headers.get('Origin',BASE)==BASE

    def do_GET(self):
        if not self.valid():
            return self.send({},403)
        route = urlsplit(self.path).path
        if route=='/api/resources':
            with lock:
                running = sum(j['status']=='running' for j in jobs.values())
                queued = sum(j['status']=='queued' for j in jobs.values())
            return self.send(dict(resources.latest,running=running,queued=queued))
        if route=='/api/state':
            with lock:
                rows = [{k:v for k,v in j.items() if k!='details'} |
                        {'meta':{k:v for k,v in j.get('details',{}).items() if k in ('width','height','seconds','model','audio_issue','music_plan','quality')}}
                        for j in reversed(jobs.values())]
                return self.send(dict(**config,jobs=rows,health=health,styles=list(STYLES),
                                      kinds={**{k:v[0] for k,v in TYPES.items()},**AUDIO},negative=NEG))
        if route.startswith('/api/jobs/'):
            row = jobs.get(route.split('/')[-1])
            return self.send(row or {},200 if row else 404)
        if route in ('/avatar-cat.vrm','/avatar-human.vrm'):
            spec=avatar.Avatar(ears='cat' if route=='/avatar-cat.vrm' else 'human')
            return self.send(avatar.build(spec),mime='model/gltf-binary')
        if route=='/avatar':
            route='/avatar.html'
        if route in ('/','/app.js','/style.css','/logo.svg','/avatar.html','/avatar.css',
                     '/avatar.js','/three-vrm.js','/third-party.txt'):
            path = engine.ROOT/'web'/(route[1:] or 'index.html')
        elif re.fullmatch(r'/(file|thumb)/[a-f0-9]{16}',route):
            j = jobs.get(route.split('/')[-1])
            if not j or 'file' not in j:
                return self.send({},404)
            path = STATE/(j['id']+'.webp') if route.startswith('/thumb/') else Path(j['file'])
        else:
            return self.send({},404)
        if not path.is_file():
            return self.send({},404)
        mime = {'.js':'text/javascript','.ogg':'audio/ogg','.wav':'audio/wav','.webp':'image/webp',
                '.svg':'image/svg+xml','.html':'text/html; charset=utf-8'}.get(path.suffix) or mimetypes.guess_type(path)[0]
        self.send(path.read_bytes(),mime=mime)

    def do_POST(self):
        length = int(self.headers.get('Content-Length','0'))
        if not self.valid() or self.headers.get_content_type()!='application/json' or not 0 < length <= 256*1024:
            return self.send({},403)
        try:
            self.send(post(self.path,json.loads(self.rfile.read(length))))
        except Exception as exc:
            self.send(dict(error=str(exc)[:400]),400)


if __name__=='__main__':
    if sys.stdout is None:
        sys.stdout=sys.stderr=open(engine.RUN/'studio.log','a',encoding='utf8',buffering=1)
    if engine.available(BASE+'/api/state'):
        webbrowser.open(BASE)
        sys.exit()
    server = ThreadingHTTPServer((HOST,PORT),Handler)
    load()
    if not CONFIG.exists():
        DEFAULT.mkdir(exist_ok=True)
        save()
    child = engine.start_comfy()
    if not engine.available(engine.OLLAMA+'/api/tags'):
        try:
            subprocess.Popen(['ollama','serve'],env=dict(os.environ,OLLAMA_HOST='127.0.0.1:11434',
                             OLLAMA_NO_CLOUD='1'),creationflags=subprocess.CREATE_NO_WINDOW,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
        except OSError:
            pass
    for target in (resources.monitor_resources,monitor,work):
        threading.Thread(target=target,daemon=True).start()
    if '--no-browser' not in sys.argv:
        webbrowser.open(BASE)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        if child and child.poll() is None:
            # The Windows venv executable may be a launcher with a Python child.
            for proc in psutil.Process(child.pid).children(recursive=True):
                try:
                    proc.terminate()
                except psutil.NoSuchProcess:
                    pass
            if child.poll() is None:
                child.terminate()

