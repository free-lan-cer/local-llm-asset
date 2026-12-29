import json
import io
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
from urllib.parse import urlsplit, unquote


import engine
import image_reference
import music_reference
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
references = music_reference.library()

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


def connect_artwork(job, previous):
    """Resolve at execution time, so queued artwork can finish before its conversions."""
    spec = job['spec']
    if spec.get('image_reference') or spec['kind'] not in (*TYPES,'model'):
        return
    from image_plan import RENDER
    render = spec['kind']!='model' and (spec.get('render_3d') or RENDER.search(spec['prompt']))
    if not render and spec['kind']!='model':
        return
    key = ' '.join(spec['prompt'].split())
    for source in previous:
        if source['status']!='done' or source['root']!=job['root']:
            continue
        if not spec.get('auto_reference',True) and source['id']!=job.get('visual_source'):
            continue
        old = source['spec']
        if old['kind'] not in TYPES or ' '.join(old['prompt'].split())!=key:
            continue
        if (spec['kind']=='icon')!=(old['kind']=='icon'):
            continue
        details = source['details']
        plan = details.get('image_plan',{})
        # An intermediate is saved before legacy latent enlargement. Do not use
        # those older enlarged exports as inputs to another conversion.
        uid = details.get('base_image') or plan.get('original')
        if plan.get('extend_only'):
            uid = old.get('image_reference')
        if plan.get('medium')=='render':
            uid = uid or old.get('image_reference')
        if uid:
            if not image_reference.path(uid).is_file():
                continue
        elif plan.get('refined') or not Path(source['file']).is_file():
            continue
        else:
            try:
                with Path(source['file']).open('rb') as stream:
                    uid = image_reference.upload(stream,os.fstat(stream.fileno()).st_size)['id']
            except (OSError, ValueError):
                continue
        job.update(artwork_source=source.get('artwork_source',source['id']) if plan.get('medium')=='render' else source['id'])
        spec.update(image_reference=uid,render_3d=bool(render))
        return


def work():
    while True:
        j = pending.get()
        with lock:
            if j['status']!='queued':
                continue
            previous = [row for row in reversed(jobs.values()) if row['status']=='done']
            j['status']='running'
        try:
            connect_artwork(j,previous)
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


def save_model_view(uid, stream, length):
    from PIL import Image
    job = jobs.get(uid)
    if not job or job['status']!='done' or job['spec']['kind']!='model':
        raise ValueError('완성된 모델을 선택하세요.')
    if not 0<length<=20*1024*1024:
        raise ValueError('PNG 크기를 확인하세요.')
    folder = Path(job['root'])/'model'
    if folder.resolve().parent!=Path(job['root']).resolve() or not folder.is_dir():
        raise ValueError('모델 저장 폴더를 확인하세요.')
    with Image.open(io.BytesIO(stream.read(length)),formats=['PNG']) as frame:
        if max(frame.size)>2048 or frame.is_animated:
            raise ValueError('내보낼 수 있는 크기를 초과했습니다.')
        image = frame.convert('RGBA')
    target = folder/f'model_{uid}_view_{time.time_ns()}.png'
    with target.open('xb') as output:
        image.save(output,'PNG',compress_level=5)
    return dict(name=target.name)


