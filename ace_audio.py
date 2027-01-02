"""Prompt-first music generation with the local ACE-Step 1.5 models."""
import json
import math
import re
import time
import numpy as np
import engine
import music_reference
import neural_audio
from music_arrangement import arrange
from music_plan import (FILTERED, SECTION, expects_bright_attacks, expects_melodic_changes,
                        flexible_pulse, make_plan, rhythmic_track, steady_texture)
from music_quality import analyze, export_section, master, pulse_candidates

MODEL = 'acestep_v1.5_turbo.safetensors'
XL_SFT_MODEL = 'acestep_v1.5_xl_sft_bf16.safetensors'
ENCODER = 'qwen_0.6b_ace15.safetensors'
PLANNER = 'qwen_1.7b_ace15.safetensors'
VAE = 'ace_1.5_vae.safetensors'
VOCAL_MIX = 'Clear centered lead vocal slightly above the backing instruments, with space around the voice.'


def bring_vocal_forward(spec):
    return bool(spec.get('lyrics') and not re.search(
        r'\b(?:distant|recessed|buried|low in the mix)\s+(?:lead )?vocals?\b|'
        r'\blead vocals?\s+(?:low in the mix|in the background)\b|'
        r'(?:보컬|목소리)(?:은|을|이|는)?\s*(?:작게|멀리|뒤로|배경에)', spec['prompt'], re.I))


