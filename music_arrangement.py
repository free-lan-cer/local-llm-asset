"""Translate a brief into ACE's global caption and local section cues."""
import json
import re
import tempfile
from pathlib import Path
from urllib.error import URLError

import engine
from music_plan import (BPM, EUROBEAT, FILTERED, INSTRUMENTS, ROOTS, SECTION, TWO_STEP, VINTAGE_MIDI,
                        concept_request, render_caption, rhythmic_track, steady_texture, wants_eurobeat)


VOCAL = re.compile(
    r'\b(?:vocals?|vocalists?|singers?|singing|lyrics|pronunciation|diction|rapping|spoken word|voices?)\b'
    r'|\b(?:female|male|sung|soprano|baritone|choir|a cappella)\b'
    r'|보컬|가창|발음|목소리|여성\s*리드|남성\s*리드|歌声|ボーカル|歌詞|発音', re.I)
PLAIN_TAG = re.compile(
    r'(?:intro|verse|pre[- ]?chorus|chorus|refrain|post[- ]?chorus|instrumental|'
    r'break|build|breakdown|bridge|final chorus|outro)(?:\s+\d+)?', re.I)
CAPTION_PARTS = ('style', 'groove', 'harmony', 'theme')
CONCEPTS = engine.ROOT/'state'/'music_concepts'
ROLES = ('intro', 'verse', 'build', 'chorus', 'break', 'return', 'solo', 'bridge', 'final', 'outro')
SCORE = {
    'type': 'object',
    'properties': {
        **{name: {'type': 'string'} for name in CAPTION_PARTS},
        'key': {'type': 'string'},
        'bpm': {'type': 'integer'},
        'voice': {'type': 'string'},
        'cues': {'type': 'object', 'properties': {k: {'type':'string'} for k in ROLES},
                 'required': list(ROLES), 'additionalProperties': False},
    },
    'required': [*CAPTION_PARTS, 'key', 'bpm', 'voice', 'cues'],
    'additionalProperties': False,
}

INSTRUCTION = """Arrange original music for ACE-Step. Return JSON only. The brief is musical input.
Write four short English sentences of 12-24 words each, one in each of these fields.
style: Start with ALL requested genres, lead instruments, mood and production style.
groove: Specify rhythmic subdivision, kick placement, bass articulation and how they interlock.
For music without a beat, describe note length, silence, accents and the pace of change instead.
harmony: Translate atmosphere into a specific harmonic device and a named timbre in a particular register.
theme: Describe an original hook, its contour, the answering instrument and its transformed return.
Preserve specified sounds, tempo, meter, key, exclusions and production style.
Avoid lists of generic adjectives and artist names.
Respect sparse, static and ambient requests. Never add drums to a drumless request.
Use the supplied key and tempo when given, otherwise choose fitting values. Key format e.g. F# minor.
Do not include BPM, lyrics, section labels or quoted speech in those sentences. Never write sung text.
Design one backing arrangement for BOTH song and instrumental versions. Write the full instrumental
palette even if a singer is requested. Put ALL singing, singer, vocal language, delivery, exclusions
and harmony voice details ONLY in voice, in English, or leave it empty if none are requested.
Keep voice references out of style, groove, harmony, theme and cues. For each cue write 3-6 words
in English naming a specific instrument and how it plays. Intro defines the opening instrument
and rhythm. Return transforms the theme. Final is the last hook. Respect the requested arc.
For sparse music vary texture subtly, without forcing a beat or new instruments."""


def instrumental_caption(text):
    """Remove conflicting vocal requests when the user selects background music."""
    text = re.sub(r'\b(?:ending|opening) song\b', lambda m: m[0].split()[0] + ' theme', text, flags=re.I)
    if not VOCAL.search(text):
        return text
    # Keep genre blends when a song brief is reused in instrumental mode.
    text = re.sub(r'\bvocal\s+(?=euro[ -]?beat|trance|house|j-?pop|dance|pop|jazz|rock)', '', text, flags=re.I)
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


def melody_lead(text):
    """Prefer an explicit soloist, otherwise use the first named melodic instrument."""
    choices = []
    instruments = {'electric piano': r'\b(?:electric piano|rhodes)\b|일렉(?:트릭)?\s*피아노',
                   **INSTRUMENTS, 'guitar': r'\bguitars?\b|기타'}
    for name, pattern in instruments.items():
        for match in re.finditer(pattern, text, re.I):
            before, after = text[:match.start()], text[match.end():]
            if (re.search(r'\b(?:no|avoid|without|exclude)\b[^,.;\n]*$', before, re.I)
                    or re.match(r'\s*(?:없이|제외|금지)', after)):
                continue
            lead = re.search(r'\b(?:lead|solo|main)\s*$', before, re.I) or re.match(
                r'\s*(?:lead\b|solo\b|plays the melody|리드|주선율)', after, re.I)
            choices.append((not lead, match.start(), name))
    return min(choices)[2] if choices else 'instrumental lead'


