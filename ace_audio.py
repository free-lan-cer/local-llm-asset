"""Prompt-first music generation with the local ACE-Step 1.5 models."""
import math
import re
import numpy as np
import engine
import neural_audio
from music_arrangement import arrange
from music_plan import expects_bright_attacks, expects_melodic_changes, make_plan
from music_quality import analyze, export_section, master, pulse_candidates

MODEL = 'acestep_v1.5_turbo.safetensors'
XL_SFT_MODEL = 'acestep_v1.5_xl_sft_bf16.safetensors'
ENCODER = 'qwen_0.6b_ace15.safetensors'
PLANNER = 'qwen_1.7b_ace15.safetensors'
VAE = 'ace_1.5_vae.safetensors'


def graph_for(spec, prompt, seconds, attempt=0, *, plan=None, local_nodes=True):
    def node(name, **inputs):
        return {'class_type': name, 'inputs': inputs}

    seed = (spec['seed'] + attempt) % 2147483648
    xl = spec.get('music_model') == 'ace_step_15_xl_sft'
    model = XL_SFT_MODEL if xl else MODEL
    plan = plan or make_plan(spec)
    # Align the 25 Hz latent length with the 5 Hz planner's token count.
    latent_seconds = math.ceil(seconds * 25) / 25
    graph = {
        '1': node('UNETLoader', unet_name=model, weight_dtype='default'),
        '8': node('DualCLIPLoader', clip_name1=ENCODER, clip_name2=PLANNER,
                  type='ace', device='default'),
        '10': node('VAELoader', vae_name=VAE),
        '2': node('TextEncodeAceStepAudio1.5', clip=['8', 0], tags=prompt,
                  lyrics=plan['lyrics'], seed=seed, bpm=plan['bpm'],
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
    if xl and local_nodes and plan['planner'] and seconds >= 60 and not spec.get('lyrics') and expects_melodic_changes(prompt):
        primary = graph['2']
        alternative = dict(primary['inputs'], cfg_scale=1.4, top_p=.95,
                           temperature=max(1.0, primary['inputs']['temperature']))
        graph['13'] = node(primary['class_type'], **alternative)
        graph['14'] = node('AssetForgeAcePlan', primary=['2', 0], alternative=['13', 0])
        graph['5']['inputs']['positive'] = ['14', 0]
        graph['3']['inputs']['conditioning'] = ['14', 0]
    return graph


def sound(spec, path, update):
    seconds = neural_audio.duration(spec)
    plan = make_plan(spec)
    prompt = arrange(spec, plan, update)
    translated = plan.get('arrangement')=='gemma' and bool(re.search(r'[가-힣ぁ-ヿ一-鿿]',spec['prompt']))
    intent = spec['prompt']+' '+prompt
    checks = dict(bright_attacks=expects_bright_attacks(intent), melodic_changes=expects_melodic_changes(intent))
    local_nodes = True
    if spec.get('music_model') == 'ace_step_15_xl_sft':
        # Studio can also attach to a separately started ComfyUI instance.
        neural_audio.wait_for_engine()
        local_nodes = bool(engine.call(engine.COMFY+'/object_info/AssetForgeAcePlan', timeout=30))
        if not local_nodes:
            plan['legacy_engine'] = True
            spec = dict(spec, music_cfg=min(spec.get('music_cfg',3.5),3.5))
    for attempt in range(3):
        graph = graph_for(spec, prompt, plan['render_seconds'], attempt, plan=plan, local_nodes=local_nodes)
        update('노래 생성 중' if spec.get('lyrics') else '배경음악 생성 중')
        diagnostics = {}
        decoded, rate = neural_audio.render(graph, diagnostics=diagnostics)
        try:
            update('음악 구간 정리 및 신호 검사')
            rendered = neural_audio.prepare_audio(decoded, rate, plan['render_seconds'], spec['kind'],
                                                   fade=not plan['loop'])
            data, transition = export_section(rendered, rate, seconds, plan)
            peak = np.max(np.abs(data))
            if peak < 1e-4:
                raise ValueError('내보낼 구간이 무음입니다.')
            data *= .89 / peak
            quality = analyze(data, rate, transition, **checks)
            if spec.get('music_master'):
                update('음색과 음량 조정 중')
                raw = quality
                data, eq = master(data, rate, raw)
                data *= .89 / np.max(np.abs(data))
                quality = analyze(data, rate, transition, **checks)
                quality.update(before=raw,eq=eq)
            break
        except ValueError as exc:
            if attempt == 2:
                raise RuntimeError(f'정상적인 음악 생성에 실패했습니다: {exc}') from exc
    update('오디오 저장')
    if plan['bpm_source'] in ('manual', 'prompt'):
        quality['pulse_bpms'] = pulse_candidates(data, rate)
    if diagnostics.get('plan_check'):
        plan['code_check'] = diagnostics['plan_check'][0]
    if plan.get('legacy_engine'):
        quality['warnings'].append('XL 전용 노드를 찾지 못해 기본 CFG로 생성했습니다. 전용 엔진으로 재시작하세요.')
    if plan.get('arrangement')=='fallback':
        quality['warnings'].append('Gemma 편곡을 사용할 수 없어 기본 구성으로 생성했습니다.')
    elif plan.get('section_cues_fallback'):
        quality['warnings'].append('구간별 편곡을 적용하지 못해 기본 곡 구성으로 생성했습니다.')
    neural_audio.write_audio(path, data, rate, spec['sound'])
    return dict(seconds=round(len(data)/rate, 3), sample_rate=rate, prompt=prompt,
                model=graph['1']['inputs']['unet_name'], audio_workflow=graph, render_seed=graph['5']['inputs']['seed'],
                attempts=attempt+1, music_plan=plan, quality=quality, translated=translated)
