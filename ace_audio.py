"""Prompt-first music generation with the local ACE-Step 1.5 models."""
import math
import re
import numpy as np
import engine
import music_reference
import neural_audio
from music_arrangement import arrange
from music_plan import FILTERED, expects_bright_attacks, expects_melodic_changes, make_plan, steady_texture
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
        graph['12'] = node('AssetForgeAceAPG', model=['9', 0])
        graph['5']['inputs']['model'] = ['12', 0]
    vocal_mix = bring_vocal_forward(spec) and not plan.get('mix_unavailable')
    if local_nodes and plan['planner'] and (plan.get('opening') or vocal_mix):
        graph['2']['class_type'] = 'AssetForgeAceContinue'
        graph['2']['inputs'].pop('generate_audio_codes')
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
        # Give the second plan an independent draw while preserving the audio seed.
        alternative = dict(primary['inputs'], seed=(planner_seed+1) % 2147483648, cfg_scale=1.6, top_p=.95,
                           temperature=min(1.5, primary['inputs']['temperature']+.1))
        graph['13'] = node(primary['class_type'], **alternative)
        graph['14'] = node('AssetForgeAcePlan', primary=['2', 0], alternative=['13', 0])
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


def sound(spec, path, update):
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
    if spec.get('music_model') == 'ace_step_15_xl_sft':
        # Studio can also attach to a separately started ComfyUI instance.
        neural_audio.wait_for_engine()
        local_nodes = bool(engine.call(engine.COMFY+'/object_info/AssetForgeAcePlan', timeout=30))
        if not local_nodes:
            plan['legacy_engine'] = True
            spec = dict(spec, music_cfg=min(spec.get('music_cfg',3.5),3.5))
    if plan.get('opening') or (plan['planner'] and bring_vocal_forward(spec)):
        neural_audio.wait_for_engine()
        info = engine.call(engine.COMFY+'/object_info/AssetForgeAceContinue', timeout=30) if local_nodes else {}
        fields = info.get('AssetForgeAceContinue', {}).get('input', {})
        if bring_vocal_forward(spec) and 'mix_tags' not in fields.get('optional', {}):
            plan['mix_unavailable'] = True
        if plan.get('opening') and (not fields or not engine.call(
                engine.COMFY+'/object_info/AssetForgeAceOpening', timeout=30)):
            plan.pop('opening')
            plan['opening_unavailable'] = True
    for attempt in range(3):
        graph = graph_for(spec, prompt, plan['render_seconds'], attempt, plan=plan, local_nodes=local_nodes)
        update('노래 생성 중' if spec.get('lyrics') else '배경음악 생성 중')
        diagnostics = {}
        decoded, rate = neural_audio.render(graph, diagnostics=diagnostics,
                                            timeout=max(1800, 4*plan['render_seconds']))
        try:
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
            quality = analyze(data, rate, transition, **checks)
            # A repeated note by itself can be intentional. Retry only when it
            # coincides with broad stereo cancellation on an automatic XL BGM.
            if (attempt == 0 and plan['route']=='direct_bgm' and not spec.get('reference_id')
                    and quality['stuck_tone'] and quality['phase_issue']):
                plan['signal_retry'] = dict(seed=graph['5']['inputs']['seed'],
                                            dominant_hz=quality['dominant_hz'],
                                            stereo_correlation=quality['stereo_correlation'])
                update('지속음과 좌우 상쇄 동시 감지 · 다른 시드로 한 번 더 생성')
                del data
                continue
            if spec.get('music_master'):
                update('음색과 음량 조정 중')
                raw = quality
                data, eq = master(data, rate, raw, tame_highs=not FILTERED.search(spec['prompt']),
                                  vocals=bring_vocal_forward(spec))
                data *= .89 / np.max(np.abs(data))
                quality = analyze(data, rate, transition, **checks)
                quality.update(before=raw,eq=eq)
            break
        except ValueError as exc:
            if attempt == 2 or plan.get('signal_retry'):
                raise RuntimeError(f'정상적인 음악 생성에 실패했습니다: {exc}') from exc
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
    if plan.get('concept_unsaved'):
        quality['warnings'].append('공통 편곡을 저장하지 못했습니다. 저장 공간을 확인하세요.')
    if plan.get('arrangement')=='fallback':
        quality['warnings'].append('Gemma 편곡을 사용할 수 없어 기본 구성으로 생성했습니다.')
    neural_audio.write_audio(path, data, rate, spec['sound'])
    return dict(seconds=round(len(data)/rate, 3), sample_rate=rate, prompt=prompt,
                model=graph['1']['inputs']['unet_name'], audio_workflow=graph, render_seed=graph['5']['inputs']['seed'],
                attempts=attempt+1, music_plan=plan, quality=quality, translated=translated)
