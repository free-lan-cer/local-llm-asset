"""Translate a brief into ACE's global caption and local section cues."""
import json
import re
import tempfile
from pathlib import Path
from urllib.error import URLError

import engine
from music_plan import (BPM, EUROBEAT, FILTERED, INSTRUMENTS, ROOTS, SECTION, TWO_STEP, VINTAGE_MIDI,
                        concept_request, flexible_pulse, render_caption, rhythmic_track, steady_texture, wants_eurobeat)


VOCAL = re.compile(
    r'\b(?:vocals?|vocalists?|singers?|singing|lyrics|pronunciation|diction|rapping|spoken word|voices?)\b'
    r'|\b(?:female|male|sung|soprano|baritone|choir|a cappella)\b'
    r'|보컬|가창|발음|목소리|여성\s*리드|남성\s*리드|歌声|ボーカル|歌詞|発音', re.I)
PLAIN_TAG = re.compile(
    r'(?:intro|verse|pre[- ]?chorus|chorus|refrain|post[- ]?chorus|instrumental|'
    r'break|build|breakdown|bridge|solo|final chorus|outro)(?:\s+\d+)?', re.I)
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
    text = re.sub(r'\bvocaloid[- ](?:inspired|style)\s*', 'synth-driven ', text,flags=re.I)
    text = re.sub(r'\b(?:clear |precise )?syllabic (?:articulation|delivery)\b','precise note attacks',text,flags=re.I)
    text = re.sub(r'\bsyllabic (?:verses?|phrasing)\b','short articulated melodic phrases',text,flags=re.I)
    text = re.sub(r'\b(?:beneath|under|behind) (?:the )?(?:lead )?vocals?\b','under the lead melody',text,flags=re.I)
    if not VOCAL.search(text):
        return text
    # Keep genre blends when a song brief is reused in instrumental mode.
    text = re.sub(r'\bvocal\s+(?=euro[ -]?beat|trance|house|j-?pop|dance|pop|jazz|rock)', '', text, flags=re.I)
    # Rhythm and breathing space belong to the melody even without a singer.
    text = re.sub(r'\bvocal\s+(?=hooks?\b|phrasing\b|rhythms?\b|verses?\b|melod\w+\b|lines?\b)', 'lead ', text, flags=re.I)
    parts = re.split(r'[,;\n。、]+|(?<=[.!?])\s+', text)
    kept = []
    for part in parts:
        if not VOCAL.search(part):
            kept.append(part)
            continue
        # Keep the instrumental half of mixed phrases like "piano with vocals".
        for phrase in re.split(r'\s+(?:with|without|and|over|featuring|backed by|but no|no)\s+', part, flags=re.I):
            if not VOCAL.search(phrase) and not re.fullmatch(
                    r'\s*(?:youthful|young|confident|sweet|powerful|airy|soft|delicate|clear|expressive)\s*',
                    phrase, re.I):
                kept.append(phrase)
    return ', '.join(s.strip(' .') for s in kept if s.strip(' .'))


