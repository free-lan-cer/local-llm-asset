"""Local stereo signal checks and sample-continuous loop transitions for ACE."""
import numpy as np
from scipy.fft import rfft
from scipy.signal import butter, sosfiltfilt, iirnotch, tf2sos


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


def master(data, rate, raw):
    """Apply linked stereo EQ with bounded corrections and preserve dynamics."""
    low, mid = raw['low_pct'], raw['mid_pct']
    bass_db = -min(9, max(0, (low-30)*.17))
    presence_db = min(4, max(0, (48-mid)*.1))
    def band(freq, kind):
        return sosfiltfilt(butter(2, freq, fs=rate, btype=kind, output='sos'),data,axis=0).astype('float32')
    data = band(28,'highpass')
    if bass_db:
        data += (10**(bass_db/20)-1)*band(220,'lowpass')
    if presence_db:
        data += (10**(presence_db/20)-1)*band([600,3900],'bandpass')
    if raw['whistle']:
        data = sosfiltfilt(tf2sos(*iirnotch(15750,45,rate)),data,axis=0).astype('float32')
    # A soft knee limits isolated peaks without hard clipping.
    peak = np.max(np.abs(data))
    if peak < 1e-6:
        raise ValueError('보정 후 신호가 너무 약합니다.')
    data *= 1/peak
    magnitude = np.max(np.abs(data),axis=1)
    hot = magnitude > .7
    data[hot] *= ((.7+.3*np.tanh((magnitude[hot]-.7)/.3))/magnitude[hot])[:,None]
    return data, dict(bass_db=round(bass_db,1),presence_db=round(presence_db,1))


def analyze(data, rate, loop_info, *, bright_attacks=False, melodic_changes=False):
    """Report symptoms, never grade composition or EQ a track to a fixed target."""
    energy = energy_blocks(data, rate)
    active = np.flatnonzero(energy > max(.001, energy.max()*.02))
    tail = (len(energy)-1-int(active[-1]))/10 if len(active) else len(energy)/10
    # Welch power in 1 Hz bins. Accumulate in small chunks for 10 minute tracks.
    window = np.hanning(rate).astype('float32')
    frames = np.lib.stride_tricks.sliding_window_view(data,rate,axis=0)[::rate//2]
    power = np.zeros(rate//2+1)
    levels = []
    peaks = []
    for i in range(0,len(frames),10):
        block = rfft(frames[i:i+10]*window)
        spectrum = (abs(block)**2).sum(axis=1)
        power += spectrum.sum(axis=0)
        peaks.extend(66+spectrum[:,66:1481].argmax(axis=1))
        levels.append(np.stack([spectrum[:,a:b].sum(axis=1) for a,b in
                                ((20,20000),(4000,20000),(8000,20000))],axis=1))
    total = max(power[20:20000].sum(),1e-12)
    low = round(float(100*power[20:250].sum()/total),1)
    mid = round(float(100*power[500:4000].sum()/total),1)
    high = round(float(100*power[4000:20000].sum()/total),3)
    air = round(float(100*power[8000:20000].sum()/total),3)
    warnings = []
    # Evaluate active seconds so quiet intros and fades cannot trigger a warning.
    energy, upper, air_band = np.concatenate(levels).T
    audible = energy > max(1e-12, energy.max()*.001)
    thin = (upper < energy*.0035) & (air_band < energy*.0002)
    limited = bool(bright_attacks and audible.any() and thin[audible].mean() >= .8)
    if limited:
        warnings.append('요청한 밝은 악기 음색에 비해 대부분의 구간에서 고역이 약합니다.')
    # A dominant harmonic can belong to any instrument; this measures sustained
    # spectral concentration and is not a transcription of the melody.
    pitches = np.rint(69+12*np.log2(np.asarray(peaks)[audible]/440)).astype(int)
    counts = np.sort(np.bincount(pitches))
    top_three_pct = round(float(100*counts[-3:].sum()/max(1,len(pitches))),1)
    concentrated = bool(melodic_changes and len(pitches)>=40 and top_three_pct>=85)
    if concentrated:
        warnings.append(f'활성 구간의 {top_three_pct:g}%에서 가장 강한 음이 세 음높이에 집중됩니다. 요청한 선율 변화를 들어 보세요.')
    if low > 80 and mid < 12:
        warnings.append('저음이 강하고 중음이 약함')
    whistle = bool(power[15749:15752].sum()/total > .001 and power[15750] > 30*np.median(power[15730:15771]))
    if whistle:
        warnings.append('15.75 kHz 부근의 강한 고주파')
    if tail >= 2:
        warnings.append(f'끝부분 약 {tail:g}초가 조용함')
    if loop_info.get('crossfade_ms') == 0:
        warnings.append('루프 여유 구간이 부족해 짧은 페이드만 적용')
    if loop_info and len(active)>1 and np.diff(active).max()>10:
        warnings.append('루프 안에 1초 이상 조용한 구간이 있음')
    return dict(low_pct=low, mid_pct=mid, high_pct=high, air_pct=air, limited_highs=limited,
                top_three_pitch_pct=top_three_pct, concentrated_pitches=concentrated,
                quiet_tail=tail, warnings=warnings, whistle=whistle, **loop_info)
