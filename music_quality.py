"""Local stereo signal checks and sample-continuous loop transitions for ACE."""
import numpy as np
from scipy.fft import rfft
from scipy.signal import butter, sosfiltfilt, iirnotch, tf2sos, correlate, find_peaks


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


def filtered(data, rate, sos):
    """Limit the forward/backward filter's double-precision buffers on long music."""
    result = np.empty_like(data, dtype=np.float32)
    guard = rate//2
    for left in range(0, len(data), 8*rate):
        right = min(len(data), left+8*rate)
        start = max(0, left-guard)
        block = sosfiltfilt(sos, data[start:right+guard], axis=0)
        result[left:right] = block[left-start:right-start]
    return result


def lift_center(data, rate):
    """Lift the vocal range of the stereo mid while leaving side information intact."""
    if data.ndim != 2 or data.shape[1] != 2 or rate <= 9000:
        return 0.0
    gain_db = 1.2
    mid = (data[:, 0] + data[:, 1]) * .5
    presence = filtered(mid, rate, butter(2, (300, 4000), 'bandpass', fs=rate, output='sos'))
    presence *= 10**(gain_db/20) - 1
    data += presence[:, None]
    return gain_db


def _dynamic_cut(data, rate, strength, limit, cutoff, kind):
    """Smooth one gain envelope across both channels without splitting the waveform."""
    if not strength.any():
        return 0.0
    depth = np.convolve(strength, np.hanning(9)/4, mode='same')
    band = filtered(data, rate, butter(2, cutoff, kind, fs=rate, output='sos'))
    gains = 10**(-limit*depth/20) - 1
    centers = (np.arange(len(depth))+.5)*(rate//20)
    for start in range(0, len(data), rate):
        end = min(start+rate, len(data))
        gain = np.interp(np.arange(start,end), centers, gains)
        data[start:end] += gain[:,None]*band[start:end]
    return round(limit*float(depth.max()), 2)


def tame_sustained_highs(data, rate, *, control_edge=False, instrumental=None):
    """Distinguish high-frequency hiss from a sustained, piercing lead."""
    n = rate // 20
    count = len(data) // n
    if rate < 36000 or count < 20:
        return 0.0, 0.0
    frames = data[:count*n].reshape(count, n, -1)
    window = np.hanning(n).astype('float32')
    bands = np.fft.rfftfreq(n, 1/rate)
    lo, hi = np.searchsorted(bands, [8000, 16000])
    noisy = np.zeros(count, dtype=np.float32)
    prominent = np.zeros_like(noisy)
    harsh = np.zeros_like(noisy)
    lower,upper_edge = np.searchsorted(bands,[2400,4700])
    mid, edge, top = np.searchsorted(bands, [1000, 3500, 7500])
    for start in range(0, count, 128):
        part = frames[start:start+128]
        power = np.sum(abs(rfft(part*window[None,:,None], axis=1))**2, axis=2)
        high = power[:,lo:hi] + 1e-12
        flatness = np.exp(np.log(high).mean(axis=1))/high.mean(axis=1)
        total = np.maximum(power[:,1:].sum(axis=1), 1e-8)
        share = high.sum(axis=1)/total
        noisy[start:start+len(part)] = (flatness > .4) & (share > .04) & (high.mean(axis=1) > .001)
        if instrumental is not None:
            # Require broad, noisy energy. A clean sustained note or an
            # isolated cymbal should retain its upper harmonics and attack.
            band = power[:,lower:upper_edge]+1e-12
            spread = np.exp(np.log(band).mean(axis=1))/band.mean(axis=1)
            fraction = band.sum(axis=1)/total
            harsh[start:start+len(part)] = ((spread>.08) & (fraction>.10)
                & (band.sum(axis=1)>.55*power[:,mid:lower].sum(axis=1))
                & (total>.00004*n*n))
        if control_edge:
            # Measure both absolute share and balance against the neighboring
            # mids so a bright hit or a thin, quiet reverb tail won't trigger it.
            upper = power[:,edge:top].sum(axis=1)
            body = power[:,mid:edge].sum(axis=1)
            prominent[start:start+len(part)] = ((upper > total*.075) & (upper > .35*body)
                                                & (total > .00001*n*n))
    # An isolated hi-hat or consonant must not engage the filter. Smooth
    # changes across adjacent frames instead of processing clips separately.
    density = np.convolve(noisy, np.ones(11)/11, mode='same')
    hiss = _dynamic_cut(data, rate, np.clip((density-.5)*2, 0, 1), 1.5, 8000, 'highpass')
    occupancy = np.convolve(prominent, np.ones(15)/15, mode='same')
    edge_cut = _dynamic_cut(data, rate, np.clip((occupancy-.5)*2, 0, 1), 2.0, (3500,7500), 'bandpass')
    if instrumental is not None:
        density = np.convolve(harsh,np.ones(9)/9,mode='same')
        depth = np.clip((density-.4)/.6,0,1)
        # Limit overlap with the existing edge filter.
        depth *= 1-.6*np.clip((occupancy-.5)*2,0,1)
        instrumental['harsh_cut_db'] = _dynamic_cut(data,rate,depth,2.5,(2400,4700),'bandpass')
    return hiss, edge_cut


def soften_locked_bands(data,rate,quality):
    """Attenuate only exceptionally persistent narrow peaks, linked across stereo."""
    if not quality.get('tone_lock'):
        return data,[]
    applied = []
    for band in sorted(quality['persistent_bands'],key=lambda b:-b['share'])[:5]:
        hz = band['hz']
        if band['occupancy']<85 or band['share']<3.5 or any(abs(hz-b['hz'])<20 for b in applied):
            continue
        cut = min(12.,10*np.log10(band['share']/2.25))
        # Zero-phase narrow notch in parallel with the original signal. Limit the
        # depth so a melodic note passing through that frequency stays audible.
        wet = filtered(data,rate,tf2sos(*iirnotch(hz,hz/12.,rate)))
        dry = float(10**(-cut/20))
        wet *= 1-dry
        wet += data*dry
        data = wet
        applied.append(dict(hz=hz,cut_db=round(float(cut),1)))
    return data,applied


def master(data, rate, raw, *, tame_highs=True, vocals=False, instrumental=False):
    """Correct excess lows and narrow interference without saturating peaks."""
    bass_db = -min(4, max(0, (raw['low_pct']-45)*.12))
    def band(freq, kind):
        return filtered(data, rate, butter(2, freq, fs=rate, btype=kind, output='sos'))
    data = band(22,'highpass')
    if bass_db:
        data += (10**(bass_db/20)-1)*band(220,'lowpass')
    if raw['whistle']:
        data = filtered(data, rate, tf2sos(*iirnotch(15750,45,rate)))
    data,band_cuts = soften_locked_bands(data,rate,raw)
    report = {}
    reduction, edge_cut = (tame_sustained_highs(data, rate, control_edge=raw['high_pct'] >= 4,
                                              instrumental=report if instrumental else None)
                           if tame_highs else (0.0, 0.0))
    presence = lift_center(data, rate) if vocals else 0.0
    # The caller applies a single linked peak gain after filtering. A nonlinear
    # per-sample gain would introduce new harmonics in exposed lead instruments.
    if np.max(np.abs(data)) < 1e-6:
        raise ValueError('보정 후 신호가 너무 약합니다.')
    return data, dict(bass_db=round(bass_db,1), presence_db=presence, treble_cut_db=reduction,
                      edge_cut_db=edge_cut,band_cuts=band_cuts,**report)


def section_change(bands):
    """Mean redistribution of spectral energy between adjacent 10s sections."""
    # One-second Welch frames overlap by half a second. Use the non-overlapping
    # subset so frames at the section boundary never count in both sections.
    frames = bands[::2]
    count = len(frames)//10
    if count < 3:
        return None
    sections = frames[:count*10].reshape(count,10,-1).sum(axis=1)
    energy = sections.sum(axis=1)
    active = energy > max(1e-12, energy.max()*.001)
    pairs = active[1:] & active[:-1]
    if not pairs.any():
        return None
    shares = sections/np.maximum(energy[:,None],1e-12)
    differences = np.abs(np.diff(shares,axis=0)).sum(axis=1)/2
    return round(float(differences[pairs].mean()*100),1)


def movement_contrast(bands, ends):
    """Compare active 1 s frames before the fade or loop transition."""
    frames = bands[::2]
    floor = max(1e-12,frames.sum(axis=1).max()*.001)
    sections = []
    start = 0
    for end in ends[:-1]:
        part = frames[start:round(end)]
        active = part[part.sum(axis=1)>floor]
        if len(active)<3:
            return {}
        sections.append(active.mean(axis=0))
        start = round(end)
    power = np.stack(sections)
    energy = power.sum(axis=1)
    level = 10*np.log10(energy/energy.max())
    shares = power/energy[:,None]
    shift = float(np.abs(np.diff(shares,axis=0)).sum(axis=1).mean()*50)
    span = float(np.ptp(level))
    result = dict(movement_levels_db=[round(float(v),1) for v in level],movement_range_db=round(span,1),
                  movement_shift_pct=round(shift,1),flat_arrangement=span<1.6 and shift<10)
    if len(level)==5:
        rise = float(level[4]-level[2])
        contrast = float(np.abs(shares[4]-shares[2]).sum()*50)
        # Also catch tracks with a quiet intro and a long mid-song plateau.
        result.update(climax_rise_db=round(rise,1),climax_shift_pct=round(contrast,1),
                      weak_climax=rise<.6 and contrast<9 and float(np.ptp(level[2:]))<1.6)
    return result


def pulse_candidates(data, rate):
    """Find recurring onset intervals. Half/double-time are both plausible."""
    # Sample at most five 12s excerpts. Keep the requested tempo out of the
    # measurement and discard peaks which only occur in one short excerpt.
    span = 12*rate
    count = min(5, len(data)//span)
    if count < 2:
        return []
    size, step = rate//20, rate//200
    window = np.hanning(size).astype('float32')
    estimates = []
    for start in np.linspace(0, len(data)-span, count, dtype=int):
        mono = data[start:start+span].mean(axis=1)
        frames = np.lib.stride_tricks.sliding_window_view(mono, size)[::step]
        spectrum = np.log1p(100 * np.abs(rfft(frames*window)))
        onset = np.maximum(spectrum[2:]-spectrum[:-2], 0).mean(axis=1)
        onset -= onset.mean()
        ac = correlate(onset, onset, mode='full')[len(onset)-1:len(onset)+241]
        estimates.append(ac / max(float(ac[0]), 1e-9))
    typical = np.median(estimates, axis=0)
    peaks, _ = find_peaks(typical, height=.2, distance=4)
    peaks = [i for i in peaks if 50 <= i <= 240]
    strongest = sorted(peaks, key=lambda i: -typical[i])[:3]
    return [round(60*rate/(step*int(i)), 1) for i in strongest]


def dominant_tone(peaks, shares, audible):
    """Most seconds in any 30 s window dominated by one narrow midrange pitch."""
    # Only independent seconds. Omit quiet frames without closing gaps in time.
    hz = np.asarray(peaks)[::2]
    mask = audible[::2] & (np.asarray(shares)[::2] >= .18)
    if len(hz) < 30 or not mask.any():
        return 0, None
    pitch = np.rint(69+12*np.log2(hz/440)).astype(int)
    best, frequency = 0, None
    for note in np.unique(pitch[mask]):
        matches = (pitch == note) & mask
        counts = np.convolve(matches, np.ones(30, dtype=int), 'valid')
        start = int(np.argmax(counts))
        if counts[start] > best:
            best = int(counts[start])
            frequency = int(np.median(hz[start:start+30][matches[start:start+30]]))
    return best, frequency


def persistent_bands(power,frames,audible):
    """Find narrow ridges that dominate for most of a track, independent of stereo phase."""
    active = frames[::2][audible[::2]]
    if len(active)<20:
        return []
    peaks,_ = find_peaks(power[:3500],distance=14)
    peaks = [int(i) for i in peaks if i>=180]
    total = max(1e-12,power[20:20000].sum())
    result = []
    for hz in sorted(peaks,key=lambda i:-power[i])[:24]:
        share = power[hz-4:hz+5].sum()/total
        if share < .025:
            continue
        occupancy = np.mean(active[:,hz-4:hz+5].sum(1)>.01)
        if occupancy>=.75:
            result.append(dict(hz=hz,share=round(100*float(share),2),occupancy=round(100*float(occupancy),1)))
    return result


def phrase_repetition(data,rate):
    """Look for multi-second cycles in changing midrange spectra, not just similar beats."""
    hop = rate//10
    n = len(data)//hop
    if n<300:
        return 0.
    win = np.hanning(hop).astype('float32')
    edges = np.unique(np.rint(np.geomspace(14,240,49)).astype(int))
    bands = []
    for i in range(0,n,128):
        block = data[i*hop:min(i+128,n)*hop].reshape(-1,hop,data.shape[1])
        power = (abs(rfft(block*win[None,:,None],axis=1)[:,:240])**2).sum(axis=2)
        energy = np.add.reduceat(power,edges[:-1],axis=1)
        bands.append(np.sqrt(energy/np.maximum(energy.sum(1,keepdims=True),1e-9)))
    x = np.concatenate(bands)
    length = min(480,n)
    best = 0.
    for i in range(0,n-length+1,60):
        block = x[i:i+length]
        centered = block-block.mean(0)
        norms = np.linalg.norm(centered,axis=1)
        if np.mean(norms>.05)<.8:
            continue
        unit = centered/np.maximum(norms[:,None],.05)
        ac = correlate(unit,unit,mode='full',method='fft')[length-1:,unit.shape[1]-1]
        # At least three cycles in the window, with peaks at two successive lags.
        lag = np.arange(15,length//3+1)
        score = np.minimum(ac[lag]/(length-lag),ac[2*lag]/(length-2*lag))
        best = max(best,float(score.max()))
    return round(best*100,1)


def _tuning_votes(power):
    """Circular offsets within a semitone, independent of key and chord changes."""
    # Multiple prominent peaks must agree. A single bend or vibrato is not evidence.
    band = power[:,220:1601]
    peaks = (band>power[:,219:1600]) & (band>power[:,221:1602])
    bins = np.argpartition(np.where(peaks,band,0),-10,axis=1)[:,-10:]+220
    rows = np.arange(len(power))[:,None]
    strength = power[rows,bins]
    valid = peaks[rows,bins-220] & (strength>strength.max(axis=1,keepdims=True)*.04)
    a,b,c = [np.log(np.maximum(power[rows,bins+i],1e-18)) for i in (-1,0,1)]
    hz = bins + np.clip(.5*(a-c)/np.minimum(a-2*b+c,-1e-9),-.5,.5)
    weight = np.sqrt(strength)*valid
    vote = (weight*np.exp(2j*np.pi*12*np.log2(hz/440))).sum(1)/np.maximum(weight.sum(1),1e-12)
    return np.where(valid.sum(1)>=3,vote,0)


def _local_pulse(block,rate):
    # Measure onset periodicity at 200 Hz. Reduce FFT cost on long tracks.
    stride = max(1,rate//6000)
    mono = block.mean(axis=1)
    x = mono[:len(mono)//stride*stride].reshape(-1,stride).mean(axis=1)
    size,step = rate//(20*stride),rate//(200*stride)
    frames = np.lib.stride_tricks.sliding_window_view(x,size)[::step]
    spectrum = np.log1p(100*np.abs(rfft(frames*np.hanning(size).astype('float32'))))
    onset = np.maximum(spectrum[2:]-spectrum[:-2],0).mean(axis=1)
    onset -= onset.mean()
    ac = correlate(onset,onset,mode='full')[len(onset)-1:len(onset)+241]
    peaks,_ = find_peaks(ac/max(1e-9,float(ac[0])),height=.10,distance=4)
    return [(60*rate/(stride*step*i),float(ac[i]/ac[0])) for i in peaks if i>=40]


def continuity(data,rate,votes,audible,pulse_target=None):
    """Require two consecutive outlying windows against a clear majority."""
    def sustained(bad):
        return [(i-1)*10 for i in range(1,len(bad)) if bad[i-1] and bad[i] and
                (i==1 or not bad[i-2])]
    n = len(data)//(10*rate)
    result = dict(pulse_drift=[],tuning_drift=[])
    if n<6:
        return result
    votes = np.where(audible[::2],np.asarray(votes)[::2],0)[:10*n].reshape(n,10)
    tuning = votes.mean(axis=1)
    sure = np.abs(tuning)>.48
    if sure.sum()>=max(5,n*.55):
        phase = np.angle(tuning)/(2*np.pi)
        distance = np.abs((phase[:,None]-phase+.5)%1-.5)
        support = ((distance<.14)&sure).sum(axis=1)
        center = int(np.argmax(np.where(sure,support,0)))
        if support[center]>=max(3,sure.sum()*.60):
            result['tuning_drift'] = sustained(sure & (distance[center]>.29))
    pulses = [_local_pulse(data[i*10*rate:(i+1)*10*rate],rate) for i in range(n)]
    if pulse_target:
        # A diffuse groove can have no strong peaks at all. Compare only explicitly
        # rhythmic requests, excluding intro and outro. Tolerate half/double time.
        scores = [max((score for bpm,score in row
                       if abs((np.log2(bpm/pulse_target)+.5)%1-.5)<.08),default=0.)
                  for row in pulses[1:-1]]
        weak = np.asarray(scores)<.30
        result['pulse_support_pct'] = round(float(100*(1-weak.mean())),1)
        result['weak_pulse'] = bool(weak.mean()>.55 or
                                    np.any(np.convolve(weak.astype(int),np.ones(4),'valid')==4))
    pulses = [[peak for peak in row if peak[1]>=.32] for row in pulses]
    strong = [max(p,key=lambda pair:pair[1])[0] for p in pulses if p]
    if len(strong)>=max(5,n*.55):
        # Half and double time have the same phase in log2 tempo. Accept a
        # supporting peak as well as the loudest one (e.g. double-time fills).
        phase = np.log2(strong)
        support = (np.abs((phase[:,None]-phase+.5)%1-.5)<.065).sum(axis=1)
        if support.max()>=max(3,len(strong)*.60):
            base = strong[int(support.argmax())]
            result['pulse_drift'] = sustained([
                bool(p) and all(abs((np.log2(bpm/base)+.5)%1-.5)>.115 for bpm,_ in p)
                for p in pulses])
    return result


def analyze(data, rate, loop_info, *, bright_attacks=False, melodic_changes=False, steady=False,
            check_continuity=False,pulse_target=None,movement_ends=None):
    """Report symptoms, never grade composition or EQ a track to a fixed target."""
    energy = energy_blocks(data, rate)
    active = np.flatnonzero(energy > max(.001, energy.max()*.02))
    tail = (len(energy)-1-int(active[-1]))/10 if len(active) else len(energy)/10
    # Welch power in 1 Hz bins. Accumulate in small chunks for long tracks.
    window = np.hanning(rate).astype('float32')
    frames = np.lib.stride_tricks.sliding_window_view(data,rate,axis=0)[::rate//2]
    power = np.zeros(rate//2+1)
    edges = [20,125,250,500,1000,2000,4000,8000,16000,20000]
    levels = []
    peaks = []
    narrow_hz, narrow_share, votes, spectra = [], [], [], []
    for i in range(0,len(frames),10):
        block = rfft(frames[i:i+10]*window)
        spectrum = (abs(block)**2).sum(axis=1)
        if check_continuity:
            votes.extend(_tuning_votes(spectrum))
            spectra.append(spectrum[:,:3505]/np.maximum(spectrum[:,20:20000].sum(1,keepdims=True),1e-12))
        power += spectrum.sum(axis=0)
        peaks.extend(66+spectrum[:,66:1481].argmax(axis=1))
        levels.append(np.add.reduceat(spectrum[:,:edges[-1]],edges[:-1],axis=1))
        hz = 200 + spectrum[:,200:2500].argmax(axis=1)
        narrow = np.take_along_axis(spectrum, hz[:,None]+np.arange(-4,5), axis=1)
        narrow_hz.extend(hz)
        narrow_share.extend(narrow.sum(axis=1) / np.maximum(levels[-1].sum(axis=1),1e-12))
    total = max(power[20:20000].sum(),1e-12)
    low = round(float(100*power[20:250].sum()/total),1)
    mid = round(float(100*power[500:4000].sum()/total),1)
    high = round(float(100*power[4000:20000].sum()/total),3)
    air = round(float(100*power[8000:20000].sum()/total),3)
    warnings = []
    # Evaluate active seconds so quiet intros and fades cannot trigger a warning.
    bands = np.concatenate(levels)
    if movement_ends:
        loop_info = dict(loop_info,**movement_contrast(bands,movement_ends))
    energy = bands.sum(axis=1)
    upper = bands[:,edges.index(4000):].sum(axis=1)
    air_band = bands[:,edges.index(8000):].sum(axis=1)
    audible = energy > max(1e-12, energy.max()*.001)
    if check_continuity:
        loop_info = dict(loop_info,**continuity(data,rate,votes,audible,pulse_target))
        ridges = persistent_bands(power,np.vstack(spectra),audible)
        locked = sum(p['share'] for p in ridges)>=18 or any(p['share']>=12 for p in ridges)
        loop_info.update(persistent_bands=ridges,tone_lock=locked,
                         phrase_repeat_pct=phrase_repetition(data,rate))
    seconds, frequency = dominant_tone(narrow_hz, narrow_share, audible)
    stereo = None
    if data.shape[1] == 2:
        # Accumulate a 2x2 matrix without allocating two full float64 tracks.
        gram = np.einsum('ij,ik->jk', data, data, dtype=np.float64)
        denom = np.sqrt(gram[0,0]*gram[1,1])
        if denom > 1e-12:
            stereo = round(float(gram[0,1]/denom), 3)
    phase_issue = stereo is not None and stereo < -.1
    stuck = not steady and seconds >= 27
    if phase_issue:
        warnings.append('좌우 신호가 반대로 움직여 모노 재생 시 일부 소리가 약해질 수 있습니다.')
    if stuck:
        warnings.append(f'30초 중 {seconds}초에서 약 {frequency} Hz 부근의 소리가 두드러집니다.')
    thin = ((upper < energy*.0035) & (air_band < energy*.0002)) | (air_band < energy*.0001)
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
        warnings.append('특정 음높이가 곡 전반에 걸쳐 강하게 반복됩니다.')
    change = section_change(bands)
    static_tone = bool(melodic_changes and change is not None and change < 4)
    if static_tone:
        warnings.append('10초 단위로 비교했을 때 음색 변화가 작습니다.')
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
                stereo_correlation=stereo, phase_issue=phase_issue, stuck_tone=stuck,
                dominant_seconds=seconds, dominant_hz=frequency,
                top_three_pitch_pct=top_three_pct, concentrated_pitches=concentrated,
                section_change_pct=change, static_tone=static_tone,
                quiet_tail=tail, warnings=warnings, whistle=whistle, **loop_info)