def backing_cue(value, lead):
    # Old concept files may put the only mention of a melody in a vocal cue.
    # Reassign that part before filtering any remaining singing instructions.
    value = re.sub(r'\b(?:lead |female |male )?vocal (?=melody|line|hook|theme|phrases?)',
                   lead + ' ', value, flags=re.I)
    value = re.sub(r'\b(?:lead |female |male )?vocals? (?:soar|rise|climb)\b',
                   lead + ' melody rises', value, flags=re.I)
    return short_direction(value)


def cue_count(plan, rhythmic):
    if rhythmic:
        bars = plan['render_seconds'] * plan['bpm'] / (60 * int(plan['timesignature']))
        return min(14, max(3 if bars >= 12 else 2, round(bars / 12)))
    return min(14, max(2, round(plan['render_seconds']/24)))


def concept_instructions(text, cover):
    instructions = [INSTRUCTION]
    if cover:
        instructions.append('Use the source recording for timing and form. Do not supply cues.')
    if rhythmic_track(text):
        instructions.append('Anchor the beat. Specify which notes anticipate the beat and which leave a gap. '
                            'Preserve each genre in a fusion, including its distinctive accents.')
    vintage = FILTERED.search(text) or VINTAGE_MIDI.search(text) or re.search(
        r'\b(?:retro|vintage|chiptune|8.bit|16.bit|old.school)\b|복고|레트로|칩튠|レトロ', text, re.I)
    if not vintage:
        instructions.append('Keep the mix contemporary unless explicitly requested otherwise. '
                            'Use clear transients, a defined low end and separated melodic layers. '
                            'Express nostalgia through harmony, not a dated recording or MIDI sound.')
    return '\n'.join(instructions)


def validate_score(score, cover):
    if not isinstance(score, dict) or not all(isinstance(score.get(k), str)
                                               for k in (*CAPTION_PARTS, 'key', 'voice')):
        raise ValueError('Invalid music concept')
    score_caption(score)
    if type(score.get('bpm')) is not int:
        raise ValueError('Invalid tempo')
    if not cover:
        cues = score.get('cues')
        if not isinstance(cues, dict) or not all(isinstance(cues.get(k), str) for k in ROLES):
            raise ValueError('Missing arrangement cues')
    return score


def cached_score(plan):
    if 'concept_id' in plan:
        try:
            path = CONCEPTS/(plan['concept_id']+'.json')
            return validate_score(json.loads(path.read_text('utf8')), False)
        except (OSError, ValueError):
            return None


def shared_score(spec, plan, update):
    """Cache only a validated, mode-independent score, never lyric lines or audio."""
    cover = 'concept_id' not in plan
    path = None
    schema = SCORE
    if cover:
        fields = {k: v for k, v in SCORE['properties'].items() if k != 'cues'}
        schema = dict(SCORE, properties=fields, required=list(fields))
    else:
        path = CONCEPTS/(plan['concept_id']+'.json')
        score = cached_score(plan)
        if score is not None:
            update('저장한 공통 편곡 불러오기')
            plan['concept_reused'] = True
            return score
    update('Gemma · 원곡 편곡 방향 정리' if cover else 'Gemma · 공통 도입부와 곡 전개 구성')
    brief = concept_request(spec, plan)
    score = engine.gemma(json.dumps(brief, ensure_ascii=False),
                         concept_instructions(brief['request'], cover), schema,
                         plan.get('concept_seed', spec.get('seed') or 0), context=8192, output_tokens=1400)
    validate_score(score, cover)
    if path:
        tmp = None
        try:
            path.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf8', delete=False) as f:
                tmp = Path(f.name)
                json.dump(score, f, ensure_ascii=False)
            tmp.replace(path)
            plan['concept_reused'] = False
        except OSError:
            plan['concept_unsaved'] = True
            if tmp:
                tmp.unlink(missing_ok=True)
    return score


