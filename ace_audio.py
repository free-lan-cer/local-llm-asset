"""Prompt-first music generation with the local ACE-Step 1.5 models."""
import math
import re
import numpy as np
import engine
import neural_audio
from music_plan import expects_bright_attacks, expects_melodic_changes, make_plan, render_caption
from music_quality import analyze, export_section, master

MODEL = 'acestep_v1.5_turbo.safetensors'
XL_SFT_MODEL = 'acestep_v1.5_xl_sft_bf16.safetensors'
ENCODER = 'qwen_0.6b_ace15.safetensors'
PLANNER = 'qwen_1.7b_ace15.safetensors'
VAE = 'ace_1.5_vae.safetensors'


def graph_for(spec, prompt, seconds, attempt=0, *, plan=None):
    def node(name, **inputs):
        return {'class_type': name, 'inputs': inputs}

    seed = (spec['seed'] + attempt) % 2147483648
    xl = spec.get('music_model') == 'ace_step_15_xl_sft'
    model = XL_SFT_MODEL if xl else MODEL
    plan = plan or make_plan(spec)
    # Align the 25 Hz latent length with the 5 Hz planner's token count.
    latent_seconds = math.ceil(seconds * 25) / 25
    return {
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
                  cfg=spec.get('music_cfg',3.5) if xl else 1.0,
                  sampler_name='euler', scheduler='simple', denoise=1.0),
        # Bound the decoding working set for long tracks on 8 GB GPUs.
        '6': (node('VAEDecodeAudioTiled', samples=['5', 0], vae=['10', 0],
                   tile_size=512, overlap=32) if seconds > 180 else
              node('VAEDecodeAudio', samples=['5', 0], vae=['10', 0])),
        # Reserve headroom before ComfyUI converts float samples to PCM16 FLAC.
        '11': node('AudioAdjustVolume', audio=['6', 0], volume=-6),
        '7': node('PreviewAudio', audio=['11', 0]),
    }


def sound(spec, path, update):
    seconds = neural_audio.duration(spec)
    plan = make_plan(spec)
    prompt = spec['prompt']
    translated = spec.get('ai',False) and bool(re.search(r'[가-힣ぁ-ヿ一-鿿]',prompt))
    if translated:
        update('Gemma · 음악 설명 번역')
        prompt = engine.gemma(prompt,
            'Translate the music request to English. Keep all genres, instruments, BPM, key, meter, '
            'structure and performance directions. Preserve English phrases. Do not rewrite or add details.',
            {'type':'object','properties':{'prompt':{'type':'string'}},'required':['prompt']},
            spec['seed'])['prompt'].strip()
        if not prompt:
            raise ValueError('번역 결과가 비어 있습니다. 번역을 끄고 다시 시도하세요.')
    checks = dict(bright_attacks=expects_bright_attacks(prompt), melodic_changes=expects_melodic_changes(prompt))
    prompt = render_caption(prompt)
    for attempt in range(3):
        graph = graph_for(spec, prompt, plan['render_seconds'], attempt, plan=plan)
        update('노래 생성 중' if spec.get('lyrics') else '배경음악 생성 중')
        decoded, rate = neural_audio.render(graph)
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
    neural_audio.write_audio(path, data, rate, spec['sound'])
    return dict(seconds=round(len(data)/rate, 3), sample_rate=rate, prompt=prompt,
                model=graph['1']['inputs']['unet_name'], audio_workflow=graph, render_seed=graph['5']['inputs']['seed'],
                attempts=attempt+1, music_plan=plan, quality=quality, translated=translated)
