"""Stable Audio 3 generation through the existing local ComfyUI server."""
import io
import math
import time
from urllib.error import URLError
from urllib.parse import urlencode

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

import engine

SFX = {'attack', 'magic', 'explosion'}
CHECKPOINTS = {
    'sfx': 'stable_audio_3_small_sfx.safetensors',
    'music': 'stable_audio_3_small_music.safetensors',
    'long_music': 'stable_audio_3_medium.safetensors',
}
ENCODER = 't5gemma_b_b_ul2.safetensors'
SR = 44100


def duration(spec):
    if spec['kind'] in SFX:
        return spec['duration']
    if spec.get('music_seconds') is not None:
        return spec['music_seconds']
    # Old saved presets specify bars and BPM.
    bpm = spec.get('bpm') or {'theme': 94, 'battle': 138, 'boss': 158,'music':120}[spec['kind']]
    return min(180, max(10, spec.get('bars', 8) * 240 / bpm))


def prompt_for(spec, seconds):
    sfx = spec['kind'] in SFX
    prompt = spec['prompt']
    if spec.get('ai'):
        instruction = (
            'Translate the user request faithfully into a concise English audio recording caption. '
            'Describe audible sources, texture, timing, attack, impact and decay. '
            'For a weapon swing describe air displacement and metallic texture; '
            'For a sharp close-range sound describe a close-miked crisp transient, clear detail and a short natural decay. '
            'for falling rocks describe rushing air, impact, debris and rumble. '
            'Do not add bells, melody, laser tones or sirens unless requested. '
            'Use the actual requested sound; avoid visual descriptions.'
            if sfx else
            'Translate and refine the user request into an English instrumental music description. '
            'Preserve requested genre, mood, instruments, intensity and musical direction. '
            'Describe arrangement, rhythmic feel, melody, and development over the given duration. '
            'Use a coherent instrumental arrangement and avoid naming existing artists or songs. '
            'Do not add vocals unless explicitly requested.'
        )
        result = engine.gemma(
            f"{prompt}\nDuration: {seconds:g} seconds."
            + (f"\nRequested tempo: {spec['bpm']} BPM." if not sfx and spec.get('bpm') else ''),
            instruction + ' Return JSON with a prompt string, less than 120 English words.',
            {'type': 'object', 'properties': {'prompt': {'type': 'string'}}, 'required': ['prompt']},
            spec['seed'],
        )
        prompt = result['prompt'].strip()
        if not prompt:
            raise ValueError('Gemma가 빈 오디오 프롬프트를 반환했습니다.')
    if not sfx and spec.get('bpm'):
        prompt += f", approximately {spec['bpm']} BPM"
    return prompt


def graph_for(spec, prompt, seconds, extra_seconds=0, seed_offset=0):
    sfx = spec['kind'] in SFX
    ckpt = CHECKPOINTS['sfx' if sfx else 'long_music' if seconds > 120 else 'music']
    # Fractional duration conditioning produces invalid constant samples on
    # this ComfyUI/SA3 installation. Generate whole seconds and trim afterward.
    model_seconds = math.ceil(max(1.0, seconds)) + extra_seconds
    # Latents round to even frames. Round upward to cover the requested sample count.
    latent_seconds = math.ceil(model_seconds * SR / 4096) * 4096 / SR
    def node(name, **inputs):
        return {'class_type': name, 'inputs': inputs}
    return {
        '1': node('CheckpointLoaderSimple', ckpt_name=ckpt),
        '2': node('CLIPTextEncode', clip=['8', 0], text=prompt),
        '3': node('CLIPTextEncode', clip=['8', 0], text=''),
        '4': node('EmptyLatentAudio', seconds=latent_seconds, batch_size=1),
        '5': node('KSampler', model=['1', 0], positive=['9', 0], negative=['9', 1],
                  latent_image=['4', 0], seed=(spec['seed']+seed_offset)%2147483648, steps=8, cfg=1.0,
                  sampler_name='lcm', scheduler='simple', denoise=1.0),
        '6': (node('VAEDecodeAudioTiled', samples=['5', 0], vae=['1', 2],
                   tile_size=256, overlap=32) if seconds > 120 and not sfx else
              node('VAEDecodeAudio', samples=['5', 0], vae=['1', 2])),
        '7': node('PreviewAudio', audio=['6', 0]),
        '8': node('CLIPLoader', clip_name=ENCODER, type='stable_audio', device='default'),
        '9': node('ConditioningStableAudio', positive=['2', 0], negative=['3', 0],
                  seconds_start=0.0, seconds_total=model_seconds),
    }


def wait_for_engine():
    for _ in range(90):
        if engine.available(engine.COMFY + '/system_stats'):
            return
        time.sleep(1)
    raise RuntimeError('ComfyUI 연결 실패')