def graph_for(spec, prompt, seconds, attempt=0, *, plan=None, local_nodes=True):
    def node(name, **inputs):
        return {'class_type': name, 'inputs': inputs}

    seed = (spec['seed'] + attempt) % 2147483648
    xl = spec.get('music_model') == 'ace_step_15_xl_sft'
    model = XL_SFT_MODEL if xl else MODEL
    plan = plan or make_plan(spec)
    # The music planner owns the composition. A new audio seed changes the performance.
    planner_seed = plan.get('planner_seed', seed) if plan['planner'] else seed
    # Align the 25 Hz latent length with the 5 Hz planner's token count.
    latent_seconds = math.ceil(seconds * 25) / 25
    graph = {
        '1': node('UNETLoader', unet_name=model, weight_dtype='default'),
        '8': node('DualCLIPLoader', clip_name1=ENCODER, clip_name2=PLANNER,
                  type='ace', device='default'),
        '10': node('VAELoader', vae_name=VAE),
        '2': node('TextEncodeAceStepAudio1.5', clip=['8', 0], tags=prompt,
                  lyrics=plan['lyrics'], seed=planner_seed, bpm=plan['bpm'],
                  duration=seconds, timesignature=plan['timesignature'], language=plan['language'],
                  keyscale=plan['keyscale'], generate_audio_codes=plan['planner'], cfg_scale=2.0,
                  temperature=spec.get('music_temperature',.85), top_p=.9, top_k=0, min_p=0.0),
        '3': node('ConditioningZeroOut', conditioning=['2', 0]),
        '4': node('EmptyAceStep1.5LatentAudio', seconds=latent_seconds, batch_size=1),
        '9': node('ModelSamplingAuraFlow', model=['1', 0], shift=3.0),
        '5': node('KSampler', model=['9', 0], positive=['2', 0], negative=['3', 0],
                  latent_image=['4', 0], seed=seed, steps=spec.get('music_steps',50) if xl else 8,
                  cfg=spec.get('music_cfg',7.0) if xl else 1.0,
                  sampler_name='euler', scheduler='simple', denoise=1.0),
        # Bound the decoding working set for long tracks on 8 GB GPUs.
        '6': (node('VAEDecodeAudioTiled', samples=['5', 0], vae=['10', 0],
                   tile_size=512, overlap=32) if seconds > 180 else
              node('VAEDecodeAudio', samples=['5', 0], vae=['10', 0])),
        # Reserve headroom before ComfyUI converts float samples to PCM16 FLAC.
        '11': node('AudioAdjustVolume', audio=['6', 0], volume=-6),
        '7': node('PreviewAudio', audio=['11', 0]),
    }
    if xl and local_nodes and graph['5']['inputs']['cfg'] > 1:
        if plan.get('cached_sampler'):
            graph['5']['class_type'] = 'AssetForgeAceSampler'
        graph['12'] = node('AssetForgeAceAPG', model=['9', 0])
        graph['5']['inputs']['model'] = ['12', 0]
    vocal_mix = bring_vocal_forward(spec) and not plan.get('mix_unavailable')
    instrumental_mix = (local_nodes and plan.get('instrumental_mix') and plan['planner']
                        and not spec.get('lyrics') and not plan.get('instrumental_mix_unavailable'))
    if local_nodes and plan['planner'] and (plan.get('opening') or vocal_mix or instrumental_mix):
        graph['2']['class_type'] = 'AssetForgeAceContinue'
        graph['2']['inputs'].pop('generate_audio_codes')
    if instrumental_mix:
        graph['2']['inputs'].update(mix_tags=plan['instrumental_mix'],instrumental_mix=True)
        if plan.get('movements'):
            graph['2']['inputs']['movements'] = json.dumps(plan['movements'],ensure_ascii=False)
    if vocal_mix:
        mix = prompt.rstrip(' .')+'. '+VOCAL_MIX
        if not plan['planner']:
            graph['2']['inputs']['tags'] = mix
        elif local_nodes:
            graph['2']['inputs']['mix_tags'] = mix
    if local_nodes and plan.get('opening') and plan['planner']:
        opening = plan['opening']
        graph['17'] = node('AssetForgeAceOpening', clip=['8', 0], tags=opening['caption'],
                           lyrics=opening['lyrics'], seed=plan['concept_seed'], bpm=plan['bpm'],
                           timesignature=plan['timesignature'], keyscale=plan['keyscale'],
                           length=opening['codes'])
        graph['2']['inputs']['opening'] = ['17', 0]
    if xl and local_nodes and plan['planner'] and seconds >= 60 and not steady_texture(spec['prompt']):
        primary = graph['2']
        if plan.get('redraw_phrases'):
            primary['inputs'].update(cfg_scale=1.65,top_p=.95)
        # Give the second plan an independent draw while preserving the audio seed.
        alternative = dict(primary['inputs'], seed=(planner_seed+1) % 2147483648, cfg_scale=1.6, top_p=.95,
                           temperature=min(1.5, primary['inputs']['temperature']+.1))
        if 'movements' in alternative:
            shorter = dict(plan['movements'],context=max(10,plan['movements']['context']//2))
            alternative['movements'] = json.dumps(shorter,ensure_ascii=False)
        graph['13'] = node(primary['class_type'], **alternative)
        graph['14'] = node('AssetForgeAcePlan', primary=['2', 0], alternative=['13', 0])
        if plan.get('check_phrases'):
            graph['14']['inputs']['check_phrases'] = True
        graph['5']['inputs']['positive'] = ['14', 0]
        graph['3']['inputs']['conditioning'] = ['14', 0]
    if spec.get('reference_id'):
        mode = spec.get('reference_mode', 'timbre')
        graph['15'] = node('AssetForgeAceReference', vae=['10', 0], reference_id=spec['reference_id'],
                           mode=mode, start=spec.get('reference_start', 0) if mode=='timbre' else 0,
                           seconds=30 if mode=='timbre' else seconds)
        sampler = graph['5']['inputs']
        if mode=='cover':
            # Comfy's native reference route replaces LM codes with source audio codes.
            graph['16'] = node('ReferenceTimbreAudio', conditioning=['2', 0], latent=['15', 0])
            sampler['positive'] = graph['3']['inputs']['conditioning'] = ['16', 0]
        else:
            graph['16'] = node('AssetForgeAceTimbre', model=sampler['model'], latent=['15', 0],
                               strength=spec.get('reference_strength', .8))
            sampler['model'] = ['16', 0]
    return graph


def performance_risk(quality):
    issues = []
    if quality.get('tone_lock'):
        issues.append('고정된 주파수 대역이 곡 전반을 지배함')
    elif quality.get('stuck_tone'):
        issues.append('장시간 지속음')
    if quality.get('phase_issue'):
        issues.append('좌우 상쇄')
    if quality.get('phrase_repeat_pct',0)>=76:
        issues.append('짧은 악구가 연속 반복됨')
    if quality.get('flat_arrangement'):
        issues.append('전개와 절정의 음량·음색 대비 부족')
    elif quality.get('weak_climax'):
        issues.append('전환부터 절정까지 강약과 음색 변화 부족')
    if quality.get('pulse_drift'):
        issues.append('박동 변화')
    if quality.get('weak_pulse'):
        issues.append('요청한 박동이 약한 구간')
    if quality.get('tuning_drift'):
        issues.append('조율 변화')
    if quality.get('concentrated_pitches'):
        issues.append('특정 음높이에 과도하게 집중됨')
    return issues


def take_risk(quality):
    """Compare failure types first. Break ties on severity before tempo alone."""
    locked = sum(p['share'] for p in quality.get('persistent_bands',[])) if quality.get('tone_lock') else 0
    repeated = quality.get('phrase_repeat_pct',0)
    return (bool(quality.get('tone_lock')),
            bool(quality.get('stuck_tone') or quality.get('phase_issue')),
            bool(quality.get('concentrated_pitches') or repeated>=76),
            len(performance_risk(quality)), locked, repeated if repeated>=76 else 0,
            -quality.get('pulse_support_pct',0),
            -quality.get('movement_range_db',0) if quality.get('flat_arrangement') else 0,
            quality.get('phrase_repeat_pct',0),-min(3,quality.get('climax_rise_db',0)))


def alternate_plan(plan,quality):
    """Keep the requested song parameters, but do not reuse a collapsed LM prefix."""
    alternate = dict(plan,planner_seed=(plan['planner_seed']+104729)%2147483648)
    alternate.pop('opening',None)
    collapsed = any(take_risk(quality)[:3])
    if plan.get('movements') and (quality.get('flat_arrangement') or quality.get('weak_climax') or collapsed):
        alternate['movements'] = dict(plan['movements'],context=max(10,plan['movements']['context']//2))
        if quality.get('flat_arrangement') or quality.get('weak_climax'):
            stages = [dict(s) for s in plan['movements']['stages']]
            if len(stages)==6:
                stages[2]['direction'] = 'Quiet exposed variation, sparse low notes separated by silence. Hold back the main theme.'
                stages[3]['direction'] = 'Rebuild in layers, one register at a time. Rising sequence over suspended harmony, then a breath.'
                stages[4]['direction'] = 'Strong downbeat resolves the suspension. '+stages[4]['direction']
                alternate['movements']['stages'] = stages
    if collapsed:
        # Keep temporal guidance even after a collapsed take. Redraw the
        # entire performance with a less constrained music planner.
        alternate['redraw_phrases'] = True
    return alternate


def sound(spec, path, update):
    started = time.perf_counter()
    seconds = neural_audio.duration(spec)
    plan = make_plan(spec)
    if spec.get('reference_id'):
        update('참고 음원 확인 중')
        ref = music_reference.info(spec['reference_id'])
        mode = spec.get('reference_mode', 'timbre')
        plan['reference'] = dict(ref, mode=mode, start=spec.get('reference_start', 0),
                                 strength=spec.get('reference_strength', .8) if mode=='timbre' else None)
        neural_audio.wait_for_engine()
        for name in ('AssetForgeAceReference', 'AssetForgeAceTimbre' if mode=='timbre' else 'ReferenceTimbreAudio'):
            if not engine.call(engine.COMFY+'/object_info/'+name, timeout=30):
                raise RuntimeError('참고 음원 기능을 불러오지 못했습니다. 스튜디오와 ComfyUI를 재시작해 주세요.')
    prompt = arrange(spec, plan, update)
    translated = plan.get('arrangement')=='gemma' and bool(re.search(r'[가-힣ぁ-ヿ一-鿿]',spec['prompt']))
    intent = spec['prompt']+' '+prompt
    checks = dict(bright_attacks=expects_bright_attacks(intent), melodic_changes=expects_melodic_changes(intent),
                  steady=steady_texture(spec['prompt']))
    local_nodes = True
    plan_node = {}
    if spec.get('music_model') == 'ace_step_15_xl_sft':
        # Studio can also attach to a separately started ComfyUI instance.
        neural_audio.wait_for_engine()
        plan_node = engine.call(engine.COMFY+'/object_info/AssetForgeAcePlan', timeout=30)
        local_nodes = bool(plan_node)
        if local_nodes:
            node = engine.call(engine.COMFY+'/object_info/AssetForgeAceSampler', timeout=30)
            plan['cached_sampler'] = 'AssetForgeAceSampler' in node
        if not local_nodes:
            plan['legacy_engine'] = True
            spec = dict(spec, music_cfg=min(spec.get('music_cfg',3.5),3.5))
    if plan.get('opening') or plan.get('instrumental_mix') or (plan['planner'] and bring_vocal_forward(spec)):
        neural_audio.wait_for_engine()
        info = engine.call(engine.COMFY+'/object_info/AssetForgeAceContinue', timeout=30) if local_nodes else {}
        fields = info.get('AssetForgeAceContinue', {}).get('input', {})
        if plan.get('instrumental_mix') and 'instrumental_mix' not in fields.get('optional', {}):
            plan['instrumental_mix_unavailable'] = True
        if plan.get('movements') and ('movements' not in fields.get('optional',{})
                                      or plan.get('instrumental_mix_unavailable')):
            plan.pop('movements')
            plan['movements_unavailable'] = True
        if bring_vocal_forward(spec) and 'mix_tags' not in fields.get('optional', {}):
            plan['mix_unavailable'] = True
        if plan.get('opening') and (not fields or not engine.call(
                engine.COMFY+'/object_info/AssetForgeAceOpening', timeout=30)):
            plan.pop('opening')
            plan['opening_unavailable'] = True
    automatic = (plan['route']=='planned_bgm' and not spec.get('reference_id')
                 and not spec.get('structure') and not any(t.strip().casefold()!='instrumental' for t in SECTION.findall(spec['prompt']))
                 and not flexible_pulse(spec['prompt']) and not re.search(
                     r'microtonal|detuned|pitch bend|tape wobble|미분음|디튠|피치 벤드',spec['prompt'],re.I))
    if automatic and local_nodes and plan['render_seconds']>=60:
        fields = plan_node.get('AssetForgeAcePlan',{}).get('input',{})
        plan['check_phrases'] = 'check_phrases' in fields.get('optional',{})
    if automatic and plan.get('movements'):
        checks['movement_ends'] = [stage['end']/5 for stage in plan['movements']['stages']]
    pulse_target = (plan['bpm'] if automatic and rhythmic_track(spec['prompt'])
                    and plan['bpm_source'] in ('manual','prompt') else None)
    candidate = None
    timings = []
    for attempt in range(3):
        graph = graph_for(spec, prompt, plan['render_seconds'], attempt, plan=plan, local_nodes=local_nodes)
        update(('노래 생성 중' if spec.get('lyrics') else '배경음악 생성 중')+
               (' · 두 번째 연주 비교' if candidate else ''))
        diagnostics = {}
        try:
            render_start = time.perf_counter()
            decoded, rate = neural_audio.render(graph, diagnostics=diagnostics,
                                                timeout=max(1800, 4*plan['render_seconds']))
            timings.append(dict(render_seconds=round(time.perf_counter()-render_start,2),
                                sampling=diagnostics.get('ace_sampling',[{}])[0]))
            update('음악 구간 정리 및 신호 검사')
            rendered = neural_audio.prepare_audio(decoded, rate, plan['render_seconds'], spec['kind'],
                                                   fade=not plan['loop'])
            del decoded
            data, transition = export_section(rendered, rate, seconds, plan)
            del rendered
            peak = np.max(np.abs(data))
            if peak < 1e-4:
                raise ValueError('내보낼 구간이 무음입니다.')
            data *= .89 / peak
            quality = analyze(data, rate, transition, check_continuity=automatic,pulse_target=pulse_target,**checks)
            issues = performance_risk(quality)
            if attempt==0 and automatic and issues:
                # A new noise seed alone leaves the same semantic performance in place.
                # Keep the first take until a usable, lower-risk replacement exists.
                candidate = (data,rate,quality,transition,graph,diagnostics,plan)
                plan = alternate_plan(plan,quality)
                plan['signal_retry'] = dict(seed=graph['5']['inputs']['seed'],issues=issues,
                                            planner_seed=candidate[-1]['planner_seed'],used_alternative=False,
                                            alternative_route=plan['route'])
                update(' · '.join(issues)+' 감지 · 다른 기획으로 비교 중')
                continue
            if candidate:
                retry = plan['signal_retry']
                retry.update(alternative_issues=issues,alternative_seed=graph['5']['inputs']['seed'])
                retry['used_alternative'] = take_risk(quality)<take_risk(candidate[2])
                retry.update(primary_support=candidate[2].get('pulse_support_pct'),
                             alternative_support=quality.get('pulse_support_pct'))
            break
        except (ValueError,RuntimeError,OSError) as exc:
            if candidate:
                plan['signal_retry']['alternative_failed'] = True
                break
            if not isinstance(exc,ValueError):
                raise
            if attempt == 2:
                raise RuntimeError(f'정상적인 음악 생성에 실패했습니다: {exc}') from exc
    if candidate and not plan['signal_retry']['used_alternative']:
        retry = plan['signal_retry']
        data,rate,quality,transition,graph,diagnostics,plan = candidate
        plan['signal_retry'] = retry
    candidate = None
    if spec.get('music_master'):
        update('음색과 음량 조정 중')
        raw = quality
        data, eq = master(data, rate, raw, tame_highs=not FILTERED.search(spec['prompt']),
                          vocals=bring_vocal_forward(spec),instrumental=not spec.get('lyrics'))
        data *= .89 / np.max(np.abs(data))
        recheck = bool(eq.get('band_cuts'))
        quality = analyze(data, rate, transition,check_continuity=recheck,pulse_target=pulse_target,**checks)
        quality.update(before=raw,eq=eq)
        for key in ('tuning_drift','pulse_drift','weak_pulse','pulse_support_pct',
                    'tone_lock','persistent_bands','phrase_repeat_pct'):
            if key in raw and not recheck:
                quality[key] = raw[key]
    for key,label in [('pulse_drift','박동'),('tuning_drift','조율')]:
        if quality.get(key):
            at = quality[key][0]
            quality['warnings'].append(f'{at//60}:{at%60:02d} 부근에서 {label} 변화가 감지됐습니다. 의도된 변화일 수 있습니다.')
    if quality.get('weak_pulse'):
        quality['warnings'].append('요청한 BPM 부근의 박동이 약한 구간이 이어집니다.')
    if quality.get('tone_lock'):
        quality['warnings'].append('비교 후에도 특정 주파수에 소리가 집중돼 있습니다. 다음 변주를 권장합니다.')
    if quality.get('phrase_repeat_pct',0)>=76:
        quality['warnings'].append('여러 마디의 비슷한 소리가 연달아 반복되는 구간이 있습니다.')
    if quality.get('flat_arrangement'):
        quality['warnings'].append('구간별 평균 신호 레벨과 주파수 분포의 차이가 작습니다.')
    elif quality.get('weak_climax'):
        quality['warnings'].append('중반 전환과 후반 절정의 음량·음색 차이가 작습니다.')
    update('오디오 저장')
    if plan['bpm_source'] in ('manual', 'prompt'):
        quality['pulse_bpms'] = pulse_candidates(data, rate)
    if diagnostics.get('plan_check'):
        plan['code_check'] = diagnostics['plan_check'][0]
    if plan.get('legacy_engine'):
        quality['warnings'].append('XL 전용 노드를 찾지 못해 기본 CFG로 생성했습니다. 전용 엔진으로 재시작하세요.')
    if plan.get('opening_unavailable'):
        quality['warnings'].append('공통 전주 기능이 로드되지 않아 편곡 지시만 공유했습니다. 스튜디오를 재시작해 주세요.')
    if plan.get('mix_unavailable'):
        quality['warnings'].append('보컬 합성 설정을 적용하려면 스튜디오와 ComfyUI를 재시작해 주세요.')
    if plan.get('instrumental_mix_unavailable'):
        quality['warnings'].append('배경음 전용 합성 설정을 쓰려면 스튜디오와 ComfyUI를 재시작해 주세요.')
    elif plan.get('movements_unavailable'):
        quality['warnings'].append('구간별 기획 노드를 불러오지 못해 한 번에 기획했습니다. 스튜디오와 ComfyUI를 재시작해 주세요.')
    if plan.get('concept_unsaved'):
        quality['warnings'].append('공통 편곡을 저장하지 못했습니다. 저장 공간을 확인하세요.')
    if plan.get('arrangement')=='fallback':
        quality['warnings'].append('Gemma 편곡을 사용할 수 없어 기본 구성으로 생성했습니다.')
    neural_audio.write_audio(path, data, rate, spec['sound'])
    plan['timings'] = timings
    return dict(seconds=round(len(data)/rate, 3), sample_rate=rate, prompt=prompt,
                generation_seconds=round(time.perf_counter()-started,2),
                model=graph['1']['inputs']['unet_name'], audio_workflow=graph, render_seed=graph['5']['inputs']['seed'],
                attempts=attempt+1, music_plan=plan, quality=quality, translated=translated)