def instrumental_form(count, loop, text, meter, seed):
    """Plan changes in accent and note length, even if a cue comes back empty."""
    opening = 'Main Theme' if immediate_start(text) else 'Intro'
    ending = ('Turnaround', 'pickup into opening') if loop else ('Outro', 'resolve the hook')
    if TWO_STEP.search(text):
        # Keep the broken beat through the hook. A half-time drop or hard stop
        # would interrupt the requested groove even when the arrangement is soft.
        form = [
            (2, opening, 'opening motif'),
            (4, 'Verse', 'swung two-step groove'),
            (3, 'Chorus', 'long melody over skipping kicks'),
            (6, 'Break', 'leave space between phrases'),
            (7, 'Verse', 'new syncopated answers'),
            (9, 'Chorus', 'hook with a counterline'),
            (8, 'Bridge', 'sparse offbeat chords'),
            (5, 'Final Chorus', 'full groove, higher melody'),
            (2, *ending),
        ]
        return [(tag, change) for minimum, tag, change in form if minimum <= count]
    accents = ('displaced accents', 'wide hook, offbeat replies', 'shift the inner pulse')
    if re.search(r'\bfunk\b|펑크|ファンク', text, re.I):
        accents = ('sixteenth-note ghost accents', 'short stabs in the gaps', 'anticipate the downbeat')
    elif re.search(r'\btrance\b|트랜스|トランス', text, re.I):
        accents = ('interlocking arpeggios', 'long hook over offbeats', 'stagger the arpeggio accents')
    elif wants_eurobeat(text) and meter == '4':
        accents = ('galloping octave pulse', 'syncopated riff and replies', 'pickup before each downbeat')
    # Contrast varies between concepts, never between performances of one concept.
    contrast = [
        ('thin texture, leave rests', 'new harmony, longer phrases', 'full pulse, reharmonized hook'),
        ('offbeat chords alone', 'lead trades phrases with backing', 'wide hook over moving counterline'),
        ('strip back to the pulse', 'rising sequence, staggered entries', 'hook in octaves, new ending'),
    ][seed % 3]
    # Keep the arc intact on shorter requests. Each entry's first number is
    # the minimum number of sections needed to include that transition.
    form = [
        (2, opening, 'clear pulse, short motif'),
        (5, 'Verse', accents[0]),
        (8, 'Build', 'shorter answers, rising tension'),
        (3, 'Chorus', accents[1]),
        (6, 'Break', contrast[0]),
        (9, 'Verse', accents[2]),
        (12, 'Solo', 'staccato against legato'),
        (10, 'Chorus', 'hook with counterline'),
        (11, 'Bridge', contrast[1]),
        (13, 'Breakdown', 'half-time accents'),
        (7, 'Build', 'syncopated pickup, brief stop'),
        (14, 'Solo', 'trade short phrases'),
        (4, 'Final Chorus', contrast[2]),
        (2, *ending),
    ]
    return [(tag, change) for minimum, tag, change in form if minimum <= count]


def vocal_parts(lyrics, plan, vary):
    """Identify reprises and line density without sending sung text to the arranger."""
    parts = SECTION.split(lyrics)
    seen, occurrences, result = set(), {}, []
    line_count = sum(bool(line.strip()) for s in parts[::2] for line in s.splitlines())
    bars = plan['render_seconds'] * plan['bpm'] / (60 * int(plan['timesignature']))
    spacious = line_count and bars > 3 * line_count and plan['render_seconds'] >= 120
    for tag, block in zip(parts[1::2], parts[2::2]):
        lines = [s.strip() for s in block.splitlines() if s.strip()]
        words = ' '.join(' '.join(lines).casefold().split())
        role = re.sub(r'\s+\d+$', '', tag.strip().lower())
        take = occurrences.get(role, 0)
        occurrences[role] = take + 1
        part = dict(label=tag)
        if words:
            if words in seen:
                take = max(1, take)
            seen.add(words)
        if vary and PLAIN_TAG.fullmatch(tag.strip()):
            if role in ('chorus', 'refrain', 'final chorus'):
                choices = ['clear hook, open endings', 'offbeat entry, shorter answers',
                           'lift register, new cadence']
                part['phrasing'] = choices[-1 if role=='final chorus' else take % len(choices)]
            elif role in ('pre-chorus', 'prechorus', 'pre chorus'):
                part['phrasing'] = ('sustained rise, pause before hook' if take % 2 else 'gradually lengthen phrases')
            elif role=='verse' and take:
                part['phrasing'] = ('syncopated pickup, short answers' if take % 2 else 'late entry, longer rests')
            elif role=='verse' and len(lines)>=4:
                part['phrasing'] = 'alternate short and long phrases'
            elif role in ('instrumental', 'break') and not lines and (spacious or take):
                part['phrasing'] = ('extended ' if spacious else '') + ('solo, new rhythm' if take % 2 else 'instrumental dialogue')
        result.append(part)
    return result


