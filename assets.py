from pathlib import Path
import time
import uuid
import json
import random
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator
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
MUSIC = {'music':'음악','theme':'메인 테마','battle':'전투','boss':'보스전'}
AUDIO = {'attack':'공격','magic':'마법','explosion':'폭발',**MUSIC}
NEG = 'text, logo, watermark, signature, blurry, low quality, border'
MAX_LYRICS = 12000


class Spec(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)
    kind: Literal['character','sprite','icon','effect','background','ui','attack','magic','explosion','music','theme','battle','boss']
    prompt: str = Field(min_length=1,max_length=4000)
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
    music_seconds: float | None = Field(default=None,ge=10,le=engine.ACE_MAX_SECONDS)
    bpm: int | None = Field(default=None,ge=30,le=300)
    sound: Literal['wav','ogg'] = 'wav'
    music_model: Literal['ace_step_15','ace_step_15_xl_sft','stable_audio'] = 'stable_audio'
    music_planner: bool | None = None
    music_variation: int = Field(default=1,ge=1,le=2147483647)
    lyrics: str = Field(default='',max_length=MAX_LYRICS)
    music_master: bool = False
    music_compare: bool = False
    reference_id: str = Field(default='',pattern=r'^$|^[a-f0-9]{32}$')
    reference_mode: Literal['timbre','cover'] = 'timbre'
    reference_start: float = Field(default=0,ge=0,le=engine.ACE_MAX_SECONDS-1)
    reference_strength: float = Field(default=.8,ge=.01,le=1)
    keyscale: str = Field(default='',pattern=r'^$|^[A-G](#|b)? (major|minor)$')
    meter: Literal['','2','3','4','6'] = ''
    structure: str = Field(default='',max_length=800)
    loop_mode: Literal['auto','on','off'] = 'auto'
    music_cfg: float = Field(default=7.0,ge=1,le=10)
    music_steps: int = Field(default=50,ge=20,le=80)
    music_temperature: float = Field(default=.85,ge=.1,le=1.5)

    @model_validator(mode='before')
    @classmethod
    def music_defaults(cls, data):
        if isinstance(data,dict) and data.get('kind') in MUSIC:
            return {'music_model':'ace_step_15_xl_sft','ai':False,**data}
        return data

    @model_validator(mode='after')
    def check_music_duration(self):
        if self.reference_id:
            from music_reference import info
            if self.kind not in MUSIC or not self.music_model.startswith('ace_step_15'):
                raise ValueError('참고 음원은 ACE-Step 음악에서만 사용할 수 있습니다.')
            seconds = info(self.reference_id)['seconds']
            if self.reference_mode=='cover':
                if self.music_compare:
                    raise ValueError('원곡 편곡은 음악 기획 비교를 지원하지 않습니다.')
                if seconds < 10 or (self.music_seconds or 0) > seconds:
                    raise ValueError('편곡 길이는 10초 이상, 원곡 길이 이하여야 합니다.')
                self.music_seconds = self.music_seconds or seconds
                self.reference_start = 0
                self.music_planner = False
                self.loop_mode = 'off'
            elif self.reference_start > seconds-1:
                raise ValueError('음색 참고 구간은 1초 이상 남도록 시작 위치를 조정해 주세요.')
        if self.lyrics and (self.kind not in MUSIC or self.music_model=='stable_audio'):
            raise ValueError('가사는 ACE-Step 음악에서 사용할 수 있습니다.')
        if self.music_compare and (self.kind not in MUSIC or self.music_model=='stable_audio' or self.count!=2):
            raise ValueError('두 방식 비교는 ACE-Step 음악 2곡에만 적용할 수 있습니다.')
        if self.kind in MUSIC and self.music_model == 'stable_audio' and self.music_seconds is not None and self.music_seconds > 380:
            raise ValueError('Stable Audio 3 Medium은 최대 380초까지 지원합니다.')
        if self.kind in MUSIC and self.music_model.startswith('ace_step_15'):
            from music_plan import make_plan
            make_plan(self.model_dump())
        return self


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


def new_job(spec, root, index=0):
    d = spec.model_dump()
    if d['kind'] in MUSIC and d['music_seconds'] is None and 'bars' not in spec.model_fields_set:
        d['music_seconds'] = 120
    d['count'] = 1
    if d['seed'] is None:
        d['seed'] = random.randrange(2147483648)
        if d['kind'] in MUSIC and d['ai'] and not d['music_compare'] and d['music_model']=='ace_step_15_xl_sft':
            from music_plan import make_plan
            plan = make_plan(d)
            if plan['route']=='direct_bgm':
                # Without LM codes the noise seed carries the variation.
                d['seed'] = (plan['planner_seed'] + index) % 2147483648
    return dict(id=uuid.uuid4().hex[:16],spec=d,created=time.strftime('%Y-%m-%d %H:%M:%S'),
                root=str(root),status='queued',stage='대기 중')


def batch_jobs(spec, root):
    first = new_job(spec, root)
    for i in range(spec.count):
        job = new_job(spec, root, i) if i else first
        if spec.music_compare:
            # Save each job as independently reproducible with the same noise seed.
            job['spec'].update(seed=first['spec']['seed'], music_compare=False, music_planner=i==0)
            job['comparison'] = first['id']
        elif spec.seed is not None:
            job['spec']['seed'] = (spec.seed+i)%2147483648
        yield job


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
        if k in MUSIC and d['music_model'] in ('ace_step_15','ace_step_15_xl_sft'):
            from ace_audio import sound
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

