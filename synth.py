"""Sample-free stereo synthesis. A Gemma plan contains numbers and enums only."""
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt
from engine import gemma

SR = 44100
TAU = 2*np.pi
SFX = ('attack','magic','explosion')
LEADS = ('bell','flute','saw','pluck')
PRESETS = {
    'theme': (94,'major','flute',[0,4,5,3], [0,2,4,7,6,4,2,1, 2,3,5,7,9,8,7,4]),
    'battle':(138,'minor','pluck',[0,5,2,6],[0,4,7,4,3,4,7,8, 9,7,4,3,5,4,2,1]),
    'boss':(158,'minor','saw',[0,1,5,4],[0,0,7,6,4,1,0,4, 7,8,7,4,6,4,3,1])
}


def schema(props):
    return dict(type='object', properties=props, required=list(props))


def number(a,b):
    return dict(type='integer',minimum=a,maximum=b)


def sequence(n,m):
    return dict(type='array',items=number(0,m),minItems=n,maxItems=n)


def plan(d):
    k = d['kind']
    rng = np.random.default_rng(d['seed'])
    if k in SFX:
        pitch, end, noise, rings = {'attack':(1450,135,66,2),'magic':(620,1720,10,8),
                                    'explosion':(185,36,89,1)}[k]
        p = dict(start=pitch,end=end,noise=noise,rings=rings,echo=26)
        props = dict(start=number(40,2600),end=number(30,3000),noise=number(0,100),
                     rings=number(0,16),echo=number(0,65))
        instruction = 'Design a single game sound. start/end are sweep Hz, noise and echo are percentages, rings is sparkle count.'
    else:
        bpm, scale, lead, chords, motif = PRESETS[k]
        p = dict(bpm=bpm,scale=scale,lead=lead,chords=chords,motif=motif,root=int(rng.integers(46,54)))
        props = dict(bpm=number(55,200),scale=dict(type='string',enum=['major','minor']),
                     lead=dict(type='string',enum=list(LEADS)),root=number(45,55),
                     chords=sequence(4,6),motif=sequence(16,12))
        instruction = ('Compose an original catchy video game loop. Root is MIDI. Chords are zero-based diatonic degrees. '
                       'Write a singable 16-note motif using scale degrees 0-12 with repeated notes, steps and a contrasting leap.')
    if d['ai']:
        answer = gemma(d['prompt'], instruction+' Return JSON only. Scene: '+k+
                       '. Choose all parameters based on the user request, using musically coherent variation.',schema(props),d['seed'])
        for name, rule in props.items():
            v = answer[name]
            if rule['type']=='integer':
                p[name] = int(np.clip(int(v),rule['minimum'],rule['maximum']))
            elif rule['type']=='array':
                if not v:
                    raise ValueError('Gemma가 빈 악보를 반환했습니다. 다시 생성해 주세요.')
                p[name] = [int(np.clip(int(v[i%len(v)]),0,rule['items']['maximum'])) for i in range(rule['minItems'])]
            elif v in rule['enum']:
                p[name] = v
    if d.get('bpm') and k not in SFX:
        p['bpm'] = d['bpm']
    return p


def noise_band(rng,n,freq,mode='lowpass'):
    return sosfilt(butter(2,freq,btype=mode,fs=SR,output='sos'),rng.standard_normal(n))


def effects(d,p,rng):
    k = d['kind']
    n = round(SR*d['duration'])
    t = np.arange(n)/SR
    x = t/d['duration']
    f = p['end']+(p['start']-p['end'])*np.exp(-x*(15 if k=='explosion' else 5))
    phase = TAU*np.cumsum(f)/SR
    tone = np.sin(phase + 0.45*np.sin(phase*2.01))
    z = p['noise']/100
    if k=='explosion':
        a = noise_band(rng,n,240)*7+noise_band(rng,n,4600)*np.exp(-20*x)
        dry = np.tanh((z*a+tone*0.9)*np.exp(-4*x)*1.8)
    elif k=='attack':
        a = noise_band(rng,n,4800)*np.exp(-((x-0.11)/0.09)**2)
        dry = z*a*2+(1-z*0.7)*tone*np.exp(-9*x)
        dry += np.sin(TAU*85*t)*np.exp(-22*np.maximum(x-0.11,0))*(x>=0.11)
    else:
        dry = (tone*.47+z*noise_band(rng,n,5000))*np.exp(-4*x)
    out = np.column_stack([dry,dry])
    for i in range(p['rings']):
        start = int(n*rng.uniform(0,0.63))
        u = t[:n-start]
        hz = p['start']*2**(rng.choice([0,4,7,12,16,19])/12)
        ring = np.sin(TAU*hz*u)*np.exp(-12*u)*(1-np.exp(-180*u))
        out[start:] += ring[:,None]*rng.uniform(0.08,0.34,2)
    lag = int(SR*min(.136,d['duration']/5))
    for i in (1,2,3):
        out[i*lag:] += (p['echo']/100)**i*out[:-i*lag,::-1]
    out *= (np.minimum(1,600*t)*np.minimum(1,10*(1-x)))[:,None]
    return out