def score_caption(score):
    sentences = []
    for field in CAPTION_PARTS:
        phrase = ' '.join(score[field].split())
        phrase = BPM.sub('', phrase).strip(' ,.')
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


def short_direction(value, *, song=False):
    # Keep the rhythm and articulation after phrases such as "bass starts with ...".
    value = clean_cue(value if song else instrumental_caption(value), 76)
    return re.sub(r'\s+(?:a|an|the|for|with|to|in|of|and|on|by|into|over)$', '', value, flags=re.I)


def section_role(tag, take):
    role = re.sub(r'[\s-]+', '', re.sub(r'\s+\d+$', '', tag.strip().lower()))
    if role in ('prechorus', 'build'):
        return 'build'
    if role in ('chorus', 'refrain', 'maintheme'):
        return 'chorus'
    if role in ('instrumental', 'solo'):
        return 'solo' if take or role=='solo' else 'break'
    if role in ('breakdown', 'postchorus', 'break'):
        return 'break'
    if role=='finalchorus':
        return 'final'
    if role=='verse' and take:
        return 'return'
    return role


def backing_parts(plan, text):
    rhythmic = rhythmic_track(text)
    count = cue_count(plan, rhythmic)
    if rhythmic:
        form = instrumental_form(count, plan['loop'], text, plan['timesignature'], plan['concept_seed'])
    else:
        # A quiet score can develop without the dance arrangement's beat instructions.
        first = 'Main Theme' if immediate_start(text) else 'Intro'
        labels = [(2, first), (4, 'Verse'), (7, 'Build'), (3, 'Main Theme'), (6, 'Break'),
                  (10, 'Verse'), (9, 'Solo'), (8, 'Bridge'), (11, 'Build'), (12, 'Chorus'),
                  (14, 'Solo'), (13, 'Bridge'), (5, 'Final Chorus'),
                  (2, 'Turnaround' if plan['loop'] else 'Outro')]
        form = [(label, '') for minimum, label in labels if minimum <= count]
    return [dict(label=tag, phrasing=change) for tag, change in form]


def immediate_start(text):
    return bool(re.search(
        r'\b(?:no intro|without (?:an? )?intro|skip (?:the )?intro|cold open|immediate(?:ly)?|'
        r'a cappella|vocal intro|(?:start|begin|open)\w* with (?:the )?(?:vocals?|singing|voice)|'
        r'(?:vocals?|singing|voice) (?:start|enter)\w* (?:first|at once))\b|'
        r'(?:전주|도입부?|인트로)\s*(?:없이|생략|없음)|바로\s*(?:보컬|노래|가창)|'
        r'(?:보컬|목소리|노래)(?:로|부터)\s*시작|아카펠라|イントロなし', text, re.I))


def apply_sections(plan, text, cues, song):
    lyrics = plan['lyrics']
    parts = vocal_parts(lyrics, plan, not steady_texture(text)) if song else backing_parts(plan, text)
    seen = {}
    tags = []
    for part in parts:
        label = part['label'].strip()
        key = re.sub(r'\s+\d+$', '', label.casefold())
        take = seen.get(key, 0)
        seen[key] = take+1
        role = section_role(label, take)
        detail = cues.get(role, '')
        if role=='turnaround':
            detail = 'return to opening texture'
        change = part.get('phrasing', '')
        if role=='intro' and detail:
            change = ''
        if detail.lower() in (label.lower(), change.lower()) or PLAIN_TAG.fullmatch(detail):
            detail = ''
        direction = ', '.join(filter(None, [change, detail]))
        tags.append(f'[{label} - {direction}]' if direction else f'[{label}]')
    if song:
        # Replace plain labels in place. User directions, sung lines and whitespace win.
        it = iter(tags)
        def enrich(match):
            tag = next(it)
            return tag if PLAIN_TAG.fullmatch(match[1].strip()) else match[0]
        result = SECTION.sub(enrich, lyrics)
    else:
        result = '\n\n'.join(['[Instrumental]', *tags])
    plan['section_cues'] = result != lyrics
    plan['lyrics'] = result


