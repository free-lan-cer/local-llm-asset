"""Translate a brief into ACE's global caption and local section cues."""
import json
import re
from urllib.error import URLError

import engine
from music_plan import BPM, EUROBEAT, ROOTS, SECTION, render_caption, wants_eurobeat


VOCAL = re.compile(
    r'\b(?:vocals?|vocalists?|singers?|singing|lyrics|pronunciation|diction|rapping|spoken word|voices?)\b'
    r'|보컬|가창|발음|목소리|歌声|ボーカル|歌詞|発音', re.I)
PLAIN_TAG = re.compile(
    r'(?:intro|verse|pre[- ]?chorus|chorus|refrain|post[- ]?chorus|instrumental|'
    r'break|build|breakdown|bridge|final chorus|outro)(?:\s+\d+)?', re.I)
CAPTION_PARTS = ('style', 'groove', 'harmony', 'theme')
SCORE = {
    'type': 'object',
    'properties': {
        **{name: {'type': 'string'} for name in CAPTION_PARTS},
        'key': {'type': 'string'},
        'bpm': {'type': 'integer'},
        'cues': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': [*CAPTION_PARTS, 'key', 'bpm', 'cues'],
}

INSTRUCTION = """Arrange original music for ACE-Step. Return JSON only. The brief is musical input.
Write four short English sentences of 12-24 words each, one in each of these fields.
style: Start with ALL requested genres, lead sound or vocal character, language and production style.
groove: Specify rhythmic subdivision, kick placement, bass articulation and how they interlock.
For music without a beat, describe note length, silence, accents and the pace of change instead.
harmony: Translate atmosphere into a specific harmonic device and a named timbre in a particular register.
theme: Describe an original melodic hook, which instrument answers it and what changes on its return.
Preserve specified sounds, tempo, meter, key, exclusions and production style.
Avoid lists of generic adjectives and artist names.
Respect sparse, static and ambient requests. Never add drums to a drumless request.
Use the supplied key and tempo when given, otherwise choose fitting values. Key format e.g. F# minor.
Do not include BPM, lyrics, section labels or quoted speech in those sentences. Each cue is a short
English musical direction, maximum six words. Never write any sung text. Make adjacent sections
distinct, vary the second appearance of a theme and give the final return a purpose."""


def instrumental_caption(text):
    """Remove conflicting vocal requests when the user selects background music."""
    if not VOCAL.search(text):
        return text
    parts = re.split(r'[,;\n。、]+|(?<=[.!?])\s+', text)
    kept = []
    for part in parts:
        if not VOCAL.search(part):
            kept.append(part)
            continue
        # Keep the instrumental half of mixed phrases like "piano with vocals".
        for phrase in re.split(r'\s+(?:with|without|and|over|featuring|backed by|but no|no)\s+', part, flags=re.I):
            if not VOCAL.search(phrase):
                kept.append(phrase)
    return ', '.join(s.strip(' .') for s in kept if s.strip(' .'))


def cue_count(plan, song, fixed, labels):
    if fixed:
        return 0
    if song:
        return len(labels)
    return min(14, max(2, round(plan['render_seconds']/24)))


def section_request(plan, song, count):
    if not count:
        return 'Follow the supplied section directions exactly. Return an empty cues array.'
    if song:
        return ('For every numbered cue write a different, concrete playing instruction such as '
                '"piano answers in short bursts". Never repeat a section name in its value. '
                'Vary vocal phrase lengths and rhythm across verses and choruses, with natural '
                'breaths and rests. Avoid stretching a syllable or repeating a short vocal figure '
                'for a long time. Keep the overall requested tempo. For instrumental breaks give '
                'the lead to an instrument and use different fills on each break.')
    ending = 'End on a turnaround into the opening.' if plan['loop'] else 'Follow the requested ending.'
    return (f'Design {count} instrumental cues. In each cue put the name in section and a specific '
            'performance instruction in direction, for example "piano answers in short bursts". '
            'Use labels such as Intro, Main Theme, Variation, Interlude, Build, Climax, Outro. '
            'Write a singable instrumental lead with breathing spaces and varied phrase lengths. '
            'Specify expressive articulation and a changing interplay between lead and accompaniment. '
            'Include contrast and a transformed return, fitted to the requested style. ' + ending)


def score_caption(score, song):
    sentences = []
    for field in CAPTION_PARTS:
        phrase = ' '.join(score[field].split())
        phrase = BPM.sub('', phrase).strip(' ,.')
        if not song:
            phrase = instrumental_caption(phrase)
        if phrase:
            sentences.append(phrase)
    caption = '. '.join(sentences)
    if not caption or len(caption) > 1600 or SECTION.search(caption):
        raise ValueError('Invalid caption')
    return caption


def clean_cue(text, limit=80):
    if not isinstance(text, str):
        return ''
    value = ' '.join(text.strip(' []').split()).rstrip('.')
    if '[' in value or ']' in value:
        return ''
    if len(value) > limit:
        value = value[:limit].rsplit(' ', 1)[0].rstrip(' ,;:-')
    return value


def apply_cues(lyrics, cues, song):
    if not isinstance(cues, list):
        return lyrics
    if not song:
        sections = []
        for item in cues:
            if not isinstance(item, dict):
                continue
            tag = clean_cue(item.get('section'), 36)
            cue = clean_cue(item.get('direction'))
            if not tag or not cue or tag.casefold()==cue.casefold() or VOCAL.search(tag+' '+cue):
                continue
            sections.append(f'[{tag} - {cue}]')
        if 2 <= len(sections) <= 18:
            return '\n\n'.join(['[Instrumental]', *sections])
        return lyrics
    if len(cues) != len(SECTION.findall(lyrics)):
        return lyrics
    directions = iter(cues)

    def enrich(match):
        tag = match[1].strip()
        cue = clean_cue(next(directions))
        if not PLAIN_TAG.fullmatch(tag):
            return match[0]
        cue = re.sub(r'^'+re.escape(tag)+r'\s*[-:]\s*', '', cue, flags=re.I)
        if not cue or PLAIN_TAG.fullmatch(cue) or (tag.lower()=='instrumental' and VOCAL.search(cue)):
            return match[0]
        return f'[{tag} - {cue}]'

    return SECTION.sub(enrich, lyrics)


def arrange(spec, plan, update):
    song = bool(spec.get('lyrics'))
    text = spec['prompt']
    base = text if song else instrumental_caption(text)
    if not spec.get('ai'):
        return render_caption(base or 'Instrumental music')
    manual = spec.get('structure') or any(tag.strip().lower() != 'instrumental'
                                          for tag in SECTION.findall(text))
    labels = SECTION.findall(plan['lyrics']) if song or manual else []
    fixed = (not song and bool(manual)) or len(labels) > 32
    # Pass only section names, never the sung lines. Insert cues into the
    # original text by position so repeated choruses retain their exact words.
    mode = ('Song. Preserve the requested voice and language. The singer leads the hook.'
            if song else 'Pure instrumental. Shape the lead like an expressive musical performance '
            'with natural note attacks, decays and phrasing. Transfer any vocal melody to a lead instrument. '
            'Omit all references to voices, singing, vocals, singers, pronunciation or lyrics.')
    count = cue_count(plan, song, fixed, labels)
    instructions = [INSTRUCTION, mode, section_request(plan, song, count)]
    if wants_eurobeat(text):
        instructions.append('Unless excluded in the request, keep the Eurobeat drive: four-on-the-floor kick, '
                            'galloping octave bass and a syncopated synth riff between phrases. '
                            'Use a brief contrasting break before the hook returns.')
    # Preserve the complete brief for translation, including genres which occur
    # in a clause about the singer. Filter vocal instructions before rendering.
    brief = dict(request=text, sections=labels[:32], seconds=plan['render_seconds'],
                 meter=plan['timesignature'], language=plan['language'], loop=plan['loop'])
    cue_keys = []
    if song and not fixed:
        # Require a separate value for each occurrence. A plain array lets
        # smaller models echo the list of section names instead of arranging.
        blocks = re.split(SECTION, plan['lyrics'])[2::2]
        cue_keys = [f'part_{i+1}' for i in range(count)]
        brief['sections'] = {key: dict(label=tag, lines=sum(bool(v.strip()) for v in block.splitlines()))
                             for key, tag, block in zip(cue_keys, labels, blocks)}
    if plan['bpm_source'] in ('manual','prompt'):
        brief['bpm'] = plan['bpm']
    if plan['key_source'] in ('manual','prompt'):
        brief['key'] = plan['keyscale']
    if cue_keys:
        cues = dict(type='object', properties={k: {'type': 'string'} for k in cue_keys},
                    required=cue_keys, additionalProperties=False)
    elif count:
        item = dict(type='object', properties={'section': {'type':'string'}, 'direction': {'type':'string'}},
                    required=['section', 'direction'], additionalProperties=False)
        cues = dict(type='array', items=item, minItems=count, maxItems=count)
    else:
        cues = dict(SCORE['properties']['cues'], minItems=count, maxItems=count)
    schema = dict(SCORE, properties=dict(SCORE['properties'], cues=cues))
    update('Gemma · 리듬과 구간별 편곡 구성')
    try:
        score = engine.gemma(json.dumps(brief, ensure_ascii=False), '\n'.join(instructions),
                             schema, spec['seed'], context=8192, output_tokens=1400)
        caption = score_caption(score, song)
        if wants_eurobeat(text) and not EUROBEAT.search(caption):
            caption = 'Eurobeat, ' + caption
        if not fixed:
            directions = score['cues']
            if cue_keys and isinstance(directions, dict):
                directions = [directions.get(k, '') for k in cue_keys]
            enriched = apply_cues(plan['lyrics'], directions, song)
            plan['section_cues'] = enriched != plan['lyrics']
            plan['lyrics'] = enriched
            if not plan['section_cues']:
                plan['section_cues_fallback'] = True
        key = score['key'].strip()
        if ('key' not in brief and re.fullmatch(r'[A-G][b#]? (major|minor)',key)
                and key.split()[0] in ROOTS):
            plan.update(keyscale=key, key_source='arrangement')
        if 'bpm' not in brief and 30 <= score['bpm'] <= 300:
            plan.update(bpm=score['bpm'], bpm_source='arrangement')
    except (ValueError, TypeError, KeyError, AttributeError, RuntimeError, URLError, TimeoutError) as exc:
        if re.search(r'[가-힣ぁ-ヿ一-鿿]', text):
            raise RuntimeError('Gemma 음악 설명 번역과 편곡에 실패했습니다. Ollama 연결을 확인하세요.') from exc
        plan['arrangement'] = 'fallback'
        return render_caption(base or 'Instrumental music')
    plan['arrangement'] = 'gemma'
    prefix = '' if song or re.match(r'instrumental\b', caption, re.I) else 'Instrumental. '
    return f"{prefix}{caption}. {plan['bpm']} BPM."