def melody_players(text, *, instrumental=False):
    """Order named players by lead role, then by first mention."""
    choices = []
    instruments = {'electric piano': r'\b(?:electric piano|rhodes)\b|일렉(?:트릭)?\s*피아노',
                   'shamisen':r'\bshamisen\b|샤미센|三味線','saxophone':r'\bsax(?:ophone)?\b|색소폰',
                   'cello':r'\bcellos?\b|첼로','clarinet':r'\bclarinet\b|클라리넷',
                   **INSTRUMENTS, 'guitar': r'\bguitars?\b|기타'}
    if instrumental:
        instruments['synth lead'] = r'\bsynth(?:esizer)? (?:lead|motif|hook|melody)\b|신스\s*(?:리드|주제)'
    matched = []
    for name, pattern in instruments.items():
        for match in re.finditer(pattern, text, re.I):
            # An electric piano is one player, not two different keyboards.
            if any(a <= match.start() and match.end() <= b for a, b in matched):
                continue
            matched.append(match.span())
            before, after = text[:match.start()], text[match.end():]
            if (re.search(r'\b(?:no|avoid|without|exclude)\b[^,.;\n]*$', before, re.I)
                    or re.match(r'\s*(?:없이|제외|금지)', after)):
                continue
            lead = re.search(r'\b(?:lead|solo|main)\s*$', before, re.I) or re.match(
                r'\s*(?:lead\b|solo\b|plays the melody|리드|주선율)', after, re.I)
            priority = 0 if lead else 1
            if instrumental:
                # A featured guitar solo does not make guitar the lead of the entire track.
                if lead and re.search(r'\bsolo\b',lead[0],re.I):
                    priority = 2
                if not lead and re.match(r'\s*(?:counter[- ]?melod|accompaniment|backing|pads?\b|반주|대선율)',after,re.I):
                    priority = 3
            choices.append((priority, match.start(), name))
    return list(dict.fromkeys(name for _, _, name in sorted(choices)))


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
        if not flexible_pulse(text):
            instructions.append('Keep the same underlying pulse through transitions. Increase intensity by '
                                'subdivision or dynamics. Preserve the lead timbre and make the returning '
                                'theme recognizable. Return is a second verse, not the finale.')
        if wants_eurobeat(text) and not cover:
            instructions.append('Contrast sections by changing lead and register over the driving pulse. '
                                'Give the named players distinct turns. Break is a short reply to the hook. '
                                'Reserve the featured solo for the solo cue. Bring the opening hook back in final.')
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


def eurobeat_duet(text, meter, players):
    """Reserve space for the lead and the answering player over a continuous beat."""
    if (meter != '4' or len(players) < 2 or not wants_eurobeat(text) or not rhythmic_track(text)
            or TWO_STEP.search(text) or re.search(
                r'\b(?:half[- ]?time|tempo changes?|breakdown|hard stop|no kick|without drums)\b|'
                r'하프타임|템포 변화|브레이크다운|킥 없이', text, re.I)):
        return None
    if not re.search(r'call[- ]and[- ]response|counterpoint|trading phrases|answers?|대위|주고받|응답', text, re.I):
        return None
    lead, reply = players[:2]
    rising = 'rising ' if re.search(r'ascend|rising|상행|상승', text, re.I) else ''
    cues = {
        'intro': f'{reply} pickup, {lead} states the {rising}hook',
        'verse': 'offbeat chord stabs over a steady pulse',
        'chorus': f'{lead} holds the hook, {reply} fills the rests',
        'return': f'{reply} varies the hook, {lead} answers offbeat',
        'reprise': f'{lead} hook with a moving {reply} counterline',
        'break': f'short {reply} answer over the pulse',
        'final': f'{lead} and {reply} reunite on the opening hook in octaves',
        'outro': 'short cadence on the opening motif',
    }
    if re.search(r'\bbass(?:line)?\b|베이스', text, re.I) and not re.search(
            r'\b(?:no|without|avoid) bass\b|베이스\s*없이', text, re.I):
        cues['verse'] = 'syncopated bass between steady kicks'
        if re.search(r'four.on.the.floor|4.on.the.floor|포온더플로어', text, re.I):
            cues['verse'] = 'kick on every beat, electric bass pushes the offbeats' if re.search(
                r'electric bass|일렉 베이스', text, re.I) else 'kick on every beat, syncopated bass'
        cues['break'] = 'bass and kick continue under a short melodic reply'
    if re.search(r'chromatic|반음', text, re.I):
        cues['build'] = 'chromatic chord steps into the hook'
    if re.search(r'\bsolo\b|솔로', text, re.I) and not re.search(r'\b(?:no|without|avoid) solo\b|솔로\s*없이', text, re.I):
        solo = next((p for p in players if re.search(rf'\b{re.escape(p)} solo\b', text, re.I)), None)
        solo = solo or ('piano' if 'piano' in players and re.search(r'piano runs|피아노 속주', text, re.I) else lead)
        answer = reply if lead == solo else lead
        cues['solo'] = f'{solo} solo builds into a short {answer} answer'
    return cues


