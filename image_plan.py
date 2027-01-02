"""Prompt-first local image planning and framing checks."""
import math
import re
from collections import OrderedDict
from contextlib import nullcontext
from urllib.error import URLError

from PIL import Image, ImageFilter, ImageOps

import engine
import image_reference


def schema(**fields):
    properties = {k: dict(type='string', enum=v.split()) if v else dict(type='string')
                  for k, v in fields.items()}
    return dict(type='object', properties=properties, required=list(fields), additionalProperties=False)


BRIEF = schema(name='', series='', traits='', subject='character group scene object effect interface',
               source_style='unspecified anime other',
               aspect='wide tall square auto', person='woman man other', view='unspecified front other',
               scenery='', description='')
INSTRUCTION = """Interpret a game artist's request as data. Describe only what they request.
Use compact English visual phrases in description. Preserve the specified medium, colors, clothes,
pose, light, mood, composition and background. Keep all named objects. Do not add a painting style,
lighting, pose, scenery or text of your own. No quality boilerplate or commentary.
Character means one character. Do not infer anime from gender or fantasy.
For a named character, copy only the explicit proper name and series into name and series.
Use English transliterations for Korean/Japanese names. Use empty strings for missing fields.
For a single character, traits is a comma-separated list of up to 10 exact distinguishing
visual features from the request, prioritizing hair, eyes, headwear, clothing and accessories.
Keep requested colors attached to the items. Exclude scenery, camera, style and quality from traits.
Do not guess missing attributes. For non-characters use empty strings for all three fields.
Set source_style to unspecified without a reference image. If an image is provided, identify its
style and use the visible features and framing in traits and description, applying requested changes.
Never invent a name or series based on the image.
Set view to unspecified unless the user requests a particular viewing direction. Use other
for non-frontal angles or poses requiring a turned head or torso. Preserve these in description.
In scenery put only background objects, environment, style, colors and lighting in English for
continuing the background beyond the frame. Omit characters and their equipment. Use an empty
string if unspecified. Return the aspect requested, otherwise auto."""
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
DRAWN_STYLE = re.compile(
    r'\b(?:anime|manga|cartoon|2d|(?:digital |anime |hand[- ]drawn )?illustration|flat colo[u]?rs?|'
    r'cel[- ]shad\w*|line[- ]?art|ink outlines?|hand[- ]drawn|drawing|(?:digital |oil )?painting|'
    r'digital art|watercolou?r|pixel art)\b|일러스트(?:레이션)?|애니(?:메이션)?|만화풍|셀\s*채색|수채화|유화',re.I)
ASPECTS = [(768,1344),(832,1216),(896,1152),(1024,1024),(1152,896),(1216,832),(1344,768)]
LOCAL_ERRORS = (ValueError, KeyError, TypeError, RuntimeError, URLError, TimeoutError)
PIXELS = re.compile(r'(?<!\d)(\d{2,5})\s*(?:[xX×✕*]|px\s*[xX×])\s*(\d{2,5})(?!\d)')
RATIO = re.compile(r'(?<!\d)(\d{1,2})\s*[:：]\s*(\d{1,2})(?!\d)')
ACTION = re.compile(r'달리|뛰는|비행|도약|공중|부유|앉|누워|전투\s*포즈|역동|점프|날아|'
                    r'\b(?:jump\w*|flying|floating|running|sitting|kneel\w*|crouch\w*|lying|'
                    r'airborne|aerial|dynamic|action pose|combat pose|battle pose|[at][- ]pose)\b',re.I)


def figure_aspect(text):
    if re.search(r'날개.*(?:활짝|펼)|양팔.*벌|(?:outstretched|spread) wings|wings spread|arms outstretched',text,re.I):
        return 1
    if ACTION.search(text) or re.search(r'날개|wings',text,re.I):
        return 4/5
    return 2/3 if re.search(r'지팡이|장창|대검|staff|spear|greatsword',text,re.I) else 9/16


