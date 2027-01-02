"""Small offline regression tests. No model loads, rendering or saved assets."""
import unittest
from unittest.mock import patch

import numpy as np

import ace_audio
from assets import Spec, batch_jobs, new_job
from music_arrangement import ROLES, apply_score, melody_players
from music_plan import SECTION, make_plan
from music_quality import analyze, tame_sustained_highs


EUROBEAT = ('Fantasy vocal eurobeat with jazz fusion, 172 BPM, piano runs, bright retro MIDI trumpet lead, '
            'ascending melody, four-on-the-floor drums and syncopated electric bass, rhythmic vocal hooks, '
            'spacious vocal phrasing, youthful and confident female Japanese vocals, '
            'piano and trumpet call-and-response, instrumental solo, polished modern production.')


def settings(**options):
    defaults = dict(kind='music', ai=True, music_seconds=300,
                    prompt='Japanese anime ending song, dream pop and UK garage, 132 BPM, '
                           'airy female Japanese vocals, electric piano, guitar textures, warm sub bass, '
                           'swung two-step drums, major seventh chords, clear pronunciation')
    return Spec(**(defaults | options))


def prepare(**options):
    spec = new_job(settings(**options), '.')["spec"]
    plan = make_plan(spec)
    # Even cached arrangements from earlier versions may include mixed cues.
    cues = dict.fromkeys(ROLES, '')
    cues.update(verse='Guitar answers the vocal melody', chorus='Vocals soar, bass enters',
                intro='Soft piano', build='Rising arpeggios')
    score = dict(style='Dream pop', groove='Syncopation', harmony='Major sevenths',
                 theme='Rising hook', bpm=95, key='D major', cues=cues, voice='Airy vocals')
    caption = apply_score(spec, plan, score)
    graph = ace_audio.graph_for(spec, caption, plan['render_seconds'], plan=plan)
    return plan, graph