def duet_form(plan, text, duet):
    # One featured solo, even on a long request. No stop or tempo change
    # between the two hooks. Keep the return distinct from the first chorus.
    opening = 'Main Theme' if immediate_start(text) else 'Intro'
    ending = 'Turnaround' if plan['loop'] else 'Outro'
    count = cue_count(plan, True)
    form = [(2, opening), (4, 'Verse'), (7, 'Build'), (3, 'Chorus'),
            (9, 'Break'), (8, 'Verse'), (10, 'Chorus'), (11, 'Bridge'),
            (6, 'Solo' if 'solo' in duet else 'Instrumental'),
            (5, 'Final Chorus'), (2, ending)]
    return [dict(label=label) for minimum, label in form if minimum <= count]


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
    accents = ('short motif over the groove', 'rising hook with a cadence', 'answer in a different register')
    if re.search(r'\bfunk\b|펑크|ファンク', text, re.I):
        accents = ('sixteenth-note ghost accents', 'short stabs in the gaps', 'anticipate the downbeat')
    elif re.search(r'\btrance\b|트랜스|トランス', text, re.I):
        accents = ('interlocking arpeggios', 'long hook over offbeats', 'stagger the arpeggio accents')
    elif wants_eurobeat(text) and meter == '4':
        accents = ('galloping octave pulse', 'syncopated riff and replies', 'pickup before each downbeat')
    # Contrast varies between concepts, never between performances of one concept.
    contrast = [
        ('short answer over the groove', 'contrasting melodic contour', 'main theme with a new ending'),
        ('lighter backing', 'lead trades phrases with backing', 'main hook over a counterline'),
        ('pulse under short replies', 'rising sequence', 'main hook in octaves'),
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
        (10, 'Chorus', 'hook with counterline'),
        (11, 'Bridge', contrast[1]),
        (7, 'Solo', 'trade short phrases over the groove'),
        (8, 'Build', 'pickup into returning theme'),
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


def apply_sections(plan, text, cues, song, duet=None):
    lyrics = plan['lyrics']
    if song:
        parts = vocal_parts(lyrics, plan, not steady_texture(text))
    elif duet:
        parts = duet_form(plan, text, duet)
    else:
        parts = backing_parts(plan, text)
    seen = {}
    tags = []
    breaks, solo_index = [], None
    if song and duet:
        # A singer's brief can request a solo with just one [Instrumental].
        # Assign it to the last such break unless the user placed a solo.
        breaks = [i for i, part in enumerate(parts)
                  if re.fullmatch(r'instrumental(?:\s+\d+)?', part['label'].strip(), re.I)]
        explicit = any(re.match(r'\s*solo\b', part['label'], re.I) for part in parts)
        solo_index = breaks[-1] if breaks and 'solo' in duet and not explicit else None
    for index, part in enumerate(parts):
        label = part['label'].strip()
        key = re.sub(r'\s+\d+$', '', label.casefold())
        take = seen.get(key, 0)
        seen[key] = take+1
        role = section_role(label, take)
        if index in breaks:
            role = 'solo' if index == solo_index else 'break'
        if 'reprise' in cues and role=='chorus' and take:
            role = 'reprise'
        detail = cues.get(role, '')
        if plan['route']=='planned_bgm' and take and role=='build' and 'reprise' in cues:
            detail = 'staggered entries into the final melody'
        if role=='turnaround':
            detail = 'return to opening texture'
        change = '' if index in breaks else part.get('phrasing', '')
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
        return plain_caption(spec,plan,base)
    try:
        score = shared_score(spec, plan, update)
    except (ValueError, TypeError, KeyError, AttributeError, RuntimeError, URLError, TimeoutError) as exc:
        if re.search(r'[가-힣ぁ-ヿ一-鿿]', text):
            raise RuntimeError('Gemma 음악 설명 번역과 편곡에 실패했습니다. Ollama 연결을 확인하세요.') from exc
        plan['arrangement'] = 'fallback'
        return plain_caption(spec,plan,base)
    return apply_score(spec, plan, score)


def plain_caption(spec, plan, base):
    caption = render_caption(base or 'Instrumental music')
    if plan['route']!='planned_bgm':
        return caption
    return instrumental_direction(spec,plan,caption,melody_players(base,instrumental=True))


def groove_direction(text,plan):
    """Clarify timing only for requested styles with a regular metre."""
    if plan['timesignature']!='4' or flexible_pulse(text) or not rhythmic_track(text):
        return ''
    if re.search(r'\b(?:straight eighths?|straight feel|no swing|four.on.the.floor|no bass|no backbeat)\b|'
                 r'정박|스윙 없이|베이스 없이',text,re.I) or TWO_STEP.search(text) or wants_eurobeat(text):
        return ''
    if re.search(r'\b(?:electro[ -]?swing|swing jazz|swung eighths?)\b|일렉트로\s*스윙',text,re.I):
        return 'Swung eighths, syncopated pickups and rests against the backbeat.'
    if re.search(r'\b(?:jazz[ -]?(?:rock|fusion)|fusion drums)\b|재즈\s*(?:록|퓨전)',text,re.I):
        return 'Interlocking sixteenth-note accents, ghost notes and offbeat replies across the bar line.'
    if re.search(r'\b(?:j[ -]?rock|anime rock|pop rock)\b|제이록|팝록',text,re.I):
        return 'Snare backbeat on two and four, anticipated melodic entries and changing syncopated fills.'
    return ''


def movement_plan(plan, text, caption, players):
    """Schedule instrumental changes in 5 Hz planning codes, close to bar lines."""
    seconds = plan['render_seconds']
    if (seconds < 60 or flexible_pulse(text) or steady_texture(text) or
            re.search(r'\b(?:constant (?:energy|intensity|dynamics)|no (?:build|climax|breakdown)|'
                      r'unchanging|static harmony|uniform dynamics|microtonal|detuned|pitch bend|tape wobble)\b|'
                      r'강약\s*없이|일정한\s*(?:강도|세기)|클라이맥스\s*없이|미분음|디튠|피치 벤드',text,re.I)):
        return None
    lead = players[0] if players else 'lead instrument'
    answer = players[1] if len(players)>1 else lead
    attack = ('Open directly on the theme, keep the upper register in reserve.'
              if immediate_start(text) else 'Restrained opening, exposed midrange motif, room between phrases.')
    opening = f'{attack} Let {lead} set out a long line over sparse harmony.'
    development = (f'Bring in {answer} against the opening motif. Build momentum through moving inner voices, '
                   'tied notes across bar lines and delayed resolutions.')
    contrast = (f'Pull back the accompaniment. Shift the focus to {answer} in a lower register, '
                'new chord inversions, a descending answer and a moment of space before the rise.')
    rise = (f'Build in successive waves. Sequence fragments of the theme through changing chords, '
            f'let {answer} climb in shorter phrases, layer the accompaniment gradually, suspend the cadence.')
    peak = (f'Resolve the tension with the only full dynamic peak. Bring back the {lead} theme '
            'in wider voicings, extend the last phrase and let the backing breathe under the lead.')
    ending = ('Thin the layers and lead harmonically back into the opening pulse.'
              if plan['loop'] else 'Release the tension, recall the opening figure and settle into a clean cadence.')
    tags = [t for t in SECTION.findall(plan['lyrics']) if t.casefold()!='instrumental']
    groups = [[] for _ in range(6)]
    current = 0
    for tag in tags:
        name = tag.split(' - ',1)[0].strip().casefold()
        if name in ('outro','turnaround','return to main theme'):
            current = 5
        elif name in ('final chorus','climax'):
            current = 4
        elif name=='solo' or (current==2 and name=='build'):
            current = 3
        elif name in ('break','breakdown','bridge','instrumental') and current<3:
            current = 2
        elif name in ('build','chorus','response') and current==0:
            current = 1
        groups[current].append('['+tag+']')
    # The full production brief still conditions XL. For each planning call,
    # keep the shared genre and harmony without repeating every climax cue.
    clauses = [s.strip(' .') for s in re.split(r'[,;\n]+|(?<=[.!?])\s+',caption)]
    core = [s for s in clauses if s and not re.search(
        r'\b(?:finale?|intro|outro|breakdown|climax|solo|chorus|verses?|opening motif|second.half|'
        r'carries the main melody|instrumental$)\b',s,re.I)]
    common = core[:3]+[s for s in core[3:] if re.search(
        r'\b(?:chords?|harmon\w*|two.step|four.on.the.floor|groove|drumless|without|avoid|no)\b',s,re.I)]
    style = ', '.join(common) or 'Instrumental music'
    groove = groove_direction(text,plan)
    if groove:
        development += ' '+groove
    if (rhythmic_track(text) and not re.search(
            r'\b(?:trot|oom.pah|polka|enka|march|staccato|bouncy|vibrato|waltz)\b|트로트|폴카|엔카|행진곡|스타카토',text,re.I)):
        style += '. Connected melodic lines across the beat, restrained vibrato, asymmetrical accents'
    beats = 3 if plan['timesignature']=='6' else int(plan['timesignature'])
    bar = 5*60*beats/plan['bpm']
    total = 5*seconds
    grid = bar*4 if 4*bar<=total*.09 else bar
    boundaries = [0]
    for fraction in (.16,.38,.57,.76,.93):
        end = round(round(total*fraction/grid)*grid)
        if len(boundaries)==1:
            end = max(end,plan.get('opening',{}).get('codes',0)+10)
        boundaries.append(max(boundaries[-1]+25,min(end,total-25*(len(groups)-len(boundaries)))))
    boundaries.append(total)
    stages = []
    for i,(label,direction) in enumerate(zip(
            ('도입','전개','전환','고조','절정','연결' if plan['loop'] else '마무리'),
            (opening,development,contrast,rise,peak,ending))):
        default = ('Intro' if not immediate_start(text) else 'Main Theme','Verse','Bridge','Build','Final Chorus',
                   'Turnaround' if plan['loop'] else 'Outro')[i]
        cues = groups[i] or ['['+default+']']
        stages.append(dict(label=label,end=boundaries[i+1],direction=direction,
                           lyrics='\n\n'.join(['[Instrumental]',*cues])))
    return dict(style=style,context=max(20,min(60,round(4*bar))),stages=stages)


def instrumental_direction(spec, plan, caption, players):
    """Give an instrumental its own melodic foreground, separate from mix instructions."""
    text = spec['prompt']
    manual = spec.get('structure') or any(s.strip().casefold()!='instrumental' for s in SECTION.findall(text))
    if manual:
        return caption
    melodic = not re.search(r'\b(?:percussion only|drums only|no melody|no lead|atonal|rhythm only)\b|'
                             r'타악기만|드럼만|무조성|멜로디\s*없이',text,re.I)
    lines = []
    if melodic:
        lead = players[0] if players else 'the main instrument'
        plan['lead_instrument'] = lead
        if not spec.get('reference_id'):
            movements = movement_plan(plan,text,caption,players)
            if movements:
                plan['movements'] = movements
        # Keep vocal-like phrasing without providing dummy syllables to either encoder.
        if 'carries the main melody' not in caption:
            lines.append(f'{lead} carries the main melody.')
        if len(players)>1:
            lines.append(f'Between phrases, let {players[1]} answer and take a contrasting passage before the final theme.')
        lines.append('Alternate brief pickups with longer melodic arcs. Vary the cadence and harmony on the return.')
    if not flexible_pulse(text) and (rhythmic_track(text) or plan['bpm_source'] in ('prompt','manual')):
        lines.append(groove_direction(text,plan) or 'Keep a continuous underlying pulse through fills and transitions.')
    if not caption.lower().startswith('instrumental'):
        caption = 'Instrumental. '+caption
    caption = ' '.join([caption.rstrip(' .')+'.',*lines])
    plan['instrumental_mix'] = caption + (
        ' Natural note decay, clear separation, smooth upper harmonics and dynamic headroom.'
        if melodic else 'Defined transients, consistent space between layers.')
    return caption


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
    players = melody_players(text if original else text + ', ' + caption,
                             instrumental=plan['route']=='planned_bgm')
    lead = players[0] if players else 'instrumental lead'
    if original:
        caption = render_caption(BPM.sub('', caption).replace(', ,', ',').strip(' ,.')).rstrip(' .')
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
        duet = eurobeat_duet(text, plan['timesignature'], players)
        cues = {k: backing_cue(score['cues'][k], lead) for k in ROLES}
        if plan['route']=='planned_bgm' and not re.search(
                r'\b(?:sustained?|held notes?|pedal (?:tone|point)|drone|ostinato)\b|지속음|오스티나토',text,re.I):
            # Cached introductions can prescribe an unrequested high held note.
            # Do not lock the same LM prefix into every attempt in that case.
            if re.search(r'\b(?:sustained|held|droning)\b',cues['intro'],re.I):
                cues['intro'] = re.sub(r'\b(?:high,\s*)?(?:sustained|held|droning)\b',
                                       'short phrases with a clear release',cues['intro'],flags=re.I)
                plan['fresh_opening'] = True
        if plan['route']=='planned_bgm' and players:
            # Older shared scores sometimes placed final cadences in verse two.
            if re.search(r'\b(?:final|climax|triumphant ending)\b',cues['return'],re.I):
                cues['return'] = f'{lead} restates the opening phrase'
            if not cues['chorus'] or re.search(r'\b(?:chords?|accompaniment|drums?|backing)\b',cues['chorus'],re.I):
                cues['chorus'] = f'{lead} states the main hook'
            reply = players[1] if len(players)>1 else lead
            cues['reprise'] = f'varied {reply} theme, delayed entry and a new cadence'
            if len(players)>1 and not cues['solo'] and re.search(
                    r'\b(?:battle|duet|trading|call.and.response)\b|주고받|응답|대결',text,re.I):
                cues['solo'] = f'{lead} and {reply} exchange phrases'
        if duet:
            cues.update(duet)
            plan['lead_pair'] = players[:2]
        if not plan.get('fresh_opening'):
            common_opening(spec, plan, cues, instrumental, song)
        if song:
            cues = {k: short_direction(score['cues'][k], song=True) for k in ROLES}
            if duet:
                cues.update(duet)
                cues.update(chorus=f'{lead} replies between sung lines',
                            reprise=f'{players[1]} answers the vocal hook',
                            final=f'voice up front, {lead} and {players[1]} echo the last line')
        apply_sections(plan, text, cues, song, duet)
    if not song:
        if plan['route']=='planned_bgm':
            return instrumental_direction(spec,plan,instrumental,players)
        return instrumental
    if original and VOCAL.search(text):
        return render_caption(BPM.sub('', text).replace(', ,', ',').strip(' ,.')).rstrip(' .') + f". {plan['bpm']} BPM."
    voice = clean_cue(score['voice'], 240)
    if not voice or re.match(r'^(?:none|n/a|instrumental|no vocals?)\b', voice, re.I):
        voice = 'Expressive lead vocals'
    return f"{voice}. {caption}. {plan['bpm']} BPM."
