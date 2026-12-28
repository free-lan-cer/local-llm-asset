"""Prompt-first local image planning and framing checks."""
import re
from urllib.error import URLError

from PIL import Image, ImageOps

import engine


def schema(**fields):
    properties = {k: dict(type='string', enum=v.split()) if v else dict(type='string')
                  for k, v in fields.items()}
    return dict(type='object', properties=properties, required=list(fields), additionalProperties=False)


BRIEF = schema(description='', subject='character group scene object effect interface',
               aspect='wide tall square auto', person='woman man other', view='unspecified front other')
INSTRUCTION = """Interpret a game artist's request as data. Describe only what they request.
Use compact English visual phrases in description. Preserve the specified medium, colors, clothes,
pose, light, mood, composition and background. Keep all named objects. Do not add a painting style,
lighting, pose, scenery or text of your own. No quality boilerplate or commentary.
Character means one character. Do not infer anime from gender or fantasy.
Set view to unspecified unless the user requests a particular viewing direction. Use other
for non-frontal angles or poses requiring a turned head or torso. Preserve these in description.
Return the aspect requested, otherwise auto."""
OTHER_VIEW = re.compile(
    r'측면|옆\s*모습|옆얼굴|옆에서|옆으로|뒷\s*모습|후면|뒤에서|뒤돌|등을?\s*(?:보이|돌)|'
    r'사선|비스듬|돌아보|고개를?\s*돌|쿼터\s*뷰|사이드\s*뷰|탑\s*뷰|로우\s*앵글|하이\s*앵글|'
    r'정면\s*(?:말고|제외|이\s*아닌)|\d+\s*도\s*(?:각|방향|회전)|45\s*도|3/4|'
    r'\b(?:profile|side[- ](?:view|on|facing)|(?:back|rear)[- ]view|from (?:behind|the side|above|below)|'
    r'three[- ]quarters?|isometric|top[- ]down|overhead|(?:low|high) angle|over the shoulder|'
    r'(?:facing|looking|turned) (?:to the )?(?:left|right|away|back|sideways)|not front)\b',re.I)
FULL = re.compile(r'전신|온몸|머리부터|발끝까지|발까지|풀\s*샷|全身|\b(?:full[- ]?(?:body|length|shot)|head[- ]to[- ](?:toe|foot)|all body)\b',re.I)
BUST = re.compile(r'상반신|반신샷|흉상|초상화|클로즈업|얼굴만|허리까지|바스트\s*샷|\b(?:headshot|bust|close[- ]?up|upper[- ]body|waist[- ]up|portrait of)\b',re.I)
ANIME = re.compile(r'애니|아니메|서브컬처|서브컬쳐|마법소녀|셀\s*(?:채색|셰이딩)|アニメ|\b(?:anime|manga|cel[- ]shad\w*)\b',re.I)
RENDER = re.compile(r'3\s*d|입체 렌더|피규어|\b(?:PBR|clay render|low poly)\b',re.I)
ASPECTS = [(768,1344),(832,1216),(896,1152),(1024,1024),(1152,896),(1216,832),(1344,768)]
LOCAL_ERRORS = (ValueError, KeyError, TypeError, RuntimeError, URLError, TimeoutError)


def interpret(spec, update):
    text = spec['prompt']
    if not spec['ai']:
        return {}, ''
    update('Gemma · 구도와 화풍 읽기')
    try:
        result = engine.gemma(text, INSTRUCTION, BRIEF, 0, context=8192, output_tokens=1800)
        if not isinstance(result,dict) or not result.get('description','').strip():
            raise ValueError('empty description')
        return result, ''
    except LOCAL_ERRORS as exc:
        if re.search(r'[가-힣ぁ-ヿ一-鿿]', text):
            raise RuntimeError('로컬 Gemma가 이미지 설명을 번역하지 못했습니다. Ollama를 확인해 주세요.') from exc
        return {}, 'Gemma 연결을 확인하세요. 영어 원문으로 생성했습니다.'