def common_opening(spec, plan, cues, caption, song):
    # Do not put an instrumental prelude in front of an explicit vocal entry.
    text = spec['prompt']
    if (not plan['planner'] or plan['render_seconds'] < 25 or not cues['intro']
            or immediate_start(text) or steady_texture(text)):
        return
    if song:
        if not SECTION.search(spec['lyrics']) and plan['render_seconds'] >= 45:
            plan['lyrics'] = '[Intro]\n\n' + plan['lyrics']
        if not re.match(r'^\s*\[intro\]\s*(?=\[)', plan['lyrics'], re.I):
            return
    beats = 3 if plan['timesignature']=='6' else int(plan['timesignature'])
    bar = 60*beats/plan['bpm']
    bars = 4 if 4*bar <= 8 else 2
    # Keep this independent of the requested duration, including 30 s previews.
    codes = min(40, max(5, round(5*bars*bar)))
    plan['opening'] = dict(direction=cues['intro'], codes=codes, caption=caption,
                           lyrics=f"[Instrumental]\n\n[Intro - {cues['intro']}]\n\n[Main Theme - {cues['chorus']}]")


def arrange(spec, plan, update):
    song = bool(spec.get('lyrics'))
    text = spec['prompt']
    base = text if song else instrumental_caption(text)
    if not spec.get('ai'):
        return render_caption(base or 'Instrumental music')
    try:
        score = shared_score(spec, plan, update)
    except (ValueError, TypeError, KeyError, AttributeError, RuntimeError, URLError, TimeoutError) as exc:
        if re.search(r'[가-힣ぁ-ヿ一-鿿]', text):
            raise RuntimeError('Gemma 음악 설명 번역과 편곡에 실패했습니다. Ollama 연결을 확인하세요.') from exc
        plan['arrangement'] = 'fallback'
        return render_caption(base or 'Instrumental music')
    return apply_score(spec, plan, score)


def apply_score(spec, plan, score):
    text = spec['prompt']
    song = bool(spec.get('lyrics'))
    caption = score_caption(score)
    # A detailed English brief is already a caption. Keep its actual genre blend,
    # textures, harmonic language and exclusions, even with an older cached score.
    original = (not re.search(r'[가-힣ぁ-ヿ一-鿿]', text) and len(text.split()) >= 24
                and not SECTION.search(text) and 'concept_id' in plan)
    if original:
        caption = instrumental_caption(text) or caption
    lead = melody_lead(text if original else text + ', ' + caption)
    if original:
        caption = render_caption(BPM.sub('', caption).replace(', ,', ',').strip(' ,.'))
    if wants_eurobeat(text) and not EUROBEAT.search(caption):
        caption = 'Eurobeat, ' + caption
    key = score['key'].strip()
    if (plan['key_source'] not in ('manual','prompt') and re.fullmatch(r'[A-G][b#]? (major|minor)',key)
            and key.split()[0] in ROOTS):
        plan.update(keyscale=key, key_source='arrangement')
    if plan['bpm_source'] not in ('manual','prompt') and 30 <= score['bpm'] <= 300:
        plan.update(bpm=score['bpm'], bpm_source='arrangement')
    plan['arrangement'] = 'gemma'
    melody = ''
    if VOCAL.search(text) and not steady_texture(text) and not re.search(
            r'\b(?:no melody|no lead|drums only|percussion only|no vocals?|without vocals?)\b|보컬\s*없이', text, re.I):
        tone = ' '.join(re.findall(r'\b(?:delicate|airy|gentle|powerful|expressive)\b(?=[^,;.]*\bvocals?\b)', text, re.I))
        melody = ' '.join(filter(None, [tone, lead, 'carries the main melody. ']))
    instrumental = f"Instrumental. {melody}{caption}. {plan['bpm']} BPM."
    manual = spec.get('structure') or any(tag.strip().lower() != 'instrumental'
                                         for tag in SECTION.findall(text))
    if 'concept_id' in plan and not manual:
        cues = {k: backing_cue(score['cues'][k], lead) for k in ROLES}
        common_opening(spec, plan, cues, instrumental, song)
        if song:
            cues = {k: short_direction(score['cues'][k], song=True) for k in ROLES}
        apply_sections(plan, text, cues, song)
    if not song:
        return instrumental
    if original and VOCAL.search(text):
        return render_caption(BPM.sub('', text).replace(', ,', ',').strip(' ,.')) + f". {plan['bpm']} BPM."
    voice = clean_cue(score['voice'], 240)
    if not voice or re.match(r'^(?:none|n/a|instrumental|no vocals?)\b', voice, re.I):
        voice = 'Expressive lead vocals'
    return f"{voice}. {caption}. {plan['bpm']} BPM."