def canvas(spec, brief, figure, full, subject, guide_size):
    """Keep diffusion near one megapixel and control the exported size separately."""
    text = spec['prompt']
    w,h = spec.get('width'),spec.get('height')
    pixels,ratio = PIXELS.search(text),RATIO.search(text)
    if not (w or h) and pixels:
        w,h = map(int,pixels.groups())
        if not (16<=w<=4096 and 16<=h<=4096):
            raise ValueError('이미지 가로와 세로는 각각 16~4096px로 지정해 주세요.')
    if spec['kind']=='icon' and not (w or h or ratio):
        # Ignore inferred scene orientation. Keep small HUD icons sharp by
        # composing at the square checkpoint resolution, then reducing once.
        return (1024,1024),(256,256)
    aspect = brief.get('aspect','auto')
    if w and h:
        shape = w/h
    elif ratio:
        a,b = map(int,ratio.groups())
        if not a or not b or not .125<=a/b<=8:
            raise ValueError('그림 비율은 1:8부터 8:1까지 지원합니다.')
        shape = a/b
    elif re.search(r'정사각|square (?:canvas|image|format)',text,re.I):
        shape = 1
    elif re.search(r'가로형|가로 구도|와이드|landscape orientation|wide canvas',text,re.I):
        shape = 16/9
    elif re.search(r'세로형|세로 구도|vertical canvas|portrait orientation',text,re.I):
        shape = 9/16
    elif guide_size:
        shape = guide_size[0]/guide_size[1]
    elif full and figure and spec['kind']!='sprite':
        shape = figure_aspect(text)
    elif aspect in ('wide','square','tall'):
        shape = dict(wide=16/9,square=1,tall=2/3)[aspect]
    elif subject in ('scene','interface','group'):
        shape = 16/9
    else:
        shape = 4/5 if figure and spec['kind']!='sprite' else 1
    # Changing export width must never change the noise grid, SDXL conditioning
    # or pose of a full-body character. Only the final canvas takes that width.
    def nearest(ratio):
        return min(ASPECTS, key=lambda p:abs(math.log(p[0]/p[1]/ratio)))
    if spec['kind']=='icon':
        native = nearest(shape)
    elif guide_size:
        # Stay within a few pixels of the reference ratio to avoid encoding bars.
        ratio_in = max(.5,min(2,guide_size[0]/guide_size[1]))
        native = (round(128*math.sqrt(ratio_in))*8,round(128/math.sqrt(ratio_in))*8)
        if guide_size in ASPECTS:
            native = guide_size
    elif full and figure and spec['kind']!='sprite':
        native = nearest(figure_aspect(text))
    else:
        native = nearest(shape)
    quality = re.search(r'(?<![a-z0-9])([24])k(?![a-z0-9])',text,re.I)
    if not (w or h):
        if quality:
            long_side = 3840 if quality[1]=='4' else 2560
            w,h = (long_side,round(long_side/shape)) if shape>=1 else (round(long_side*shape),long_side)
        elif ratio:
            scale = min(4096//max(a,b),max(1,round(math.sqrt(1048576/(a*b)))))
            w,h = a*scale,b*scale
        elif guide_size and abs(math.log(guide_size[0]/guide_size[1]/shape)) < .001:
            w,h = guide_size
        elif nearest(shape)!=native or guide_size:
            w,h = nearest(shape)
    return native,(w,h)


def identity(text,brief):
    name = brief.get('name','').strip()
    series = brief.get('series','').strip()
    # A short "Name from Series" or "Name (Series)" prefix also works without Gemma.
    match = re.match(r'([A-Z][\w.-]*(?: [A-Z][\w.-]*){0,3})\s+(?:from\s+([^,\n.]+)|\(([^)]+)\))',text)
    if match:
        name,series = match[1],match[2] or match[3]
    return [x.strip().replace('_',' ') for x in (name,series)
            if x and len(x)<=80 and x.lower() not in ('unknown','n/a','none','null','unspecified')]


# The studio has a single generation worker. Keep only small descriptions, never image buffers.
_briefs = OrderedDict()


def interpret(spec, update, guide=None):
    text = spec['prompt']
    if not spec['ai'] and not (spec.get('image_translate') and re.search(r'[가-힣ぁ-ヿ一-鿿]',text)):
        return {}, ''
    if not spec['ai']:
        guide = None
    key = (engine.MODEL,text,spec.get('image_reference','') if guide is not None else '')
    if key in _briefs:
        _briefs.move_to_end(key)
        return dict(_briefs[key],_reused=True),''
    update('Gemma · 구도와 화풍 읽기' if spec['ai'] else 'Gemma · 이미지 설명 번역')
    try:
        result = engine.gemma(text, INSTRUCTION, BRIEF, 0, context=8192, output_tokens=1800,image=guide,visual=True)
        if not isinstance(result,dict) or not result.get('description','').strip():
            raise ValueError('empty description')
        _briefs[key] = result.copy()
        if len(_briefs)>48:
            _briefs.popitem(last=False)
        return result, ''
    except LOCAL_ERRORS as exc:
        if re.search(r'[가-힣ぁ-ヿ一-鿿]', text):
            raise RuntimeError('로컬 Gemma가 이미지 설명을 번역하지 못했습니다. Ollama를 확인해 주세요.') from exc
        return {}, 'Gemma 연결을 확인하세요. 영어 원문으로 생성했습니다.'


def make_plan(spec, brief, style='', warning='', *, guide_size=None):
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
    names = identity(text,brief)
    if names and subject=='object' and not brief and kind=='image':
        subject = 'character'
    figure = subject=='character'
    full = (figure or subject=='group') and (explicit_full or (figure and not bust and not guide_size))
    source = text+' '+style
    front = (full and (brief.get('view')=='front' or
             (brief.get('view')!='other' and not OTHER_VIEW.search(source)
              and not re.search(r'전투\s*포즈|역동|dynamic|combat pose|battle pose|action pose',source,re.I)))
             and not re.search(r'정면|front[- ](?:view|facing)|facing viewer',spec['negative'],re.I))
    medium = 'other'
    profile = spec.get('visual_style','auto')
    realism = re.search(r'반실사|실사|수채화|유화|realism|realistic|watercolou?r|oil paint|no anime',source,re.I)
    anime_style = not realism and (ANIME.search(source) or (figure and len(names)==2)
                                   or (guide_size and brief.get('source_style')=='anime'))
    reference_anime = bool(anime_style)
    if profile not in ('auto','game'):
        anime_style = profile=='anime'
    if spec.get('render_3d') or RENDER.search(source):
        medium = 'render'
    elif re.search(r'픽셀|도트|pixel art',source,re.I) or kind=='sprite':
        medium = 'pixel'
    elif anime_style:
        medium = 'anime'
    anime = medium=='anime'
    base_first = medium=='render' and figure and (reference_anime or anime_style) and not guide_size
    if (anime or base_first) and not (engine.RUN/'ComfyUI'/'models'/'checkpoints'/engine.ANIME_CHECKPOINT).is_file():
        warning = 'Animagine이 없어 SDXL 기본 모델로 생성했습니다.'
        anime = base_first = False
    native,output = canvas(spec,brief,figure,full,subject,guide_size)
    prop = re.search(r'지팡이|장창|대검|날개|양팔|staff|spear|greatsword|wings|outstretched', text,re.I)
    translated = bool(brief and re.search(r'[가-힣ぁ-ヿ一-鿿]',text))
    description = brief['description'] if translated else (framing if bust else text)
    description = PIXELS.sub('',RATIO.sub('',description))
    if profile in ('painted','realistic'):
        description,style = (DRAWN_STYLE.sub('',s) for s in (description,style))
    head, tail = [], []
    traits = ''
    avoid = [spec['negative']]
    person_tag = ''
    if figure:
        if anime or base_first:
            person = brief.get('person')
            if re.search(r'여성|여자|소녀|\b(?:woman|female|girl)\b',text,re.I):
                person = 'woman'
            elif re.search(r'남성|남자|소년|\b(?:man|male|boy)\b',text,re.I):
                person = 'man'
            person_tag = {'woman':'1girl','man':'1boy'}.get(person,'')
        head.extend(names)
        head.append('solo')
        traits = brief.get('traits','').strip()
        if traits and len(traits)<=320 and traits.lower() not in ('none','n/a','unknown'):
            head.append(traits)
        else:
            traits = ''
        avoid.append('duplicate character, multiple views, extra limbs, malformed hands, extra fingers')
    if full:
        head.append('(full body:1.25), feet visible, uncropped')
        if front:
            head.append('(front view:1.2), facing viewer')
            avoid.append('side view, profile, back view, three-quarter view, turned torso')
        if prop:
            head.append('entire silhouette and equipment in frame')
        if figure and not re.search(r'멀리|원경|구석|여백|작게|왼쪽|오른쪽|distant|off.center|negative space|far away',source,re.I):
            head.append('centered figure, breathing room on all four sides')
        description = re.sub(r'\b(?:portrait of|portrait|headshot|upper[- ]body|close[- ]?up)\b','',description,flags=re.I)
        avoid.append('cropped, close-up, headshot, upper body, cropped legs, feet out of frame, cut off head, cropped wings, cut off equipment')
        if figure and not ACTION.search(source+' '+description):
            tail.append('standing, balanced stance')
    elif figure and bust:
        head.append('close-up' if re.search(r'얼굴만|클로즈업|close[- ]?up|headshot',text,re.I) else 'upper body')
    def join(parts):
        tags = {}
        for part in parts:
            for tag in part.split(','):
                tag = tag.strip(' ,.')
                if tag:
                    tags.setdefault(tag.casefold(),tag)
        return ', '.join(tags.values())

    quality = 'masterpiece, high score, great score, absurdres'
    anime_avoid = 'lowres, bad anatomy, low score, username'
    base = None
    if base_first:
        flat = re.sub(r'\b(?:3d|render(?:ed|ing)?|pbr|mesh(?:es)?|unreal engine)\b|렌더링?|피규어',
                      '', description, flags=re.I)
        base = dict(prompt=join([person_tag,*head,flat,'anime character illustration',*tail,quality]),
                    negative=join([*avoid,anime_avoid]),checkpoint=engine.ANIME_CHECKPOINT)
    if medium=='render':
        # Identity and illustration tags belong in the guide. In the SDXL conversion
        # they compete with the material and lighting cues, especially in long prompts.
        if figure and (guide_size or base):
            head = head[len(names):]
            for name in names:
                description = re.sub(r'(?:\bfrom\s+)?'+re.escape(name), '',description,flags=re.I)
        description, style = (DRAWN_STYLE.sub('',s) for s in (description,style))
        head = [DRAWN_STYLE.sub('',s) for s in head]
        mode = {'anime':'stylized','painted':'cinematic','realistic':'realistic'}.get(
            profile, 'stylized' if anime_style else 'realistic' if realism else 'cinematic')
        medium_tag = {
            'stylized':'(stylized high fidelity Japanese 3D game character:1.3), sculpted stylized features, expressive large irises, soft facial gradients, sculpted hair strands',
            'realistic':'(lifelike 3D character render:1.3), realistic facial planes, natural skin texture',
            'cinematic':'(semi-realistic cinematic 3D game character render:1.3), subtle skin translucency, detailed irises, realistic fabric and hair, stylized facial proportions',
        }[mode] if figure else '(high fidelity 3D CGI render:1.3)'
        head[:0] = [medium_tag,'physically based materials, directional key light, ambient occlusion, rim light']
        if figure:
            tail.append('individual hair locks, woven fabric, sculpted folds')
            if mode=='stylized':
                avoid.append('photographic human face, skin pores, live action, realistic aging')
            if not re.search(r'피규어|인형|로우폴리|toy|doll|figurine|low[- ]poly',source,re.I):
                avoid.append('plastic doll, toy figurine, faceted low poly mesh, mannequin, wax skin')
        tail.append('ray traced reflections, soft self-shadowing, depth, subtle surface roughness')
        avoid.append('2D illustration, anime drawing, flat shading, cel shading, ink outlines, line art, painting, sketch')
        if re.search(r'단색|무지 배경|스튜디오 배경|solid background|plain background',source,re.I):
            avoid.append('outdoors, landscape, scenery, buildings')
    elif medium=='pixel':
        head.append('pixel art, crisp pixel clusters')
    elif profile=='game':
        # Put the identity and requested camera ahead of secondary surface detail.
        head.insert(len(names),'game concept art, readable silhouette, controlled palette, directional light')
        if figure:
            tail.append('precise facial features, clear costume construction, natural fabric tension, fine edge highlights')
            if not (guide_size or spec['alpha'] or brief.get('scenery') or re.search(
                    r'배경|하늘|숲|성당|거리|background|sky|landscape|forest|castle|street',text,re.I)):
                tail.append('quiet tonal backdrop, soft contact shadow')
        elif subject=='scene':
            tail.append('foreground framing, clear paths, layered atmospheric depth, selective detail at focal point')
        elif subject=='interface':
            tail.append('consistent spacing, cohesive visual hierarchy, restrained ornament, crisp bevels')
        else:
            tail.append('precise contours, distinct surface finishes, deliberate highlights, uncluttered composition')
        if anime:
            tail.append('fine tapered linework, layered anime shading, subtle reflected light')
        avoid.append('busy backdrop, muddy colors, blown highlights, oversharpening, excessive bloom, illegible details')
    elif profile=='painted':
        head[:0] = ['semi-realistic fantasy game key art, painterly edges, nuanced values, layered color, rich material detail']
        avoid.append('flat cel shading, outlines, low poly, plastic skin, cartoon screenshot')
    elif profile=='realistic':
        head[:0] = ['cinematic photography, realistic proportions, natural materials, subtle light falloff']
        avoid.append('anime, cel shading, flat illustration, doll, plastic skin')
    elif anime and (figure or profile=='anime'):
        if not re.search(r'셀\s*(?:채색|셰이딩)|cel[- ]shad|flat color|단색 채색|레트로|retro',source,re.I):
            head.insert(len(names),'modern anime key visual, delicate tapered linework, layered colors, soft reflected light')
        avoid.append('low poly, 3D screenshot, rough unfinished sketch')
    elif figure and not realism and not style and not re.search(r'화풍|화법|style|paint|sketch|comic|삽화|스케치|드로잉',text,re.I):
        head.append('detailed fantasy character illustration, delicate edges, rich color gradients, natural proportions')
    if spec['alpha']:
        tail.append('pure black background' if subject=='effect' else 'isolated, plain white background, no cast shadow')
    if anime:
        head.insert(0,person_tag)
        tail.append(quality)
        avoid.append(anime_avoid)
    if kind=='icon':
        head[:0] = ['(single RPG skill icon:1.25), centered emblem, one large readable silhouette',
                    'bold contrast, clear shape at small scale, clean edges, space around the motif',
                    'limited palette, one bright focal accent, controlled glow, crisp interior shapes']
        avoid.append('icon sheet, grid, multiple icons, character sheet, interface screenshot, numbers, typography, captions')
        if not re.search(r'프레임|테두리|액자|frame|border',text,re.I):
            avoid.append('decorative frame, button bezel')
    elif kind=='sprite':
        head.append('single game sprite, centered')
    positive = join([*head,description,style,*tail])
    detail_pass = (profile=='game' and medium not in ('pixel','render') and kind!='icon'
                   and spec.get('image_refine',True) and not spec.get('extend_only'))
    return dict(subject=subject, full=full, front=front, medium=medium, native=native, translated=translated,
                detail_pass=detail_pass,
                visual_style=profile,
                scenery=brief.get('scenery',''),
                output=output,base=base,reference=spec.get('image_reference',''),traits=traits,
                checkpoint=engine.ANIME_CHECKPOINT if anime else engine.CHECKPOINT,
                prompt=positive, negative=', '.join(filter(None,avoid)), warning=warning)


def check_frame(image, traits='', render_3d=False, guide=None):
    prompt = ('Look carefully at the bottom of this picture. Briefly identify what parts of the person '
              'are visible from head down. Describe what is at the bottom edge. Are shoes or feet actually '
              'shown? Is the entire top of the head visible? Use false if a part is outside the picture. '
              'Use turned only when the face or torso is clearly in profile, three-quarter or back view. '
              'For slight asymmetry use front. When uncertain use unclear. Return JSON.')
    fields = {'evidence':{'type':'string'},'feet_visible':{'type':'boolean'},'head_visible':{'type':'boolean'},
              'orientation':{'type':'string','enum':['front','turned','unclear']}}
    if render_3d:
        prompt += (' Judge the subject rather than the background. Use flat for obvious drawn contours '
                   'and flat inked shading, volumetric for a 3D sculpt with dimensional materials and '
                   'self-shadows. Stylized proportions alone do not mean flat. Otherwise use unclear.')
        fields['medium'] = dict(type='string',enum=['flat','volumetric','unclear'])
    if guide is not None:
        prompt = ('The first image is the original design. Evaluate ONLY the second image for framing and '
                  'rendering. Compare its face shape, eye color, hair silhouette, body proportions, costume '
                  'and accessories with the first image. A change of medium or lighting is expected. '
                  'Honor the requested changes in the feature list. ')+prompt
    if traits or guide is not None:
        prompt += (' Compare visible hair, costume and major accessories to these requested features. '
                   'Choose conflict only for a clear contradiction. Ignore tiny details, lighting, '
                   'occlusion and uncertain traits. Requested features: '+traits)
        fields['appearance'] = dict(type='string',enum=['consistent','conflict','unclear'])
    try:
        result = engine.gemma(prompt, '', dict(type='object',properties=fields,required=list(fields)),
                              0, image=(guide,image) if guide is not None else image,
                              context=6144 if guide is not None else 4096, output_tokens=300)
    except RuntimeError as exc:
        # Some local vision backends accept a single picture per request.
        if guide is None or not re.search(r'one image|single image|multiple images|image limit|only.*image',str(exc),re.I):
            raise
        return check_frame(image,traits,render_3d)+['traits_only']
    frame = ['visible' if result[k] else 'cut' for k in ('head_visible','feet_visible')]
    return frame+[result['orientation'],result.get('appearance','unchecked')]+([result['medium']] if render_3d else [])


def render(spec, plan, update, guide=None):
    if plan.get('base') and guide is None:
        update('캐릭터 원화 준비')
        base = {**plan,**plan['base'],'base':None,'medium':'anime'}
        guide,base_graph = render(spec,base,update)
        plan['base'].update(native=base['native'],prompt=base['prompt'],attempts=base['attempts'],
                            seed=base_graph['5']['inputs']['seed'])
        plan['reference'] = image_reference.store(guide)['id']
        plan['native'] = guide.size
    w,h = plan['native']
    best = None
    guided = guide is not None
    is_render = plan['medium']=='render'
    strength = spec.get('image_strength')
    denoise = round(1-strength,3) if strength is not None else (
        .54 if is_render else .34 if plan.get('visual_style')=='game' else .42)
    traits = plan.get('traits','')
    retry_crop = retry_front = retry_traits = retry_flat = False
    for attempt in range(2):
        prompt = plan['prompt']
        if retry_crop:
            prompt = '(zoomed out:1.35), full length figure occupying two thirds of the canvas, ' + prompt
            if not guided and w/h<.73:
                w,h = 768,1344
        if retry_front:
            prompt = '(straight-on view:1.35), face forward, shoulders square to camera, ' + prompt
        if retry_traits and traits:
            prompt = traits+', '+prompt
        if retry_flat:
            prompt = '(ray traced 3D sculpture:1.35), pronounced cast shadows, realistic surface reflections, '+prompt
        # Keep retries distinct from consecutive seeds in a batch.
        seed = (spec['seed']+104729*attempt)%2147483648
        if attempt:
            update('입체감과 재질 보정' if retry_flat else '전신 구도 보정' if retry_crop else '외형 특징 보정' if retry_traits else '정면 방향 보정')
        elif guided:
            update('원화 기반 3D 렌더' if plan['medium']=='render' else '참고 이미지를 바탕으로 그리기')
        else:
            update('ComfyUI · 이미지 생성')
        with image_reference.comfy_input(guide,(w,h)) if guided else nullcontext() as filename:
            graph = engine.workflow(prompt,plan['negative'],w,h,seed,spec['steps'],checkpoint=plan['checkpoint'],
                                    source=filename,denoise=denoise if guided else 1.)
            if plan.get('detail_pass') and not plan.get('memory_limited'):
                update('게임 원화 · 기본 구도와 세부 재질 생성')
                graph = engine.refine_art(graph,guided)
            try:
                image = engine.render(graph)
            except RuntimeError as exc:
                if '10' not in graph or not re.search(
                        'out of memory|outofmemory|allocation on device|not enough memory|메모리 부족',str(exc),re.I):
                    raise
                update('메모리에 맞춰 기본 해상도 원화로 저장')
                plan['memory_limited'] = True
                graph = engine.workflow(prompt,plan['negative'],w,h,seed,spec['steps'],checkpoint=plan['checkpoint'],
                                        source=filename,denoise=denoise if guided else 1.)
                image = engine.render(graph)
        frame = []
        if spec['ai'] and plan['subject']=='character' and (plan['full'] or traits or is_render):
            update('Gemma · 인물 구도와 외형 확인')
            try:
                frame = check_frame(image,traits,is_render,guide if is_render else None)
            except LOCAL_ERRORS:
                plan['warning'] = '인물 구도와 외형을 자동 확인하지 못했습니다.'
        retry_crop = plan['full'] and 'cut' in frame
        retry_front = plan.get('front') and 'turned' in frame
        retry_traits = 'conflict' in frame
        retry_flat = 'flat' in frame and not (retry_traits or retry_crop)
        # A complete silhouette comes first, then costume consistency and camera angle.
        score = (bool(frame), -frame.count('cut') if plan['full'] else 0,
                 not retry_traits, 'flat' not in frame, not retry_front, 'volumetric' in frame,
                 'consistent' in frame, 'front' in frame if plan.get('front') else False)
        if best is None or score > best[0]:
            best = score,image,graph,frame,(w,h)
        if not (retry_traits or retry_flat or ((is_render or not guided) and (retry_crop or retry_front))):
            break
        if guided and strength is None:
            denoise = .64 if retry_flat else (.44 if is_render else .30)
    _,image,graph,frame,native = best
    if '10' in graph:
        plan['refined'] = image.size
        plan.pop('memory_limited',None)
    plan.update(frame=frame, attempts=attempt+1+(plan['base']['attempts'] if plan.get('base') else 0),
                prompt=graph['2']['inputs']['text_g'],native=native)
    if guided:
        plan['denoise'] = graph['5']['inputs']['denoise']
    if plan['full'] and 'cut' in frame:
        plan['warning'] = '전신 일부가 잘렸을 수 있습니다. 구도와 원화를 확인하세요.'
    elif 'conflict' in frame:
        plan['warning'] = '머리나 의상 등이 요청과 다를 수 있습니다. 참고 이미지를 확인해 주세요.'
    elif plan.get('front') and 'turned' in frame:
        plan['warning'] = '인물이 정면을 향하지 않을 수 있습니다.'
    elif 'flat' in frame:
        plan['warning'] = '렌더가 평면 그림에 가깝습니다. 기준 원화를 연결하고 원본 유지를 조금 낮춰 보세요.'
    return image,graph


def resize(image, spec, plan, update=lambda message:None):
    w,h = plan.get('native',image.size)
    width,height = plan.get('output',(spec['width'],spec['height']))
    width = width or (min(4096,max(1,round(w*height/h))) if height else w)
    height = height or min(4096,max(1,round(h*width/w)))
    if image.size == (width,height):
        return image
    method = Image.Resampling.NEAREST if plan['medium']=='pixel' else Image.Resampling.LANCZOS
    keep_frame = plan['full'] or plan.get('reference')
    scale = (min if keep_frame else max)(width/image.width,height/image.height)
    if keep_frame and image.mode=='RGBA':
        result = ImageOps.pad(image, (width,height), method=method, color=(0,0,0,0))
    elif keep_frame:
        from image_canvas import extend
        result = extend(image, (width,height), method, spec, plan, update)
    else:
        result = ImageOps.fit(image,(width,height),method=method)
    # Only sharpen enlarged pixels. Avoid another diffusion/VAE cycle and never
    # inject colors from the transparent matte into the visible edges.
    if scale>1.05 and spec.get('image_refine',True) and not plan.get('extend_only') and plan['medium']!='pixel' and result.mode=='RGB':
        result = result.filter(ImageFilter.UnsharpMask(radius=min(1.4,.55*scale),percent=32,threshold=5))
        plan['sharpened'] = True
    return result