def music(d,p,rng):
    beat = 60/p['bpm']
    bars = d['bars']
    beat_samples = beat*SR
    n = round(bars*4*beat_samples)
    mix = np.zeros((n,2))
    scale = [0,2,4,5,7,9,11] if p['scale']=='major' else [0,2,3,5,7,8,10]
    fast = d['kind']!='theme'
    boss = d['kind']=='boss'

    def put(at, samples, vol, pan=0):
        i = round(at*beat_samples)%n
        stereo = samples[:,None]*vol*np.sqrt([1-pan,1+pan])
        end = min(n-i,len(samples))
        mix[i:i+end] += stereo[:end]
        if end<len(samples):
            mix[:len(samples)-end] += stereo[end:]

    def note(at,degree,octave,length,voice,vol,pan=0):
        midi = p['root']+scale[degree%7]+12*(degree//7+octave)
        f = 440*2**((midi-69)/12)
        t = np.arange(round(length*beat_samples))/SR
        u = t/(length*beat)
        a = TAU*f*t
        env = np.minimum(1,t*110)*np.minimum(1,(1-u)*6)
        if voice=='pad':
            y = (np.sin(a*.997)+np.sin(a*1.003)+0.3*np.sin(2*a))*0.5
            env *= np.minimum(1,t*5)
        elif voice=='bell':
            y = np.sin(a)+.46*np.sin(a*2.01)*np.exp(-5*t)+.19*np.sin(a*4.18)
            env *= np.exp(-3*u)
        elif voice=='flute':
            y = np.sin(a+.14*np.sin(31*t))+.17*np.sin(2*a)
            env *= np.minimum(1,t*28)
        elif voice=='saw':
            y = sum(np.sin(j*a)/j for j in range(1,8))
            env *= .6+.4*np.exp(-4*u)
        else:
            y = np.sin(a)+.4*np.sin(2*a)+.23*np.sin(3*a)
            env *= np.exp(-3.5*u) if voice=='pluck' else np.exp(-u)
        put(at,y*env,vol,pan)

    t = np.arange(int(.45*SR))/SR
    kick = np.sin(TAU*(48*t+3.2*(1-np.exp(-45*t))))*np.exp(-11*t)
    snap = (noise_band(rng,len(t),2500,'highpass')*.48+.45*np.sin(197*TAU*t))*np.exp(-19*t)
    hat = noise_band(rng,len(t),7400,'highpass')*np.exp(-59*t)
    for b in range(bars):
        at = 4*b
        chord = p['chords'][b%4]
        for j,h in enumerate((0,2,4)):
            note(at,chord+h,0,4.3,'pad',.105,(j-1)*.55)
        for j in range(8):
            tick = at+j*.5
            if fast or j%2==0:
                note(tick,chord,-1,.48 if fast else .95,'bass',.22)
            if j in ([0,3,4,6] if boss else [0,4] if fast else [0]):
                put(tick,kick,.42 if fast else .21)
            if fast and j in (2,6):
                put(tick,snap,.32)
            if fast or j%2:
                put(tick,hat,.09 if j%2 else .045,.28)
            note(tick,chord+[0,4,2,4,7,4,2,4][j],0,.8,'pluck',.095,-.37)
        phrase = b%4
        rhythm = ([0, .5, 1.5, 2, 3, 3.5] if fast and phrase!=3
                  else [0,1,1.5,2.5,3] if phrase==1 else [0,1,2,3] if phrase!=3 else [0,1,2])
        for i,pos in enumerate(rhythm):
            degree = p['motif'][(phrase*4+i)%16]
            if b%8>=4 and i%2:
                degree += 2
            if b%4==3 and i==len(rhythm)-1:
                degree = 0 if b==bars-1 else 4
            length = (rhythm+[4])[i+1]-pos
            note(at+pos,degree,1,length*.98,p['lead'],.21,.12)
    for delay,gain in ((.75,.19),(1.5,.09),(.082,.075)):
        mix += np.roll(mix[:,::-1],round(beat_samples*delay),axis=0)*gain
    return mix


def sound(d,path,update):
    update('Gemma · 사운드 설계' if d['ai'] else '합성 설정')
    p = plan(d)
    update('스테레오 합성')
    fn = effects if d['kind'] in SFX else music
    data = fn(d,p,np.random.default_rng(d['seed']))
    data = np.tanh(data*1.35)
    data *= .89/max(np.max(abs(data)),.001)
    with sf.SoundFile(path,'w',samplerate=SR,channels=2,subtype='PCM_16' if d['sound']=='wav' else 'VORBIS') as stream:
        # Bound libvorbis stack use on Windows.
        for i in range(0,len(data),4096):
            stream.write(data[i:i+4096])
    return dict(seconds=round(len(data)/SR,3),plan=p,sample_rate=SR)


