import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib import request, parse, error

ROOT = Path(__file__).resolve().parent
RUN = ROOT / '.runtime'
COMFY = 'http://127.0.0.1:8188'
OLLAMA = 'http://127.0.0.1:11434'
MODEL = 'gemma4:e4b'
# Upper bound of the installed EmptyAceStep1.5LatentAudio node.
ACE_MAX_SECONDS = 1000
CHECKPOINT = 'sd_xl_base_1.0.safetensors'
ANIME_CHECKPOINT = 'animagine-xl-4.0-opt.safetensors'
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


local = request.build_opener(request.ProxyHandler({}), NoRedirect())


def call(url, data=None, timeout=5, raw=False):
    req = request.Request(url, None if data is None else json.dumps(data).encode(),
                          {'Content-Type': 'application/json'})
    try:
        with local.open(req, timeout=timeout) as response:
            return response.read() if raw else json.load(response)
    except error.HTTPError as exc:
        raise RuntimeError(f'{exc.code} {exc.read().decode(errors="replace")[:450]}') from exc


def available(url):
    try:
        return call(url, timeout=2)
    except Exception:
        return {}


def start_comfy():
    if available(COMFY+'/system_stats'):
        return
    # Install only our project-owned node in the managed, offline runtime.
    node = ROOT/'assetforge_ace.py'
    installed = RUN/'ComfyUI'/'custom_nodes'/node.name
    source = node.read_bytes()
    if not installed.exists() or installed.read_bytes() != source:
        temp = installed.with_suffix('.tmp')
        temp.write_bytes(source)
        temp.replace(installed)
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               HF_HUB_DISABLE_TELEMETRY='1', PYTHONUTF8='1')
    with open(RUN/'comfy.log', 'ab') as log:
        return subprocess.Popen([sys.executable, '-u', 'main.py', '--listen', '127.0.0.1',
                                 '--port', '8188', '--offline', '--disable-all-custom-nodes',
                                 '--whitelist-custom-nodes', node.name, '--disable-auto-launch', '--disable-metadata'],
                                cwd=RUN/'ComfyUI', env=env, stdout=log, stderr=log,
                                stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)


def release_for_vision():
    """Don't wake a second model while ComfyUI is still releasing the image checkpoint."""
    stats = available(COMFY+'/system_stats')
    if not stats:
        return
    def idle(data):
        devices = data.get('devices') or []
        return devices and all(d.get('torch_vram_total',2**40) < 256*1024**2 and
                               d.get('vram_free',0) >= d.get('vram_total',2**40)*.8 for d in devices)
    if idle(stats):
        return
    call(COMFY+'/free', {'unload_models':True, 'free_memory':True},raw=True)
    for _ in range(10):
        time.sleep(.12)
        if idle(available(COMFY+'/system_stats')):
            break


def gemma(prompt, instruction, schema, seed, *, context=3072, output_tokens=640, image=None, visual=False):
    if not any(m['name']==MODEL for m in available(OLLAMA+'/api/tags').get('models', [])):
        raise RuntimeError('Ollama에서 gemma4:e4b를 찾을 수 없습니다. Ollama를 실행하거나 Gemma 옵션을 꺼 주세요.')
    if visual or image is not None:
        release_for_vision()
    elif available(COMFY+'/system_stats'):
        call(COMFY+'/free', {'unload_models':True, 'free_memory':True},raw=True)
        time.sleep(1)
    user = {'role':'user','content':prompt}
    if image is not None:
        import base64
        user['images'] = []
        for source in image if isinstance(image,tuple) else (image,):
            preview = source.copy()
            preview.thumbnail((600, 768))
            buf = io.BytesIO()
            preview.save(buf, format='PNG', compress_level=2)
            user['images'].append(base64.b64encode(buf.getvalue()).decode('ascii'))
    result = call(OLLAMA+'/api/chat', {
        'model': MODEL, 'stream': False, 'think': False, 'keep_alive': 0,
        'options': {'num_ctx': context, 'temperature': 0 if image is not None else .55,
                    'seed': seed, 'num_predict': output_tokens},
        'format': schema, 'messages': ([{'role':'system', 'content':instruction}] if instruction else [])+[user]
    }, timeout=240)
    return json.loads(result['message']['content'])


def workflow(prompt, negative, w, h, seed, steps, *, checkpoint=CHECKPOINT, source=None, denoise=1.0):
    def node(name, **inputs):
        return {'class_type':name, 'inputs':inputs}
    def encode(text):
        return node('CLIPTextEncodeSDXL', clip=['1',1], text_g=text, text_l=text,
                    width=w,height=h,crop_w=0,crop_h=0,target_width=w,target_height=h)
    anime = checkpoint == ANIME_CHECKPOINT
    graph = {
        '1':node('CheckpointLoaderSimple',ckpt_name=checkpoint),
        '2':encode(prompt),
        '3':encode(negative),
        '4':node('EmptyLatentImage',width=w,height=h,batch_size=1),
        '5':node('KSampler',model=['1',0],positive=['2',0],negative=['3',0],latent_image=['4',0],
                 seed=seed,steps=steps,cfg=5.0 if anime else 6.0,
                 sampler_name='euler_ancestral' if anime else 'dpmpp_2m',scheduler='normal' if anime else 'karras',denoise=1.0),
        '6':node('VAEDecode',samples=['5',0],vae=['1',2]),
        '7':node('PreviewImage',images=['6',0])
    }
    if source:
        graph['8'] = node('LoadImage', image=source)
        graph['4'] = node('VAEEncode', pixels=['8',0], vae=['1',2])
        graph['5']['inputs']['denoise'] = denoise
    return graph


def refine_art(graph, guided):
    """Refine the same latent at 1.25x per side, within the local 8 GB target."""
    graph = dict(graph)
    base = graph['5']['inputs']
    graph['9'] = dict(class_type='LatentUpscaleBy',inputs=dict(
        samples=['5',0],upscale_method='bislerp',scale_by=1.25))
    graph['10'] = dict(class_type='KSampler',inputs=dict(
        base,latent_image=['9',0],steps=12,cfg=min(5.,base['cfg']),sampler_name='dpmpp_2m',
        scheduler='karras',denoise=min(.18,base['denoise']*.6) if guided else .24))
    graph['6'] = dict(class_type='VAEDecodeTiled',inputs=dict(
        samples=['10',0],vae=['1',2],tile_size=768,overlap=96,temporal_size=64,temporal_overlap=8))
    return graph


def render(graph):
    from PIL import Image
    for _ in range(90):
        if available(COMFY+'/system_stats'):
            break
        time.sleep(1)
    else:
        raise RuntimeError('ComfyUI 연결 실패. .runtime/comfy.log를 확인하세요.')
    pid = call(COMFY+'/prompt', {'prompt':graph},timeout=30)['prompt_id']
    deadline = time.monotonic()+900
    while time.monotonic() < deadline:
        info = call(COMFY+'/history/'+pid,timeout=30).get(pid)
        if info:
            if '7' not in info['outputs']:
                messages = info['status']['messages']
                raise RuntimeError(next((' '.join(filter(None,(m.get('exception_type'),m.get('exception_message'))))
                                         for t,m in messages if t=='execution_error'), 'ComfyUI 작업 중단'))
            path = info['outputs']['7']['images'][0]
            data = call(COMFY+'/view?'+parse.urlencode(path),timeout=30,raw=True)
            return Image.open(io.BytesIO(data)).convert('RGB')
        time.sleep(.4)
    raise RuntimeError('ComfyUI 응답 대기 시간 초과')