class MusicTests(unittest.TestCase):
    def test_cached_sampler_keeps_xl_settings(self):
        spec = new_job(settings(seed=42), '.')['spec']
        plan = make_plan(spec)
        stock = ace_audio.graph_for(spec, spec['prompt'], 300, plan=plan)
        fast = ace_audio.graph_for(spec, spec['prompt'], 300, plan=dict(plan,cached_sampler=True))
        self.assertEqual(fast['5']['class_type'], 'AssetForgeAceSampler')
        self.assertEqual(stock['5']['class_type'], 'KSampler')
        fast['5']['class_type'] = 'KSampler'
        self.assertEqual(fast, stock)
        for options in [dict(music_cfg=1), dict(music_model='ace_step_15')]:
            graph = ace_audio.graph_for(dict(spec,**options), spec['prompt'], 300,
                                        plan=dict(plan,cached_sampler=True))
            self.assertEqual(graph['5']['class_type'], 'KSampler')

    def test_eurobeat_instrumental_roles(self):
        plan, graph = prepare(prompt=EUROBEAT)
        tags = graph['2']['inputs']['tags']
        cues = plan['lyrics']
        self.assertEqual(plan['lead_pair'], ['trumpet', 'piano'])
        self.assertEqual(plan['bpm'], 172)
        self.assertIn('spacious lead phrasing', tags)
        self.assertIn('bright retro MIDI trumpet lead', tags)
        self.assertNotRegex(tags, r'(?i)vocal|youthful|upper harmonics|\.\.')
        self.assertIn('kick on every beat', cues)
        self.assertIn('piano fills the rests', cues)
        self.assertIn('moving piano counterline', cues)
        self.assertNotRegex(cues, r'half-time|brief stop')
        self.assertEqual(cues.count('piano solo'), 1)
        self.assertLess(cues.index('[Solo'), cues.index('[Final Chorus'))
        self.assertEqual(melody_players('electric piano, no trumpet'), ['electric piano'])
        self.assertNotIn('lead_pair', prepare(prompt=EUROBEAT, meter='3')[0])
        self.assertIn('[Turnaround', prepare(prompt=EUROBEAT, loop_mode='on')[0]['lyrics'])

    def test_eurobeat_song_respects_the_singer_and_manual_tags(self):
        words = '[Intro]\n[Verse]\nそら\n[Chorus]\nあめ\n[Instrumental]\n[Final Chorus]\nあめ\n[Outro - soft pads]'
        plan, graph = prepare(prompt=EUROBEAT, lyrics=words)
        self.assertIn('female Japanese vocals', graph['2']['inputs']['tags'])
        self.assertIn('trumpet replies between sung lines', plan['lyrics'])
        self.assertIn('piano solo', plan['lyrics'])
        self.assertIn('[Outro - soft pads]', plan['lyrics'])
        self.assertEqual(SECTION.sub('', words), SECTION.sub('', plan['lyrics']))
        self.assertNotIn('vocal', plan['opening']['caption'].lower())
        manual, _ = prepare(prompt=EUROBEAT, structure='[Intro - drums alone]\n[Outro - solo trumpet]')
        self.assertNotIn('lead_pair', manual)
        self.assertIn('drums alone', manual['lyrics'])

    def test_treble_control_preserves_short_attacks_and_stereo_balance(self):
        rate = 48000
        t = np.arange(2*rate)/rate
        tone = np.sin(2*np.pi*4900*t).astype('float32')
        audio = np.stack([tone, tone*.5], axis=1)
        short = audio.copy()
        short[rate//10:] = 0
        original = short.copy()
        self.assertEqual(tame_sustained_highs(short, rate, control_edge=True), (0, 0))
        np.testing.assert_array_equal(short, original)
        _, cut = tame_sustained_highs(audio, rate, control_edge=True)
        self.assertTrue(0 < cut <= 2)
        self.assertLess(np.linalg.norm(audio[:,0]), np.linalg.norm(tone))
        np.testing.assert_allclose(audio[:,0], 2*audio[:,1], atol=1e-6)

    def test_instrumental_keeps_the_melody_without_vocal_instructions(self):
        plan, graph = prepare()
        encoder = graph['2']['inputs']
        self.assertEqual(plan['route'],'planned_bgm')
        self.assertEqual(graph['2']['class_type'],'AssetForgeAceContinue')
        self.assertTrue(encoder['instrumental_mix'])
        self.assertEqual(encoder['bpm'], 132)
        self.assertIn('UK garage', encoder['tags'])
        self.assertIn('electric piano carries the main melody', encoder['tags'])
        self.assertIn('Guitar answers the electric piano melody', plan['lyrics'])
        self.assertIn('two-step', plan['lyrics'])
        self.assertNotRegex(encoder['tags']+plan['lyrics'], r'(?i)vocal|pronunciation|half-time')
        self.assertIn('17', graph)
        self.assertIn('14', graph)
        self.assertFalse(prepare(music_planner=False)[0]['planner'])
        self.assertFalse(prepare(prompt='ambient drone, static texture')[0]['planner'])
        self.assertTrue(prepare(music_planner=True)[0]['planner'])

    def test_lyrics_survive_reprises_and_manual_directions(self):
        words = '[Intro]\n[Verse 1]\nあめ\n[Pre-Chorus]\nそら\n[Verse 2]\nうみ\n[Pre-Chorus]\nそら\n[Outro - solo flute]'
        plan, graph = prepare(lyrics=words)
        self.assertTrue(plan['planner'])
        self.assertIn('17', graph)
        self.assertIn('female Japanese vocals', graph['2']['inputs']['tags'])
        self.assertEqual(SECTION.sub('', plan['lyrics']), SECTION.sub('', words))
        self.assertIn('[Outro - solo flute]', plan['lyrics'])
        self.assertIn('syncopated pickup', plan['lyrics'])
        self.assertIn('sustained rise', plan['lyrics'])
        self.assertFalse(prepare(lyrics=words, music_planner=False)[0]['planner'])

    def test_bgm_seeds_and_explicit_comparisons(self):
        def seeds(**kw):
            return [j['spec']['seed'] for j in batch_jobs(settings(**kw), '.')]
        self.assertEqual(seeds(), seeds())
        self.assertNotEqual(seeds(), seeds(music_variation=2))
        self.assertEqual(seeds(seed=14), [14])
        self.assertEqual(len(set(seeds(count=3))), 3)
        pair = [j['spec'] for j in batch_jobs(settings(count=2, music_compare=True), '.')]
        self.assertEqual(pair[0]['seed'], pair[1]['seed'])
        self.assertEqual([make_plan(s)['planner'] for s in pair], [True, False])

    def test_signal_guard(self):
        rate = 48000
        # A single test frequency with opposite polarity on the right.
        tone = np.sin(2*np.pi*730*np.arange(rate)/rate).astype('float32')
        audio = np.tile(np.stack([tone, -tone], axis=1), (30, 1))
        q = analyze(audio, rate, {})
        self.assertTrue(q['stuck_tone'] and q['phase_issue'])
        self.assertEqual(q['dominant_seconds'], 30)
        self.assertFalse(analyze(audio, rate, {}, steady=True)['stuck_tone'])
        audio[:, 1] = audio[:, 0]
        self.assertFalse(analyze(audio, rate, {})['phase_issue'])

    def test_retry_is_bounded_and_skips_manual_runs(self):
        dummy = np.ones((5, 2), dtype='float32')
        def render(graph, **kw):
            return dummy.copy(), 48000
        with (patch('ace_audio.neural_audio.wait_for_engine'),
              patch('ace_audio.engine.call', return_value={
                  'AssetForgeAceContinue':{'input':{'optional':{'instrumental_mix':{}}}},
                  'AssetForgeAcePlan':{'input':{'optional':{'check_phrases':{}}}}}),
              patch('ace_audio.neural_audio.render', side_effect=render) as mocked,
              patch('ace_audio.neural_audio.prepare_audio', return_value=dummy),
              patch('ace_audio.neural_audio.write_audio'),
              patch('ace_audio.pulse_candidates', return_value=[]),
              patch('ace_audio.analyze', return_value=dict(stuck_tone=True, phase_issue=True,
                                                           dominant_hz=730, stereo_correlation=-1, warnings=[]))):
            spec = new_job(settings(ai=False, seed=41), '.')["spec"]
            result = ace_audio.sound(spec, None, lambda message: None)
            self.assertEqual(mocked.call_count, 2)
            for call in mocked.call_args_list:
                self.assertTrue(call.args[0]['14']['inputs']['check_phrases'])
            self.assertEqual(result['render_seed'], 41)
            self.assertFalse(result['music_plan']['signal_retry']['used_alternative'])
            self.assertNotEqual(*(call.args[0]['2']['inputs']['seed'] for call in mocked.call_args_list))
            mocked.reset_mock()
            ace_audio.sound(dict(spec, music_planner=False), None, lambda message: None)
            self.assertEqual(mocked.call_count, 1)

    def test_tone_lock_outweighs_perfect_pulse_and_redraws_music_codes(self):
        frozen = dict(stuck_tone=True, phase_issue=False, concentrated_pitches=True,
                      static_tone=False, tone_lock=True, pulse_support_pct=100)
        loose = dict(weak_pulse=True, pulse_support_pct=50)
        self.assertTrue(ace_audio.performance_risk(dict(stuck_tone=True)))
        self.assertTrue(ace_audio.performance_risk(dict(phrase_repeat_pct=86)))
        self.assertGreater(ace_audio.take_risk(frozen),ace_audio.take_risk(loose))
        severe = dict(frozen,persistent_bands=[dict(share=29)])
        mild = dict(frozen,persistent_bands=[dict(share=14)],pulse_support_pct=90)
        self.assertGreater(ace_audio.take_risk(severe),ace_audio.take_risk(mild))
        spec = new_job(settings(seed=41),'.')['spec']
        plan,_ = prepare()
        retry = ace_audio.alternate_plan(plan,frozen)
        self.assertIn('opening',plan)
        self.assertNotIn('opening',retry)
        graph = ace_audio.graph_for(spec,'instrumental',300,1,plan=retry)
        self.assertTrue(retry['planner'])
        self.assertEqual(graph['2']['class_type'],'AssetForgeAceContinue')
        self.assertTrue(graph['2']['inputs']['instrumental_mix'])
        self.assertNotEqual(graph['2']['inputs']['seed'],plan['planner_seed'])
        self.assertLess(graph['2']['inputs']['cfg_scale'],2.)
        self.assertEqual(graph['5']['inputs']['steps'],50)
        self.assertEqual(graph['2']['inputs']['lyrics'],plan['lyrics'])
        self.assertNotIn('17',graph)

    def test_instrumental_reprise_and_groove(self):
        plan,graph = prepare(prompt='Japanese vocal jazz rock, electro swing, piano lead, shamisen, '
                            'rhythmic syllabic verses, 162 BPM, walking bass, guitar solo')
        self.assertIn('Swung eighths',graph['2']['inputs']['tags'])
        self.assertNotIn('syllabic',graph['2']['inputs']['tags'])
        self.assertIn('varied shamisen theme',plan['lyrics'])
        self.assertIn('staggered entries',plan['lyrics'])
        self.assertEqual(melody_players('synth motif, piano counter-melody, guitar solo',
                                        instrumental=True)[0],'synth lead')
        manual,graph = prepare(prompt='J-rock, 160 BPM',structure='[Intro - piano]\n[Outro]')
        self.assertNotIn('Snare backbeat',graph['2']['inputs']['tags'])
        self.assertIn('[Intro - piano]',manual['lyrics'])

    def test_staged_bgm_preserves_shared_opening_and_global_mix(self):
        import json
        from assetforge_ace import plan_movements
        plan,graph = prepare()
        settings = graph['2']['inputs']
        arc = json.loads(settings['movements'])
        self.assertLess(json.loads(graph['13']['inputs']['movements'])['context'],arc['context'])
        calls = []
        class Clip:
            def tokenize(self,text,**options):
                return dict(lm_metadata={},lm_prompt=[[text]],lm_prompt_negative=[['negative']],
                            qwen3_06b=text,lyrics=options['lyrics'])
            def encode_from_tokens_scheduled(self,tokens):
                calls.append(tokens)
                n = tokens['lm_metadata']['min_tokens']
                return [[tokens['qwen3_06b'],dict(audio_codes=[[len(calls)]*n],lyrics=tokens['lyrics'])]]
        tokens = dict(qwen3_06b='full mix',lyrics=plan['lyrics'],lm_metadata=dict(min_tokens=1500))
        result = plan_movements(Clip(),tokens,dict(seed=4),arc,[7]*25,100,200)
        self.assertEqual(len(calls),6)
        self.assertEqual([s['label'] for s in arc['stages']][2:5],['전환','고조','절정'])
        self.assertEqual(calls[0]['lm_prompt'][0][1:],[(107,1.)]*25)
        for i in range(1,6):
            self.assertEqual(calls[i]['lm_prompt_negative'][0][-1],(100+i,1.))
        self.assertEqual(result[0][0],'full mix')
        self.assertEqual(result[0][1]['lyrics'],plan['lyrics'])
        codes = result[0][1]['audio_codes'][0]
        self.assertEqual(codes[:25],[7]*25)
        self.assertEqual(len(codes),1500)
        for i,part in enumerate(arc['stages']):
            self.assertEqual(codes[part['end']-1],i+1)

    def test_staged_bgm_boundaries_and_exclusions(self):
        for kw in [dict(lyrics='[Verse]\nhello'),dict(music_seconds=30),dict(music_planner=False),
                   dict(structure='[Intro]\n[Outro]'),dict(prompt='ambient drone'),
                   dict(prompt='quiet piano, constant dynamics')]:
            self.assertNotIn('movements',prepare(**kw)[0])
        for seconds in (60,90,300,1000):
            plan,_ = prepare(music_seconds=seconds,loop_mode='on')
            stages = plan['movements']['stages']
            self.assertEqual(stages[-1]['end'],5*plan['render_seconds'])
            self.assertEqual(stages[-1]['label'],'연결')
            self.assertGreaterEqual(min(np.diff([0]+[s['end'] for s in stages])),25)

    def test_midrange_cut_preserves_transients_and_clean_notes(self):
        from scipy.signal import butter, sosfilt
        rate = 48000
        rng = np.random.default_rng(42)
        noise = sosfilt(butter(4,[2450,4500],fs=rate,btype='bandpass',output='sos'),
                        rng.normal(0,.25,2*rate)).astype('float32')
        for source in [noise,np.sin(2*np.pi*3000*np.arange(2*rate)/rate).astype('float32'),
                       np.pad(noise[:rate//10],(0,2*rate-rate//10))]:
            audio = np.stack([source,source*.5],axis=1)
            report = {}
            tame_sustained_highs(audio,rate,instrumental=report)
            if source is noise:
                self.assertTrue(0<report['harsh_cut_db']<=2.5)
                self.assertLess(np.linalg.norm(audio[:,0]),np.linalg.norm(source))
                np.testing.assert_allclose(audio[:,0],2*audio[:,1],atol=1e-6)
            else:
                self.assertEqual(report['harsh_cut_db'],0)
                np.testing.assert_array_equal(audio[:,0],source)

    def test_climax_contrast_ignores_quiet_intro_and_outro(self):
        from music_quality import movement_contrast
        bands = np.ones((120,9))
        bands[:20] *= .1
        bands[100:] *= .2
        ends = [10,20,30,40,50,60]
        plateau = movement_contrast(bands,ends)
        self.assertFalse(plateau['flat_arrangement'])
        self.assertTrue(plateau['weak_climax'])
        bands[60:80] *= 1.45
        bands[80:100] *= 2
        rising = movement_contrast(bands,ends)
        self.assertFalse(rising['weak_climax'])
        self.assertEqual(rising['climax_rise_db'],3.0)
        self.assertLess(ace_audio.take_risk(rising),ace_audio.take_risk(plateau))
        plan,_ = prepare()
        retry = ace_audio.alternate_plan(plan,plateau)
        self.assertNotEqual(plan['movements']['stages'][3]['direction'],retry['movements']['stages'][3]['direction'])

    def test_flat_arrangement_needs_both_level_and_colour_evidence(self):
        from music_quality import movement_contrast
        ends = [12,24,36,48,60]
        bands = np.ones((120,9))
        bands[96:] = .001
        flat = movement_contrast(bands,ends)
        self.assertTrue(flat['flat_arrangement'])
        bands[72:96]*=3
        varied = movement_contrast(bands,ends)
        self.assertFalse(varied['flat_arrangement'])
        self.assertLess(ace_audio.take_risk(varied),ace_audio.take_risk(flat))
        bands[72:96] = [9,0,0,0,0,0,0,0,0]
        self.assertFalse(movement_contrast(bands,ends)['flat_arrangement'])

    def test_bgm_mix_keeps_all_section_directions(self):
        from assetforge_ace import AceContinue
        class Clip:
            def tokenize(self,text,**options):
                return dict(qwen3_06b=text,lyrics=options['lyrics'],lm_prompt=text)
            def encode_from_tokens_scheduled(self,tokens):
                return tokens
        lyrics = '[Instrumental]\n[Chorus - piano]\n[Chorus - guitar variation]'
        tokens, = AceContinue().encode(Clip(),'plan','4',lyrics=lyrics,mix_tags='mix',instrumental_mix=True)
        self.assertEqual(tokens,dict(qwen3_06b='mix',lyrics=lyrics,lm_prompt='plan'))

    def test_repeating_eight_second_code_phrases_and_spaced_reprises(self):
        from assetforge_ace import AcePlanChoice
        rng = np.random.default_rng(31)
        codes = rng.integers(0,64000,600)
        # Change one FSQ coordinate on each repeat, so no exact copies are necessary.
        for i in (1,2):
            codes[i*40:(i+1)*40] = codes[:40] ^ i
        def cond(x):
            return [[None,{'audio_codes':[x]}]]
        choice = AcePlanChoice()
        longer = rng.integers(0,64000,600)
        for i in (1,2):
            longer[i*120:(i+1)*120] = longer[:120] ^ i
        self.assertEqual(choice.check_lazy_status(cond(longer)),[])
        self.assertEqual(choice.check_lazy_status(cond(longer),check_phrases=True),['alternative'])
        self.assertEqual(choice.check_lazy_status(cond(codes)),[])
        self.assertEqual(choice.check_lazy_status(cond(codes),check_phrases=True),['alternative'])
        spaced = rng.integers(0,64000,600)
        spaced[400:440] = spaced[:40]
        self.assertEqual(choice.check_lazy_status(cond(spaced),check_phrases=True),[])
        result = choice.choose(cond(codes),cond(spaced),check_phrases=True)
        self.assertTrue(result['ui']['plan_check'][0]['used_alternative'])


if __name__ == '__main__':
    unittest.main()