def render(graph, *, diagnostics=None, timeout=1800):
    wait_for_engine()
    pid = engine.call(engine.COMFY + '/prompt', {'prompt': graph}, timeout=30)['prompt_id']
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            history = engine.call(engine.COMFY + '/history/' + pid, timeout=30).get(pid)
        except (TimeoutError, URLError):
            # Long audio decoding can temporarily block the ComfyUI event loop.
            # Keep polling the same prompt rather than submitting a duplicate.
            time.sleep(1)
            continue
        if history:
            outputs = history.get('outputs', {})
            if diagnostics is not None:
                cached = {node for kind, msg in history.get('status', {}).get('messages', [])
                          if kind == 'execution_cached' for node in msg.get('nodes', [])}
                for result in outputs.values():
                    for name in ('plan_check','ace_sampling'):
                        if result.get(name):
                            diagnostics[name] = result[name]
                if '5' in cached and graph.get('5',{}).get('class_type') == 'AssetForgeAceSampler':
                    diagnostics['ace_sampling'] = [dict(reused=True)]
            entries = outputs.get('7', {}).get('audio', [])
            if not entries:
                messages = history.get('status', {}).get('messages', [])
                raise RuntimeError(next((msg.get('exception_message') for kind, msg in messages
                                         if kind == 'execution_error'), '오디오 생성 실패'))
            blob = engine.call(engine.COMFY + '/view?' + urlencode(entries[0]), timeout=120, raw=True)
            return sf.read(io.BytesIO(blob), dtype='float32', always_2d=True)
        time.sleep(1)
    raise RuntimeError('오디오 생성 시간 초과. ComfyUI 작업 상태를 확인해 주세요.')


def write_audio(path, data, rate, fmt):
    with sf.SoundFile(path, 'w', samplerate=rate, channels=data.shape[1],
                      subtype='PCM_16' if fmt == 'wav' else 'VORBIS') as stream:
        for i in range(0, len(data), 4096):
            stream.write(data[i:i+4096])


def prepare_audio(data, rate, seconds, kind, *, fade=True):
    """Check the decoded waveform before fades or normalization hide failures."""
    if not len(data) or not np.isfinite(data).all():
        raise ValueError('유효하지 않은 오디오 신호')
    dc = data.mean(axis=0, dtype=np.float64)
    if np.any(np.abs(dc) > .25) or np.mean(np.abs(data) >= .9999) > .25:
        raise ValueError('오디오 모델 출력이 포화되거나 DC 값으로 고정됨')
    data = data - dc.astype(data.dtype)
    if np.max(np.abs(data)) < 1e-4 or np.sqrt(np.mean(data*data)) < 1e-6:
        raise ValueError('오디오 모델이 무음을 반환함')
    length = round(seconds * rate)
    if len(data) < length - rate * .15:
        raise ValueError(f'모델 출력 길이가 부족합니다 ({len(data)/rate:.2f}초).')
    if kind in SFX:
        # Remove inaudible rumble and DC. A subtle presence boost helps sharp
        # weapon attacks, while explosions retain their audible low end.
        cutoff = 65 if kind == 'attack' else 18
        data = sosfiltfilt(butter(2, cutoff, fs=rate, btype='highpass', output='sos'), data, axis=0)
        if kind == 'attack':
            presence = sosfiltfilt(butter(2, 2200, fs=rate, btype='highpass', output='sos'), data, axis=0)
            data += .32 * presence
        if len(data) > length:
            # Keep the attack if the model places the event past the requested end.
            energy = np.sum(data*data, axis=1)
            cumulative = np.concatenate(([0.0], np.cumsum(energy, dtype=np.float64)))
            windows = cumulative[length:] - cumulative[:-length]
            if windows[0] < .85 * windows.max():
                start = int(np.argmax(windows))
                data = data[start:]
    data = data[:length]
    if len(data) < length:
        data = np.pad(data, ((0, length-len(data)), (0, 0)))
    if np.max(np.abs(data)) < 1e-4:
        raise ValueError('요청한 구간에 소리 이벤트가 없음')
    # Short attacks need minimal fade-in to retain the transient.
    fade_in = min(len(data)//4, round(rate * (.002 if kind in SFX else .12))) if fade else 0
    fade_out = min(len(data)//4, round(rate * (.025 if kind in SFX else .12))) if fade else 0
    if fade_in:
        data[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    if fade_out:
        data[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    peak = np.max(np.abs(data))
    data *= .94 / peak
    return data


def sound(spec, path, update):
    seconds = duration(spec)
    update('Gemma · 오디오 프롬프트 구성' if spec['ai'] else '오디오 프롬프트 준비')
    prompt = prompt_for(spec, seconds)
    label = 'Stable Audio 3 · 효과음 생성' if spec['kind'] in SFX else 'Stable Audio 3 · 음악 생성'
    for attempt in range(3):
        graph = graph_for(spec, prompt, seconds, extra_seconds=attempt if spec['kind'] in SFX else 0,
                          seed_offset=attempt)
        update(label if attempt == 0 else f'{label} · 신호 오류 재시도 {attempt}/2')
        decoded, rate = render(graph)
        try:
            data = prepare_audio(decoded, rate, seconds, spec['kind'])
            break
        except ValueError as exc:
            if attempt == 2:
                raise RuntimeError(f'정상적인 오디오 생성에 실패했습니다: {exc}') from exc
    update('오디오 길이 정리 및 저장')
    write_audio(path, data, rate, spec['sound'])
    return dict(seconds=round(len(data)/rate, 3), sample_rate=rate,
                prompt=prompt, model=graph['1']['inputs']['ckpt_name'], audio_workflow=graph,
                render_seed=graph['5']['inputs']['seed'], attempts=attempt+1)

