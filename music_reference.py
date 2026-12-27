"""Local-only music references. Client filenames are display labels, never paths."""
import json
import re
import tempfile
import threading
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf
from engine import ACE_MAX_SECONDS

ROOT = Path(__file__).resolve().parent/'state'/'music_references'
MAX_BYTES = 256 * 1024 * 1024
RATE = 48000
_convert = threading.Lock()


def audio_path(reference_id):
    if not isinstance(reference_id, str) or not re.fullmatch('[a-f0-9]{32}', reference_id):
        raise ValueError('잘못된 참고 음원 ID입니다.')
    path = ROOT/(reference_id+'.wav')
    if not path.is_file() or path.resolve().parent != ROOT.resolve():
        raise ValueError('참고 음원이 없습니다. 다시 업로드하거나 참고를 해제하세요.')
    return path


def info(reference_id):
    path = audio_path(reference_id).with_suffix('.json')
    if not path.is_file() or path.resolve().parent != ROOT.resolve():
        raise ValueError('참고 음원 정보가 없습니다.')
    return json.loads(path.read_text('utf8'))


def library():
    entries = {}
    for path in sorted(ROOT.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            entries[path.stem] = info(path.stem)
        except (ValueError, OSError):
            continue
    return entries


def _decode(raw, dest):
    import av

    # SoundFile only sees the uploaded bytes, never a URI or an external playlist.
    with sf.SoundFile(raw) as source:
        if source.format not in ('WAV', 'WAVEX', 'RF64', 'FLAC', 'OGG', 'MP3', 'MPEG'):
            raise ValueError('WAV, FLAC, OGG, MP3 파일만 지원합니다.')
        if source.channels not in (1, 2) or not 8000 <= source.samplerate <= 192000:
            raise ValueError('8~192 kHz 모노 또는 스테레오 음원을 사용하세요.')
        if not 1 <= source.frames/source.samplerate <= ACE_MAX_SECONDS:
            raise ValueError(f'참고 음원은 1~{ACE_MAX_SECONDS:,}초까지 사용할 수 있습니다.')
        resampler = av.AudioResampler(format='fltp', layout='stereo', rate=RATE)
        peak = 0
        with sf.SoundFile(dest, 'w', RATE, 2, subtype='PCM_16', format='WAV') as out:
            while True:
                block = source.read(65536, dtype='float32', always_2d=True)
                frame = None
                if len(block):
                    if source.channels == 1:
                        block = np.repeat(block, 2, axis=1)
                    frame = av.AudioFrame.from_ndarray(np.ascontiguousarray(block.T),
                                                       format='fltp', layout='stereo')
                    frame.sample_rate = source.samplerate
                for converted in resampler.resample(frame):
                    data = converted.to_ndarray().T
                    if not np.isfinite(data).all() or out.tell()+len(data) > RATE*ACE_MAX_SECONDS:
                        raise ValueError('손상되었거나 너무 긴 음원입니다.')
                    peak = max(peak, np.abs(data).max())
                    out.write(data)
                if frame is None:
                    break
            if out.tell() < RATE or peak < 1e-4:
                raise ValueError('음원이 무음이거나 너무 짧습니다.')
            return out.tell()/RATE


def upload(stream, length, filename):
    if not 0 < length <= MAX_BYTES:
        raise ValueError('참고 음원은 최대 256 MB까지 업로드할 수 있습니다.')
    name = re.split(r'[/\\]', filename)[-1]
    name = ''.join(c for c in name if c.isprintable()).strip()[:180] or '참고 음원'
    ROOT.mkdir(parents=True, exist_ok=True)
    uid = uuid.uuid4().hex
    dest = ROOT/(uid+'.wav')
    meta = dest.with_suffix('.json')
    with _convert, tempfile.SpooledTemporaryFile(max_size=4*1024*1024, dir=ROOT) as raw:
        while length:
            chunk = stream.read(min(1024*1024, length))
            if not chunk:
                raise ValueError('음원 업로드가 중단됐습니다.')
            raw.write(chunk)
            length -= len(chunk)
        raw.seek(0)
        try:
            seconds = _decode(raw, dest)
            item = dict(id=uid, name=name, seconds=seconds)
            meta.write_text(json.dumps(item, ensure_ascii=False), encoding='utf8')
            return item
        except Exception as exc:
            dest.unlink(missing_ok=True)
            meta.unlink(missing_ok=True)
            if isinstance(exc, sf.SoundFileError):
                raise ValueError('음원을 읽지 못했습니다. WAV, MP3, FLAC, OGG 파일을 확인하세요.') from exc
            raise