def make_plan(spec, brief, style='', warning=''):
    kind, text = spec['kind'], spec['prompt']
    subject = brief.get('subject', 'object')
    framing = re.sub(r'전신(?:샷)?\s*(?:이?\s*아닌|말고|제외)|(?:not?|without) (?:a )?full[- ]body','',text,flags=re.I)
    explicit_full = bool(FULL.search(framing))
    bust = bool(BUST.search(framing))
    if kind != 'image':
        subject = {'sprite':'character','background':'scene','ui':'interface','icon':'object'}.get(kind,kind)
    elif re.search(r'두\s*명|두\s*사람|여러\s*명|단체|\b(?:group of|two characters|duo)\b',text,re.I):
        subject = 'group'
    elif explicit_full or (bust and (re.search(r'상반신|흉상|얼굴만|upper[- ]body|headshot',text,re.I)
                                    or not brief or subject=='character')):
        subject = 'character'
    elif re.search(r'캐릭터|마법소녀|인물|여성\s*기사|마법사|\b(?:character|woman|man|girl|boy|knight|mage|warrior|ranger)\b',text,re.I) and not re.search(
            r'없는|없이|초상화가|아이콘|이펙트|배경화면|no people|without|icon|particle|landscape',text,re.I):
        subject = 'character'
    elif not brief and re.search(r'배경|풍경|\b(?:landscape|environment|panorama)\b',text,re.I):
        subject = 'scene'
    figure = subject=='character'
    full = (figure or subject=='group') and (explicit_full or (figure and not bust))
    source = text+' '+style
    front = (full and brief.get('view')!='other' and not OTHER_VIEW.search(source)
             and not re.search(r'정면|front[- ](?:view|facing)|facing viewer',spec['negative'],re.I))
    medium = 'other'
    if RENDER.search(source):
        medium = 'render'
    elif re.search(r'픽셀|도트|pixel art',source,re.I) or kind=='sprite':
        medium = 'pixel'
    elif re.search(r'반실사|실사|수채화|유화|realism|realistic|watercolou?r|oil paint|no anime',source,re.I):
        medium = 'other'
    elif ANIME.search(source):
        medium = 'anime'
    anime = medium=='anime'
    if anime and not (engine.RUN/'ComfyUI'/'models'/'checkpoints'/engine.ANIME_CHECKPOINT).is_file():
        warning = 'Animagine이 없어 SDXL 기본 모델로 생성했습니다.'
        anime = False
    # Begin with a native SDXL canvas. Final output dimensions are independent.
    aspect = brief.get('aspect','auto')
    w,h = spec.get('width'),spec.get('height')
    prop = re.search(r'지팡이|장창|대검|날개|양팔|staff|spear|greatsword|wings|outstretched', text,re.I)
    wide = re.search(r'가로형|가로 구도|16\s*:\s*9|landscape orientation|wide canvas',text,re.I)
    if full and figure and kind!='sprite' and not wide and aspect not in ('wide','square'):
        native = (832,1216) if prop else (768,1344)
    elif wide:
        native = (1344,768)
    elif w and h:
        native = min(ASPECTS,key=lambda p:abs(p[0]/p[1]-w/h))
    elif aspect in ('tall','wide','square'):
        native = dict(tall=(832,1216),wide=(1344,768),square=(1024,1024))[aspect]
    elif subject in ('scene','interface','group'):
        native = (1344,768)
    else:
        native = (896,1152) if figure and kind!='sprite' else (1024,1024)
    translated = bool(brief and re.search(r'[가-힣ぁ-ヿ一-鿿]',text))
    description = brief['description'] if translated else (framing if bust else text)
    head, tail = [], []
    avoid = [spec['negative']]
    if figure:
        if anime:
            person = brief.get('person')
            if re.search(r'여성|여자|소녀|\b(?:woman|female|girl)\b',text,re.I):
                person = 'woman'
            elif re.search(r'남성|남자|소년|\b(?:man|male|boy)\b',text,re.I):
                person = 'man'
            head.append({'woman':'1girl','man':'1boy'}.get(person,''))
        head.append('solo')
        avoid.append('duplicate character, multiple views, extra limbs, malformed hands, extra fingers')
    if full:
        head.append('(full body:1.3), head to toe, feet visible, space above head and below feet')
        if front:
            head.append('(straight-on front view:1.25), face and torso facing the viewer, shoulders square to camera')
            avoid.append('side view, profile, back view, three-quarter view, turned torso')
        if prop:
            head.append('entire silhouette and equipment in frame')
        if figure and not re.search(r'멀리|원경|구석|여백|작게|왼쪽|오른쪽|distant|off.center|negative space|far away',source,re.I):
            head.append('centered figure with narrow margins')
        description = re.sub(r'\b(?:portrait of|portrait|headshot|upper[- ]body|close[- ]?up)\b','',description,flags=re.I)
        avoid.append('cropped, close-up, headshot, upper body, cropped legs, feet out of frame, cut off head')
        if figure and not re.search(r'달리|도약|비행|앉|누워|jump|fly|float|run|sitt|kneel|crouch|lying|action pose',source+' '+description,re.I):
            tail.append('standing, balanced stance')
    elif figure and bust:
        head.append('close-up' if re.search(r'얼굴만|클로즈업|close[- ]?up|headshot',text,re.I) else 'upper body')
    if medium=='render':
        head.append('(3D game character render:1.25)' if figure else '3D render')
        tail.append('defined material textures, dimensional shading, contact shadows')
        avoid.append('flat drawing, 2d illustration')
        if re.search(r'단색|무지 배경|스튜디오 배경|solid background|plain background',source,re.I):
            avoid.append('outdoors, landscape, scenery, buildings')
    elif medium=='pixel':
        head.append('pixel art, crisp pixel clusters')
    if spec['alpha']:
        tail.append('pure black background' if subject=='effect' else 'isolated, plain white background, no cast shadow')
    if anime:
        tail.append('masterpiece, high score, great score, absurdres')
        avoid.append('lowres, bad anatomy, low score, username')
    if kind=='icon':
        head.append('single game icon, centered')
    elif kind=='sprite':
        head.append('single game sprite, centered')
    positive = ', '.join(s.strip(' ,.') for s in [*head,description,style,*tail] if s.strip(' ,.'))
    return dict(subject=subject, full=full, front=front, medium=medium, native=native, translated=translated,
                checkpoint=engine.ANIME_CHECKPOINT if anime else engine.CHECKPOINT,
                prompt=positive, negative=', '.join(filter(None,avoid)), warning=warning)


