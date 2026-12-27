"""Resolve ACE controls without rewriting a music caption or invoking an LLM."""
import math
import re

import neural_audio

BPM = re.compile(r'(?<![\d.])(\d{2,3})\s*(?:b\.?p\.?m\.?|비피엠|박/분)|(?:bpm|비피엠|분당)\s*[:=]?\s*(\d{2,3})(?!\d)', re.I)
KEY = re.compile(r'(?<![a-z])([a-g])([#b♭♯]?)\s*(major|minor|maj|min|장조|단조|m)(?![a-z])', re.I)
METER = re.compile(r'(?<!\d)(?:([234])\s*/\s*4|(6)\s*/\s*8|4분의\s*([234])|8분의\s*(6))(?!\d)')
SECTION = re.compile(r'\[([^\[\]\n]{1,130})\]')
ENHARMONIC = {'Cb':'B', 'B#':'C', 'E#':'F', 'Fb':'E'}
ROOTS = ['C','C#','Db','D','D#','Eb','E','F','F#','Gb','G','G#','Ab','A','A#','Bb','B']
INSTRUMENTS = {
    'piano':r'\bpiano\b|피아노', 'synth brass':r'\bsynth(?:etic)? brass\b|신스\s*브라스',
    'trumpet':r'\btrumpets?\b|트럼펫', 'strings':r'\bstrings\b|현악|스트링',
    'violin':r'\bviolins?\b|바이올린', 'flute':r'\bflutes?\b|플루트',
    'electric guitar':r'electric guitars?|일렉\s*기타', 'acoustic guitar':r'acoustic guitars?|어쿠스틱\s*기타',
    'harp':r'\bharp\b|하프', 'synth lead':r'synth lead|신스\s*리드',
}

# An archive-style recording and a clean performance on vintage instruments
# are different requests. Only clarify the latter when the brief asks for it.
FILTERED = re.compile(r'\blo[- ]?fi\b|muffled|low[- ]?pass|band[- ]?limited|bitcrush|underwater|cassette|dusty|vinyl|먹먹|카세트|로파이', re.I)
VINTAGE_MIDI = re.compile(r'\b(?:midi|rompler|sound[ -]?canvas)\b|미디', re.I)
BRIGHT_ATTACK = re.compile(r'\b(?:crisp|punchy|bright|piercing|sparkling|brilliant)\b|선명|또렷|쨍한', re.I)
ATTACK_SOURCE = re.compile(r'\b(?:piano|trumpet|brass|snare|drums?|cymbals?|hi[- ]?hats?)\b|피아노|트럼펫|브라스|스네어|드럼|심벌', re.I)


def expects_bright_attacks(text):
    return bool(BRIGHT_ATTACK.search(text) and ATTACK_SOURCE.search(text) and not FILTERED.search(text))


def expects_melodic_changes(text):
    movement = re.search(r'arpeggio|counterpoint|call[- ]and[- ]response|piano runs|melodic variation|속주|대위|아르페지오|선율 변화', text, re.I)
    sustained = re.search(r'\b(?:drone|pedal tone|single note|ostinato)\b|드론|지속음', text, re.I)
    return bool(movement and not sustained)


def render_caption(text):
    vintage = re.search(r'\b(?:retro|vintage|nostalgic|rompler|sound[ -]?canvas)\b|레트로|복고', text, re.I)
    excluded_midi = re.search(r'\b(?:no|without|avoid)\s+(?:retro\s+)?midi\b', text, re.I)
    if not (vintage and VINTAGE_MIDI.search(text) and expects_bright_attacks(text)) or excluded_midi:
        return text
    # Put the requested players and articulation first. Keep the rest of the
    # brief, including its exclusions, in order. Do not invent instruments.
    clauses = [part.strip() for part in text.split(',') if part.strip()]
    attacks, rest = [], []
    for part in clauses:
        if re.fullmatch(r'(?:authentic\s+)?(?:retro|vintage)\s+midi\s+sound[.!]?', part, re.I):
            part = 'vintage MIDI instrument patches'
        audible = ATTACK_SOURCE.search(part) and BRIGHT_ATTACK.search(part)
        excluded = re.search(r'\b(?:no|without|avoid|exclude)\b', part, re.I)
        (attacks if audible and not excluded else rest).append(part)
    return ', '.join(attacks + rest).rstrip(' .') + '. Clean direct recording with clear upper harmonics.'


def tempo(text):
    match = BPM.search(text)
    if match:
        value = int(match[1] or match[2])
        if not 30 <= value <= 300:
            raise ValueError('프롬프트의 BPM을 30~300으로 입력하거나 고급 설정에서 지정해 주세요.')
        return value, 'prompt'
    for pattern, value in [
        (r'breakneck|very fast|high[- ]speed|초고속|매우 빠른', 176),
        (r'\bfast\b|up[- ]?tempo|energetic|빠른|긴박한', 150),
        (r'ambient|meditative|slow|느린|명상|잔잔', 72),
        (r'gentle|relaxed|lo[- ]?fi|여유|서정', 88),
    ]:
        if re.search(pattern, text, re.I):
            return value, 'hint'
    return 120, 'default'


