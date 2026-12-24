from pathlib import Path
import time
import uuid
import json
import random
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from PIL import Image, ImageOps
import numpy as np
from scipy import ndimage
import engine

STATE = engine.ROOT/'state'
STATE.mkdir(exist_ok=True)
DEFAULT = engine.ROOT/'GameAssets'
TYPES = {
 'character':('캐릭터',832,1152,'single original fantasy character, detailed portrait, expressive eyes'),
 'sprite':('스프라이트',896,896,'one solo full body pixel art mascot, front view, standing centered with ample margin, isolated'),
 'icon':('스킬 아이콘',896,896,'RPG inventory icon, one isolated magical item, bold graphic silhouette, centered, luminous'),
 'effect':('마법 이펙트',896,896,'isolated magical particle VFX, bright rays, glow, centered'),
 'background':('게임 배경',1280,768,'fantasy game environment, panoramic landscape'),
 'ui':('UI 이미지',1152,768,'single ornate fantasy game interface panel, empty inside, centered, symmetrical')
}
STYLES = {
 '판타지 일러스트':'exquisite painterly anime background, vibrant colors, golden rim lighting, atmospheric depth, cinematic concept art',
 '픽셀 아트':'detailed pixel art, 16 bit RPG, crisp pixel clusters, limited color palette',
 '애니메이션':'anime cel shading, clean ink outlines, expressive shapes, vibrant colors',
 '다크 판타지':'dark fantasy illustration, moody, strong chiaroscuro, intricate details',
 '수채화':'watercolor illustration, delicate brush strokes, pastel colors, paper texture',
 '직접 설정':''
}
AUDIO = {'attack':'공격','magic':'마법','explosion':'폭발','theme':'메인 테마','battle':'전투','boss':'보스전'}
NEG = 'text, logo, watermark, signature, blurry, low quality, border'


class Spec(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)
    kind: Literal['character','sprite','icon','effect','background','ui','attack','magic','explosion','theme','battle','boss']
    prompt: str = Field(min_length=1,max_length=1200)
    style: str = Field(default='판타지 일러스트',max_length=320)
    negative: str = Field(default=NEG,max_length=600)
    seed: int | None = Field(default=None,ge=0,le=2147483647)
    count: int = Field(default=1,ge=1,le=8)
    ai: bool = True
    steps: int = Field(default=24,ge=8,le=50)
    alpha: bool = False
    width: int | None = Field(default=None,ge=16,le=4096)
    height: int | None = Field(default=None,ge=16,le=4096)
    format: Literal['png','webp'] = 'png'
    duration: float = Field(default=2,ge=0.2,le=10)
    bars: Literal[4,8,16,32] = 8
    music_seconds: float | None = Field(default=None,ge=10,le=180)
    bpm: int | None = Field(default=None,ge=55,le=200)
    sound: Literal['wav','ogg'] = 'wav'


def cutout(image, light):
    rgb = np.array(image, dtype=np.float32)
    if light:
        strength = rgb.max(2)
        rgb = rgb * (255 / np.maximum(strength, 1))[:,:,None]
        alpha = np.clip((strength-10)*1.05,0,255)
    else:
        edges = np.vstack([rgb[0], rgb[-1], rgb[:,0], rgb[:,-1]])
        bg = np.median(edges,axis=0)
        distance = np.abs(rgb-bg).max(2)
        border = np.zeros(distance.shape,bool)
        border[[0,-1],:] = border[:,[0,-1]] = True
        mask = ndimage.binary_propagation(border & (distance<50), mask=distance<50)
        alpha = ndimage.gaussian_filter(np.where(mask,0.,255.),0.75)
    return Image.fromarray(np.dstack([rgb.clip(0,255),alpha]).astype('uint8'))


def picture(d, path, update):
    k = d['kind']
    _, w, h, hint = TYPES[k]
    text = d['prompt']
    if d['ai']:
        update('Gemma · 프롬프트 구성')
        text = engine.describe(d)
    if d['alpha']:
        hint += ', on pure solid black background' if k=='effect' else ', isolated on plain white background, no shadow'
    prompt = ', '.join(filter(None,[hint,text,STYLES.get(d['style'],d['style'])]))
    extra = {'sprite':', multiple views, duplicates, sprite sheet, side view, shadow, cropped','icon':', person, face, hands, human, holding'}.get(k,'')
    graph = engine.workflow(prompt,d['negative']+extra,w,h,d['seed'],d['steps'])
    update('ComfyUI · 이미지 생성')
    img = engine.render(graph)
    update('후처리 및 저장')
    if d['alpha']:
        img = cutout(img,k=='effect')
    width = d['width'] or (round(w*d['height']/h) if d['height'] else w)
    height = d['height'] or round(h*width/w)
    img = ImageOps.fit(img,(width,height),method=Image.Resampling.NEAREST if k=='sprite' else Image.Resampling.LANCZOS)
    if d['format']=='webp':
        img.save(path,quality=92,method=5)
    else:
        img.save(path,optimize=True)
    return dict(width=width,height=height,workflow=graph)


def new_job(spec, root):
    d = spec.model_dump()
    if d['kind'] in ('theme','battle','boss') and d['music_seconds'] is None and 'bars' not in spec.model_fields_set:
        d['music_seconds'] = 120
    d['count'] = 1
    if d['seed'] is None:
        d['seed'] = random.randrange(2147483648)
    return dict(id=uuid.uuid4().hex[:16],spec=d,created=time.strftime('%Y-%m-%d %H:%M:%S'),
                root=str(root),status='queued',stage='대기 중')


def create(job, update):
    d = job['spec']
    k = d['kind']
    folder = Path(job['root'])/k
    folder.mkdir(exist_ok=True,parents=True)
    if folder.resolve().parent != Path(job['root']).resolve():
        raise ValueError('저장 폴더의 연결 경로를 확인하세요.')
    ext = d['format'] if k in TYPES else d['sound']
    dest = folder/f"{k}_{job['id']}.{ext}"
    tmp = STATE/dest.name
    if k in TYPES:
        details = picture(d,tmp,update)
    else:
        from neural_audio import sound
        details = sound(d,tmp,update)
    with dest.open('xb') as f:
        f.write(tmp.read_bytes())
    tmp.unlink()
    finished = dict(job,file=str(dest),size=dest.stat().st_size,details=details,status='done',stage='저장 완료')
    if k in TYPES:
        with Image.open(dest) as im:
            im.thumbnail((400,300))
            im.save(STATE/(job['id']+'.webp'), quality=85)
    meta = STATE/(job['id']+'.json')
    temp = meta.with_suffix('.tmp')
    temp.write_text(json.dumps(finished,ensure_ascii=False,indent=2),encoding='utf8')
    temp.replace(meta)
    job.update(finished)