def post(route,data):
    global stopping, writing_lyrics
    if route=='/api/lyrics':
        from music_arrangement import immediate_start, steady_texture
        from music_plan import SECTION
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
                'Fit the duration with distinct verses and a bridge. Use [Verse], [Chorus] and '
                '[Bridge] tags. Alternate line lengths and natural pauses. Keep a short hook, '
                'but vary surrounding lines and the final chorus ending. Avoid filler syllables. '
                'For longer songs include contrasting [Instrumental] breaks between sung sections. '
                'Use no existing songs, quotations or commentary. Return JSON with lyrics.',
                {'type':'object','properties':{'lyrics':{'type':'string'}},'required':['lyrics']},
                spec.seed or 0, context=8192, output_tokens=2048)
        finally:
            with lock:
                writing_lyrics = False
        lyrics = result['lyrics'].strip()
        if (lyrics and (spec.music_seconds or 120) >= 45 and spec.music_planner is not False
                and not spec.structure and not SECTION.search(spec.prompt)
                and not immediate_start(spec.prompt) and not steady_texture(spec.prompt)
                and not re.match(r'^\[intro\b', lyrics, re.I)):
            lyrics = '[Intro]\n\n' + lyrics
        if not lyrics or len(lyrics)>MAX_LYRICS:
            raise ValueError('가사 길이를 확인해 주세요.')
        return {'lyrics':lyrics}
    if route=='/api/music-reference/from-job':
        job = jobs.get(data.get('id'))
        if not job or job['status']!='done' or job['spec']['kind'] not in MUSIC:
            raise ValueError('완성된 음악을 선택해 주세요.')
        path = Path(job['file'])
        with path.open('rb') as stream:
            item = music_reference.upload(stream, path.stat().st_size, path.name)
        with lock:
            references[item['id']] = item
        return item
    if route=='/api/image-reference/from-job':
        job = jobs.get(data.get('id'))
        if not job or job['status']!='done' or job['spec']['kind'] not in TYPES:
            raise ValueError('보관함에서 완성된 그림을 선택해 주세요.')
        with Path(job['file']).open('rb') as stream:
            return image_reference.upload(stream, os.fstat(stream.fileno()).st_size)
    if route=='/api/music-plan':
        from music_arrangement import apply_score, cached_score
        from music_plan import make_plan
        spec = Spec.model_validate(data)
        if spec.kind not in MUSIC or spec.music_model=='stable_audio':
            raise ValueError('ACE-Step 음악 설정이 필요합니다.')
        settings = new_job(spec,config['root'])['spec']
        plan = make_plan(settings)
        score = cached_score(plan) if spec.ai else None
        if score is not None:
            plan['concept_reused'] = True
            apply_score(settings,plan,score)
        return plan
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
        if route=='/api/music-reference/delete':
            uid = data.get('id')
            path = music_reference.audio_path(uid)
            if any(j['status'] in ('running','queued') and j['spec'].get('reference_id')==uid
                   for j in jobs.values()):
                raise ValueError('이 음원을 사용하는 작업이 끝나면 삭제해 주세요.')
            path.unlink()
            path.with_suffix('.json').unlink(missing_ok=True)
            references.pop(uid, None)
            return {'ok':True}
        if route in ('/api/jobs','/api/music-variant'):
            if writing_lyrics:
                raise ValueError('가사 작성이 끝난 뒤 생성해 주세요.')
            source = None
            if route=='/api/music-variant':
                source = jobs.get(data.get('id'))
                if not source or source['status']!='done' or not source['details'].get('music_plan'):
                    raise ValueError('완성된 ACE-Step 음악을 선택해 주세요.')
                if source['spec'].get('reference_id') and source['spec'].get('reference_mode')=='cover':
                    raise ValueError('원곡 편곡은 새 시드로 재생성해 주세요.')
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

    def preview_reference(self, uid):
        try:
            path = music_reference.audio_path(uid)
            stream = path.open('rb')
        except (ValueError, OSError):
            return self.send({},404)
        with stream:
            size = os.fstat(stream.fileno()).st_size
            start, end = 0, size-1
            span = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range',''))
            if span:
                start = int(span[1])
                end = min(end, int(span[2] or end))
                if start > end:
                    return self.send({},416)
            self.send_response(206 if span else 200)
            if span:
                self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Type','audio/wav')
            self.send_header('Content-Length',str(end-start+1))
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            stream.seek(start)
            try:
                while stream.tell() <= end:
                    chunk = stream.read(min(128*1024, end+1-stream.tell()))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            except ConnectionError:
                pass  # Scrubbing or closing the player cancels the previous range.

    def do_GET(self):
        if not self.valid():
            return self.send({},403)
        route = urlsplit(self.path).path
        if re.fullmatch(r'/music-reference/[a-f0-9]{32}',route):
            return self.preview_reference(route.split('/')[-1])
        if re.fullmatch(r'/image-reference/[a-f0-9]{32}',route):
            path = image_reference.path(route.split('/')[-1])
            if not path.is_file():
                return self.send({},404)
            return self.send(path.read_bytes(),mime='image/png')
        if route=='/api/resources':
            with lock:
                running = sum(j['status']=='running' for j in jobs.values())
                queued = sum(j['status']=='queued' for j in jobs.values())
            return self.send(dict(resources.latest,running=running,queued=queued))
        if route=='/api/state':
            with lock:
                rows = [{k:v for k,v in j.items() if k!='details'} |
                        {'meta':{k:v for k,v in j.get('details',{}).items() if k in ('width','height','seconds','model','audio_issue','music_plan','quality','triangles','warning','base_image')}}
                        for j in reversed(jobs.values())]
                return self.send(dict(**config,jobs=rows,health=health,styles=list(STYLES),references=references,
                                      kinds={**TYPES,'model':'3D 모델',**AUDIO},negative=NEG))
        if route.startswith('/api/jobs/'):
            row = jobs.get(route.split('/')[-1])
            return self.send(row or {},200 if row else 404)
        if route in ('/avatar-cat.vrm','/avatar-human.vrm'):
            spec=avatar.Avatar(ears='cat' if route=='/avatar-cat.vrm' else 'human')
            return self.send(avatar.build(spec),mime='model/gltf-binary')
        if route=='/avatar':
            route='/avatar.html'
        if route in ('/','/app.js','/style.css','/logo.svg','/avatar.html','/avatar.css',
                     '/avatar.js','/model-view.js','/three-vrm.js','/third-party.txt'):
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
        mime = {'.js':'text/javascript','.glb':'model/gltf-binary','.ogg':'audio/ogg','.wav':'audio/wav','.webp':'image/webp',
                '.svg':'image/svg+xml','.html':'text/html; charset=utf-8'}.get(path.suffix) or mimetypes.guess_type(path)[0]
        self.send(path.read_bytes(),mime=mime)

    def do_POST(self):
        if not self.valid():
            return self.send({},403)
        try:
            length = int(self.headers.get('Content-Length','0'))
            mime = self.headers.get_content_type()
            if re.fullmatch(r'/api/model-view/[a-f0-9]{16}',self.path) and mime=='image/png':
                self.connection.settimeout(60)
                return self.send(save_model_view(self.path.split('/')[-1],self.rfile,length))
            if self.path=='/api/image-reference' and mime=='application/octet-stream':
                self.connection.settimeout(60)
                return self.send(image_reference.upload(self.rfile, length))
            if self.path=='/api/music-reference' and mime=='application/octet-stream':
                self.connection.settimeout(60)
                item = music_reference.upload(self.rfile, length, unquote(self.headers.get('X-Asset-Name','')))
                with lock:
                    references[item['id']] = item
                return self.send(item)
            if mime!='application/json' or not 0 < length <= 256*1024:
                return self.send({},403)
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