def tonality(text):
    match = KEY.search(text)
    if match:
        root = match[1].upper() + match[2].lower().replace('♭','b').replace('♯','#')
        mode = 'major' if match[3]=='M' or match[3].lower() in ('maj','major','장조') else 'minor'
        return ENHARMONIC.get(root,root)+' '+mode, 'prompt'
    if re.search(r'\bmajor\b|장조|joyful|cheerful|경쾌|밝은', text, re.I):
        return 'G major', 'hint'
    if re.search(r'\bminor\b|mystical|melanchol|ominous|dark|단조|어두|비장|신비|애절', text, re.I):
        return 'D minor', 'hint'
    return 'C major', 'default'


def sections(text, override, loop, seconds):
    """Section labels are conditioning hints. Never supply prose as sung lyrics."""
    if override:
        if SECTION.sub('', override).strip():
            raise ValueError('곡 구성에는 [Intro - piano]처럼 대괄호로 감싼 구간만 입력해 주세요.')
        labels = SECTION.findall(override)
    else:
        labels = SECTION.findall(text)
    labels = [s.strip() for s in labels if s.strip() and s.strip().lower()!='instrumental']
    if not labels and not override and seconds >= 25:
        # Only use instruments actually mentioned in the request.
        voices = sorted((m.start(), name) for name, pattern in INSTRUMENTS.items()
                        if (m := re.search(pattern, text, re.I)) and
                        not re.search(r'\b(no|without)\s*$', text[:m.start()], re.I))
        first = voices[0][1] if voices else ''
        second = voices[1][1] if len(voices)>1 else ''
        climax = re.search(r'climax|crescendo|build.up|고조|클라이맥스|절정', text, re.I)
        if first and (second or climax) and not re.search(r'ambient|drone|앰비언트|드론', text, re.I):
            opening = 'Main Theme' if re.search(r'no intro|immediate|도입 없이',text,re.I) else 'Intro'
            drums = re.search(r'acoustic drums|어쿠스틱\s*드럼', text, re.I)
            bass = re.search(r'melodic bass|선율적(?:인)? 베이스|멜로딕 베이스', text, re.I)
            runs = first=='piano' and re.search(r'cascading piano|piano runs|피아노 속주', text, re.I)
            lead = 'cascading piano runs' if runs else first
            labels = [opening+' - '+lead+(', acoustic drums' if drums else ''),
                      'Main Theme'+(' - '+second+' lead' if second else '')+(', melodic bass' if bass else '')]
            if seconds >= 55:
                labels.append('Bridge - '+first+' variation')
            if climax:
                labels.append('Climax - '+first+(' and '+second if second else '')+(', full drums' if drums else ''))
            if loop:
                labels.append('Return to main theme')
    return '\n\n'.join(['[Instrumental]']+['['+s+']' for s in labels])


def make_plan(spec):
    text = spec['prompt']
    seconds = neural_audio.duration(spec)
    if spec.get('music_seconds') is None and 'bars' not in spec:
        seconds = 120
    bpm, tempo_from = (spec['bpm'],'manual') if spec.get('bpm') else tempo(text)
    key, key_from = (spec['keyscale'],'manual') if spec.get('keyscale') else tonality(text)
    if key.split()[0] not in ROOTS:
        raise ValueError('지원하지 않는 조성입니다.')
    match = METER.search(text)
    meter = spec.get('meter') or (next(v for v in match.groups() if v) if match else '4')
    loop = spec.get('loop_mode','auto')
    if loop == 'auto':
        loop = bool(re.search(r'\bloop(?:able|ing|ed)?\b|루프|반복\s*재생',text,re.I)
                    and not re.search(r'no loop|non[- ]?loop|without loop|루프\s*(없이|금지|아님)',text,re.I))
    else:
        loop = loop == 'on'
    # Reserve real music for a transition without shortening the requested export.
    render_seconds = min(600, math.ceil(seconds)+(max(5, math.ceil(seconds*.05)) if loop else 0))
    lyrics = spec.get('lyrics','').strip()
    language = 'unknown'
    if lyrics:
        if re.search(r'[가-힣]',lyrics):
            language = 'ko'
        elif re.search(r'[ぁ-ヿ]',lyrics):
            language = 'ja'
        elif re.search(r'[一-鿿]',lyrics):
            language = 'zh'
        elif re.search(r'[a-zA-Z]',lyrics):
            language = 'en'
        if not SECTION.search(lyrics):
            lyrics = '[Verse]\n'+lyrics
    else:
        lyrics = sections(text, spec.get('structure',''), loop, seconds)
    return dict(bpm=bpm, bpm_source=tempo_from, keyscale=key, key_source=key_from,
                timesignature=meter, loop=loop, render_seconds=render_seconds,
                lyrics=lyrics, language=language,
                planner=spec.get('music_planner',True))
