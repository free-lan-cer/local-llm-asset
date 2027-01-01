"""Resolve ACE controls and instrumental arrangement hints locally."""
import hashlib
import json
import math
import re
import unicodedata

from engine import ACE_MAX_SECONDS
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
EUROBEAT = re.compile(r'\beuro[ -]?beat\b|유로\s*비트|ユーロビート', re.I)
TWO_STEP = re.compile(r'\b(?:UK garage|UKG|(?:two|2)[ -]?step)\b|투스텝|투 스텝|유케이 개러지', re.I)


def wants_eurobeat(text):
    return any(not re.search(r'\b(?:no|without|avoid|exclude)\s+$', text[:m.start()], re.I)
               and not re.match(r'\s*(?:제외|없이|금지|は不要|なし)', text[m.end():])
               for m in EUROBEAT.finditer(text))


def expects_bright_attacks(text):
    return bool(BRIGHT_ATTACK.search(text) and ATTACK_SOURCE.search(text) and not FILTERED.search(text))


def expects_melodic_changes(text):
    movement = re.search(r'arpeggio|counterpoint|call[- ]and[- ]response|piano runs|melodic variation|속주|대위|아르페지오|선율 변화', text, re.I)
    sustained = re.search(r'\b(?:drone|pedal tone|single note|ostinato)\b|드론|지속음', text, re.I)
    return bool((movement or wants_eurobeat(text)) and not sustained)


def steady_texture(text):
    """Leave intentional repetition alone without excluding a moving lead over an ostinato."""
    if re.search(r'\bostinato\w*\b|오스티나토', text, re.I) and not re.search(
            r'\b(?:dance|counterpoint|variation|modulation\w*|euro[ -]?beat|trance)\b|변주|대위|전조|유로비트', text, re.I):
        return True
    return bool(re.search(
        r'\b(?:drone|ambient|single note|static texture|hypnotic loop|unchanging|strict repetition|'
        r'identical repeats?|minimalist loop)\b|드론|앰비언트|한\s*음만|변화\s*없이|그대로\s*반복|반복만\s*유지', text, re.I))


def rhythmic_track(text):
    if steady_texture(text) or re.search(
            r'\b(?:drumless|beatless|free tempo|rubato|ambient|no drums|without percussion)\b'
            r'|드럼\s*없이|무박|앰비언트|루바토', text, re.I):
        return False
    return wants_eurobeat(text) or bool(TWO_STEP.search(text)) or bool(re.search(
        r'\b(?:dance|funk|trance|house|techno|disco|drum and bass|edm|groov\w*|syncopat\w*|'
        r'breakbeat|rhythmic\w*|offbeat|four.on.the.floor|driving drums|rock|j-?pop|metal|fusion drums|'
        r'electro[ -]?swing|swing jazz|jazz[ -]?fusion)\b|일렉트로\s*스윙|재즈\s*(?:록|퓨전)|탄막|댄스|리드미컬|리듬감|'
        r'그루브|싱코페이션|당김음|트랜스|ダンス|グルーヴ', text, re.I))


def flexible_pulse(text):
    """Do not penalize intentional changes of tempo or metre."""
    return bool(re.search(
        r'\b(?:rubato|free[- ]time|free tempo|beatless|drumless|tempo (?:shifts?|changes?|map)|'
        r'variable tempo|ritardando|accelerando|polymeter|changing (?:meter|metre)|mixed meters?)\b|'
        r'템포\s*(?:변화|변경)|변박|루바토|무박|박자\s*(?:전환|변경)',text,re.I))


def instrumental_sections(first, second, text, loop, seconds, immediate):
    """Give contrasting parts different roles, leaving melody and timing to ACE."""
    drums = ''
    if re.search(r'acoustic drums|어쿠스틱\s*드럼', text, re.I):
        drums = 'acoustic drums'
    elif re.search(r'\bdrums?\b|드럼', text, re.I):
        drums = 'drums'
    bass = re.search(r'melodic (?:electric )?bass|선율적(?:인)? 베이스|멜로딕 베이스', text, re.I)
    rhythm = ', '.join(name for name in ('melodic bass' if bass else '', drums) if name)
    backing = ', ' + rhythm if rhythm else ''
    labels = [('Theme' if immediate else 'Intro') + ' - ' + first + ' lead' + backing,
              'Verse - ' + second + ' melody, short ' + first + ' answers',
              'Chorus - ' + first + ' and ' + second + ' in harmony' + backing]
    if seconds >= 120:
        labels.extend(['Breakdown - softer ' + first + ' solo, sparse accompaniment',
                       'Build - ' + second + ' returns, rising intensity' + backing])
    labels.extend(['Bridge - new harmonic progression, ' + first + ' and ' + second + ' trade phrases',
                   'Final Chorus - main theme in a higher register, full ensemble'])
    if loop:
        labels.append('Turnaround - lead back to the opening phrase')
    return labels


def render_caption(text):
    vintage = re.search(r'\b(?:retro|vintage|nostalgic|rompler|sound[ -]?canvas)\b|레트로|복고', text, re.I)
    excluded_midi = re.search(r'\b(?:no|without|avoid)\s+(?:retro\s+)?midi\b', text, re.I)
    if not (vintage and VINTAGE_MIDI.search(text) and expects_bright_attacks(text)) or excluded_midi:
        return text
    if re.search(r'\bmodern\b|현대적|모던', text, re.I):
        # A retro patch on one player does not imply a brightened master.
        # Keep the genre first and leave the user's mix direction intact.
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


