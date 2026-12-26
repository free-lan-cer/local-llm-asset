"""Local stereo signal checks and sample-continuous loop transitions for ACE."""
import numpy as np
from scipy.fft import rfft


def energy_blocks(x, rate):
    n = rate // 10
    blocks = x[:len(x)//n*n].reshape(-1,n*x.shape[1])
    return np.sqrt(np.einsum('ij,ij->i', blocks, blocks)/blocks.shape[1])


def export_section(x, rate, seconds, plan):
    """Join the tail to a reserved lead-in, then wrap to the next sample."""
    n = round(seconds*rate)
    if not plan['loop']:
        return x[:n], {}
    room = len(x)-n
    energy = energy_blocks(x, rate)
    active = np.flatnonzero(energy > max(.001, energy.max()*.035))
    lead = int(active[0])*rate//10 if len(active) else 0
    beat = 60/plan['bpm']
    overlap = min(round(min(1.5,beat*2)*rate),room-lead)
    if overlap < rate//20:
        # At the model duration limit there may be no spare audio.
        data = x[:n].copy()
        k = rate//100
        ramp = np.linspace(0,1,k,dtype=x.dtype)[:,None]
        data[:k] *= ramp
        data[-k:] *= 1-ramp
        return data, dict(crossfade_ms=0)
    start = lead+overlap
    data = x[start:start+n].copy()
    t = np.linspace(0,np.pi/2,overlap,dtype=x.dtype)[:,None]
    data[-overlap:] = data[-overlap:]*np.cos(t) + x[lead:start]*np.sin(t)
    return data, dict(crossfade_ms=round(1000*overlap/rate), start_ms=round(1000*start/rate))


def analyze(data, rate, loop_info):
    """Report symptoms, never grade composition or EQ a track to a fixed target."""
    energy = energy_blocks(data, rate)
    active = np.flatnonzero(energy > max(.001, energy.max()*.02))
    tail = (len(energy)-1-int(active[-1]))/10 if len(active) else len(energy)/10
    # Welch power in 1 Hz bins. Accumulate in small chunks for 10 minute tracks.
    window = np.hanning(rate).astype('float32')
    frames = np.lib.stride_tricks.sliding_window_view(data,rate,axis=0)[::rate//2]
    power = np.zeros(rate//2+1)
    for i in range(0,len(frames),10):
        block = rfft(frames[i:i+10]*window)
        power += (abs(block)**2).sum(axis=(0,1))
    total = max(power[20:20000].sum(),1e-12)
    low = round(float(100*power[20:250].sum()/total),1)
    mid = round(float(100*power[500:4000].sum()/total),1)
    warnings = []
    if low > 80 and mid < 12:
        warnings.append('저음이 강하고 중음이 약함')
    if power[15749:15752].sum()/total > .001 and power[15750] > 30*np.median(power[15730:15771]):
        warnings.append('15.75 kHz 부근의 강한 고주파')
    if tail >= 2:
        warnings.append(f'끝부분 약 {tail:g}초가 조용함')
    if loop_info.get('crossfade_ms') == 0:
        warnings.append('루프 여유 구간이 부족해 짧은 페이드만 적용')
    if loop_info and len(active)>1 and np.diff(active).max()>10:
        warnings.append('루프 안에 1초 이상 조용한 구간이 있음')
    return dict(low_pct=low, mid_pct=mid, quiet_tail=tail, warnings=warnings, **loop_info)