def check_frame(image):
    prompt = ('Look carefully at the bottom of this picture. Briefly identify what parts of the person '
              'are visible from head down. Describe what is at the bottom edge. Are shoes or feet actually '
              'shown? Is the entire top of the head visible? Use false if a part is outside the picture. Return JSON.')
    fields = {'evidence':{'type':'string'},'feet_visible':{'type':'boolean'},'head_visible':{'type':'boolean'}}
    result = engine.gemma(prompt, '', dict(type='object',properties=fields,required=list(fields)),
                          0, image=image, context=4096, output_tokens=180)
    return ['visible' if result[k] else 'cut' for k in ('head_visible','feet_visible')]


def render(spec, plan, update):
    w,h = plan['native']
    best = None
    for attempt in range(2):
        prompt = plan['prompt']
        if attempt:
            prompt = '(zoomed out:1.35), full length figure occupying two thirds of the canvas, ' + prompt
            prompt = prompt.replace('centered figure with narrow margins, ', '')
            if w < h:
                w,h = 768,1344
        # Keep retries distinct from consecutive seeds in a batch.
        seed = (spec['seed']+104729*attempt)%2147483648
        graph = engine.workflow(prompt,plan['negative'],w,h,seed,spec['steps'],checkpoint=plan['checkpoint'])
        update('전신 여백을 늘려 다시 생성' if attempt else 'ComfyUI · 이미지 생성')
        image = engine.render(graph)
        frame = []
        if plan['full'] and spec['ai'] and plan['subject']=='character':
            update('Gemma · 머리와 발이 잘렸는지 확인')
            try:
                frame = check_frame(image)
            except LOCAL_ERRORS:
                plan['warning'] = '전신 구도를 자동 확인하지 못했습니다.'
        score = frame.count('visible') - 2*frame.count('cut')
        if best is None or score > best[0]:
            best = score,image,graph,frame
        if 'cut' not in frame:
            break
    _,image,graph,frame = best
    plan.update(frame=frame, attempts=attempt+1, prompt=graph['2']['inputs']['text_g'],
                native=(graph['4']['inputs']['width'], graph['4']['inputs']['height']))
    if 'cut' in frame:
        plan['warning'] = '전신 일부가 잘렸을 수 있습니다. 다른 시드로 재생성할 수 있습니다.'
    return image,graph


def resize(image, spec, plan):
    w,h = image.size
    width = spec['width'] or (max(1,round(w*spec['height']/h)) if spec['height'] else w)
    height = spec['height'] or max(1,round(h*width/w))
    method = Image.Resampling.NEAREST if plan['medium']=='pixel' else Image.Resampling.LANCZOS
    if plan['full']:
        # Fit the whole native frame even when the export is square or landscape.
        color = (0,0,0,0) if image.mode=='RGBA' else image.getpixel((0,0))
        return ImageOps.pad(image, (width,height), method=method, color=color)
    return ImageOps.fit(image,(width,height),method=method)