def section_labels(text, override, loop, seconds):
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
            if second and seconds >= 80 and expects_melodic_changes(text):
                return instrumental_sections(first, second, text, loop, seconds, opening=='Main Theme')
            drums = re.search(r'acoustic drums|어쿠스틱\s*드럼', text, re.I)
            bass = re.search(r'melodic bass|선율적(?:인)? 베이스|멜로딕 베이스', text, re.I)
            runs = first=='piano' and re.search(r'cascading piano|piano runs|피아노 속주', text, re.I)
            lead = 'cascading piano runs' if runs else first
            labels = [opening+' - '+lead+(', acoustic drums' if drums else ''),
                      ('Response' if opening=='Main Theme' else 'Main Theme')+
                      (' - '+second+' lead' if second else '')+(', melodic bass' if bass else '')]
            if seconds >= 55:
                labels.append('Bridge - '+first+' variation')
            if climax:
                labels.append('Climax - '+first+(' and '+second if second else '')+(', full drums' if drums else ''))
            if loop:
                labels.append('Return to main theme')
    return labels


def sections(text, override, loop, seconds):
    labels = section_labels(text, override, loop, seconds)
    return '\n\n'.join(['[Instrumental]']+['['+s+']' for s in labels])


def label_stanzas(lyrics):
    """Give unlabelled stanzas roles without changing their words or spacing."""
    if SECTION.search(lyrics):
        return lyrics
    parts = re.split(r'((?:\r?\n[ \t]*){2,})', lyrics)
    if len(parts) < 3 or len(parts) > 63:
        return '[Verse]\n' + lyrics
    stanzas = [' '.join(s.split()).casefold() for s in parts[::2]]
    verse = 0
    for index, stanza in enumerate(stanzas):
        if stanzas.count(stanza) > 1:
            tag = 'Chorus'
        else:
            verse += 1
            tag = f'Verse {verse}'
        parts[index*2] = f'[{tag}]\n' + parts[index*2]
    return ''.join(parts)


def concept_request(spec, plan):
    # The two modes share one musical brief. Keep key names case-sensitive (CM vs Cm).
    request = ' '.join(unicodedata.normalize('NFC', spec['prompt']).split())
    brief = dict(request=request, meter=plan['timesignature'])
    if plan['bpm_source'] in ('manual', 'prompt'):
        brief['bpm'] = plan['bpm']
    if plan['key_source'] in ('manual', 'prompt'):
        brief['key'] = plan['keyscale']
    return brief


def plan_identity(spec, plan):
    # Stable across processes, lyric edits, preview lengths, loop settings and audio seeds.
    payload = json.dumps(concept_request(spec, plan), ensure_ascii=False, sort_keys=True)
    digest = hashlib.blake2s(('music-v1\n'+payload).encode(), digest_size=16).hexdigest()
    variation = spec.get('music_variation', 1)
    seed = int(digest[:8], 16) % 2**31
    # A different variation redraws the continuation, keeping the opening intact.
    return dict(concept_id=digest, concept_seed=seed, variation=variation,
                planner_seed=(int(digest[8:16], 16) + (variation-1)*1000003) % 2**31)


def make_plan(spec):
    text = spec['prompt']
    cover = bool(spec.get('reference_id')) and spec.get('reference_mode')=='cover'
    seconds = neural_audio.duration(spec)
    if spec.get('music_seconds') is None and 'bars' not in spec:
        seconds = 120
    bpm, tempo_from = (spec['bpm'],'manual') if spec.get('bpm') else tempo(text)
    key, key_from = (spec['keyscale'],'manual') if spec.get('keyscale') else tonality(text)
    if key.split()[0] not in ROOTS:
        raise ValueError('지원하지 않는 조성입니다.')
    match = METER.search(text)
    meter = spec.get('meter') or (next(v for v in match.groups() if v) if match else '4')
    loop = 'off' if cover else spec.get('loop_mode','auto')
    if loop == 'auto':
        loop = bool(re.search(r'\bloop(?:able|ing|ed)?\b|루프|반복\s*재생',text,re.I)
                    and not re.search(r'no loop|non[- ]?loop|without loop|루프\s*(없이|금지|아님)',text,re.I))
    else:
        loop = loop == 'on'
    # Reserve real music for a transition without shortening the requested export.
    render_seconds = min(ACE_MAX_SECONDS, math.ceil(seconds)+(max(5, math.ceil(seconds*.05)) if loop else 0))
    lyrics = re.sub(r'\\[ \t]*(?=\r?$)', '', spec.get('lyrics',''), flags=re.M).strip()
    language = 'unknown'
    if lyrics:
        words = SECTION.sub('', lyrics)
        if re.search(r'[가-힣]',words):
            language = 'ko'
        elif re.search(r'[ぁ-ヿ]',words):
            language = 'ja'
        elif re.search(r'[一-鿿]',words):
            language = 'zh'
        elif re.search(r'[a-zA-Z]',words):
            language = 'en'
        lyrics = label_stanzas(lyrics)
    elif cover and not spec.get('structure') and not SECTION.search(text):
        lyrics = '[Instrumental]'
    else:
        lyrics = sections(text, spec.get('structure',''), loop, seconds)
    # Use the same semantic music planner for melodic XL instrumentals and songs.
    # Keep intentionally static textures, explicit overrides and covers independent.
    planner = spec.get('music_planner')
    if cover:
        route, planner = 'cover', False
    elif planner is not None:
        route = 'manual'
    elif not spec.get('lyrics', '').strip() and spec.get('music_model') == 'ace_step_15_xl_sft':
        planner = not steady_texture(text)
        route = 'planned_bgm' if planner else 'direct_bgm'
    else:
        route, planner = 'planned', True
    plan = dict(bpm=bpm, bpm_source=tempo_from, keyscale=key, key_source=key_from,
                timesignature=meter, loop=loop, render_seconds=render_seconds,
                lyrics=lyrics, language=language,
                planner=planner, route=route)
    if not cover:
        plan.update(plan_identity(spec, plan))
    return plan
