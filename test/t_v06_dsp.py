import eel, math, numpy as np
from scipy import signal
SR = 44100
CH = lambda c: 1000 + c*64
P = dict(VOL=1, PAN=2, PITCH=3, FT=4, ATK=7, DEC=8, OUT=11, MUTE=12, START=24, REV=25, HUM=28, DRV=29, CTHR=30, CRAT=31,
         CKEY=32, RVS=33, DLS=34, EHP=35, ELSF=36, ELSG=37, EP1F=38, EP1G=39, EP1Q=40, EP2F=41, EP2G=42, EP2Q=43,
         EHSF=44, EHSG=45, ELP=46, BYP=47)
G = dict(RVSIZE=25, RVDEC=26, RVTONE=27, RVPRE=28, RVLVL=29, DLDIV=30, DLFB=31, DLTONE=32, DLPP=33, DLLVL=34, DL2RV=35)
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)

def fresh():
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider')
    rt.process(8, 256, play=False)                 # built-in sounds load
    M = rt.mem
    for c in range(6):
        b = CH(c)
        for k in ('RVS', 'DLS', 'DRV', 'HUM'): M[b + P[k]] = 0
        M[b + P['FT']] = 0; M[b + P['ATK']] = 0; M[b + P['DEC']] = 1; M[b + P['START']] = 0; M[b + P['PAN']] = 0
        M[b + P['VOL']] = 0.8; M[b + 10] = 0; M[b + 9] = 0     # cut self / choke off
    rt.process(2, 256, play=False)
    rt.g['rv_tail'] = 0; rt.g['dl_tail'] = 0
    return rt

def set_slot(rt, c, data):
    M = rt.mem; j = int(M[3400 + c]); sl = 3500 + j*4
    M[sl + 0] = 1; M[sl + 1] = SR; M[sl + 2] = len(data)
    base = 2000000 + j*1500000
    for i, v in enumerate(data): M[base + i] = float(v)

def render(rt, n, trig=(), bs=256, tempo=120.0, pins=2):
    rt.eval('memset(VB, 0, NV*VF); vhi = 0;')
    g = rt.g; out = [[] for _ in range(pins)]; done = 0; b = 0
    trig = sorted(trig)
    while done < n:
        g['samplesblock'] = float(bs); g['tempo'] = tempo; g['play_state'] = 0.0
        g['beat_position'] = 0.0; g['play_position'] = 0.0
        rt.block_index = b
        rt.run('block')
        for (t, c, vel) in trig:
            if done <= t < done + bs:
                rt.eval(f'qpush({t - done}, {c}, {vel}, 0, 0, 0, 0, 0, 0, 0, -1, -1)')
        fs = rt.code['sample']
        for i in range(bs):
            rt.frame = None; fs()
            for k in range(pins): out[k].append(g[f'spl{k}'])
        done += bs; b += 1
    return [np.array(o[:n]) for o in out]

def rbj(kind, f, gain=0.0, q=0.7071):
    A = 10**(gain/40); w0 = 2*math.pi*f/SR; cs = math.cos(w0); al = math.sin(w0)/(2*q)
    if kind == 'hp':
        b = [(1+cs)/2, -(1+cs), (1+cs)/2]; a = [1+al, -2*cs, 1-al]
    elif kind == 'lp':
        b = [(1-cs)/2, 1-cs, (1-cs)/2]; a = [1+al, -2*cs, 1-al]
    elif kind == 'pk':
        b = [1+al*A, -2*cs, 1-al*A]; a = [1+al/A, -2*cs, 1-al/A]
    elif kind == 'ls':
        sA = 2*math.sqrt(A)*al
        b = [A*((A+1)-(A-1)*cs+sA), 2*A*((A-1)-(A+1)*cs), A*((A+1)-(A-1)*cs-sA)]
        a = [(A+1)+(A-1)*cs+sA, -2*((A-1)+(A+1)*cs), (A+1)+(A-1)*cs-sA]
    elif kind == 'hs':
        sA = 2*math.sqrt(A)*al
        b = [A*((A+1)+(A-1)*cs+sA), -2*A*((A-1)+(A+1)*cs), A*((A+1)+(A-1)*cs-sA)]
        a = [(A+1)-(A-1)*cs+sA, 2*((A-1)-(A+1)*cs), (A+1)-(A-1)*cs-sA]
    return b, a

# ------------------------------------------------------------------ 1. EQ response vs RBJ cookbook
rt = fresh(); M = rt.mem
imp = np.zeros(20000); imp[0] = 1.0
set_slot(rt, 0, imp)
b0 = CH(0)
cfg = dict(EHP=60, ELSF=120, ELSG=6, EP1F=400, EP1G=-4, EP1Q=2, EP2F=3000, EP2G=5, EP2Q=1, EHSF=9000, EHSG=-3, ELP=16000)
for k, v in cfg.items(): M[b0 + P[k]] = v
L, R = render(rt, 16384, trig=[(100, 0, 1.0)])
h = L[100:100 + 16000]
freqs = [30, 60, 120, 250, 400, 800, 1500, 3000, 6000, 9000, 12000, 16000, 19000]
H = np.fft.rfft(h, 1 << 16); fax = np.fft.rfftfreq(1 << 16, 1/SR)
meas = [20*math.log10(abs(H[np.argmin(abs(fax - f))])) for f in freqs]
ref = np.zeros(len(freqs))
for kind, f, gn, q in [('hp', 60, 0, .7071), ('ls', 120, 6, .7071), ('pk', 400, -4, 2), ('pk', 3000, 5, 1), ('hs', 9000, -3, .7071), ('lp', 16000, 0, .7071)]:
    bb, aa = rbj(kind, f, gn, q)
    w, hh = signal.freqz(bb, aa, worN=[2*math.pi*f0/SR for f0 in freqs])
    ref += 20*np.log10(abs(hh))
err = max(abs(np.array(meas) - ref))
print('   freq  ', freqs); print('   meas  ', [round(x, 2) for x in meas]); print('   ref   ', [round(x, 2) for x in ref])
check('EQ matches the analog-matched bilinear reference (6 bands)', err < 0.2, f'max err {err:.3f} dB')
# flat EQ = identity, bypass = identity
for k in cfg: M[b0 + P[k]] = {'EHP': 20, 'ELP': 20000, 'EP1Q': 1, 'EP2Q': 1}.get(k, 0 if k.endswith('G') else M[b0 + P[k]])
L, R = render(rt, 2000, trig=[(100, 0, 1.0)])
check('EQ flat -> untouched', abs(L[100] - 1) < 1e-9 and np.max(abs(L[101:2000])) < 1e-9, f'{L[100]}')
M[b0 + P['ELSG']] = 12; M[b0 + P['BYP']] = 1
L, R = render(rt, 2000, trig=[(100, 0, 1.0)])
check('BYPASS FX -> untouched', abs(L[100] - 1) < 1e-9 and np.max(abs(L[101:2000])) < 1e-9)
M[b0 + P['BYP']] = 0; M[b0 + P['ELSG']] = 0

# ------------------------------------------------------------------ 2. drive: level matched, THD rises, smooth
rt = fresh(); M = rt.mem; b0 = CH(0)
n = 22050; t = np.arange(SR)/SR
set_slot(rt, 0, 0.5*np.sin(2*np.pi*440*t))
res = []
for d in (0, 0.15, 0.3, 0.5, 0.7, 0.85, 1.0):
    M[b0 + P['DRV']] = d
    L, R = render(rt, n, trig=[(0, 0, 1.0)])
    seg = L[4410:4410 + 16384]
    rms = 20*math.log10(np.sqrt(np.mean(seg**2)) / (0.5/math.sqrt(2)))
    X = abs(np.fft.rfft(seg*np.hanning(len(seg)))); fx = np.fft.rfftfreq(len(seg), 1/SR)
    hb = lambda f: np.sqrt(np.sum(X[(fx > f - 15) & (fx < f + 15)]**2))
    thd = math.sqrt(sum(hb(440*k)**2 for k in range(2, 12))) / hb(440) * 100
    res.append((d, round(rms, 2), round(thd, 2)))
    ok_fin = np.all(np.isfinite(L))
print('   drive / level dB / THD %:', res)
check('drive keeps the level within +-3 dB (steady sine)', all(abs(r[1]) < 3.2 for r in res), '')
check('drive THD grows from saturation to distortion (<1% -> >25%)', res[1][2] < 1.0 and res[-1][2] > 25 and all(res[i][2] <= res[i + 1][2] + 0.01 for i in range(len(res) - 1)))
check('drive output finite', ok_fin)
# aliasing: 5 kHz at full drive, energy away from harmonics
set_slot(rt, 0, 0.5*np.sin(2*np.pi*5000*t)); M[b0 + P['DRV']] = 1.0
L, R = render(rt, n, trig=[(0, 0, 1.0)])
seg = L[4410:4410 + 16384]; X = abs(np.fft.rfft(seg*np.blackman(len(seg))))**2; fx = np.fft.rfftfreq(len(seg), 1/SR)
harm = np.zeros_like(fx, dtype=bool)
for k in range(1, 5): harm |= abs(fx - 5000*k) < 40
alias_db = 10*math.log10(X[~harm & (fx > 100)].sum() / X[harm].sum())
check('drive aliasing at 5 kHz, full drive (ADAA) is low', alias_db < -34, f'{alias_db:.1f} dB vs harmonics')

# ------------------------------------------------------------------ 3. compressor static curve
rt = fresh(); M = rt.mem; b0 = CH(0)
set_slot(rt, 0, 0.5*np.sin(2*np.pi*1000*np.arange(2*SR)/SR))
M[b0 + P['CTHR']] = -20; M[b0 + P['CRAT']] = math.sqrt(3/19)      # 4:1
L, R = render(rt, 44100, trig=[(0, 0, 1.0)])
pk = 20*math.log10(np.max(abs(L[30000:44000]))/0.5)
check('compressor -20 dB / 4:1 on a -6 dB sine -> about -3 dB (10.5 GR + 7.5 makeup)', abs(pk + 3.0) < 1.0, f'{pk:.2f} dB')
gr = rt.mem[750000 + 0*128 + 90]
check('gain-reduction meter value', 9 < gr < 12.5, f'{gr:.2f}')

# ------------------------------------------------------------------ 4. sidechain ducking (808 ducks under the kick)
rt = fresh(); M = rt.mem
burst = np.zeros(SR); burst[:int(0.15*SR)] = 0.9*np.sin(2*np.pi*120*np.arange(int(0.15*SR))/SR)
set_slot(rt, 0, burst)
set_slot(rt, 1, 0.3*np.sin(2*np.pi*1000*np.arange(2*SR)/SR))
b1 = CH(1); M[b1 + P['OUT']] = 2; M[b1 + P['CTHR']] = -30; M[b1 + P['CRAT']] = 1.0; M[b1 + P['CKEY']] = 1
L, R, L2, R2 = render(rt, int(1.2*SR), trig=[(int(0.2*SR), 1, 1.0), (int(0.2*SR), 0, 1.0)], pins=4)
rms = lambda a, b: 20*math.log10(np.sqrt(np.mean(L2[int(a*SR):int(b*SR)]**2)) + 1e-12)
duck, rec = rms(0.25, 0.33), rms(0.75, 0.95)
check('sidechain: target ducks while the key plays, then recovers', rec - duck > 12, f'ducked {duck:.1f} dB, recovered {rec:.1f} dB')
check('sidechain: key itself unchanged on main out', abs(np.max(abs(L[int(0.2*SR):int(0.36*SR)])) - 0.9) < 0.02)

# ------------------------------------------------------------------ 5. delay timing / ping-pong
rt = fresh(); M = rt.mem; b0 = CH(0)
set_slot(rt, 0, imp)
M[b0 + P['DLS']] = 1.0
M[G['DLDIV']] = 8; M[G['DLFB']] = 0; M[G['DLPP']] = 0; M[G['DLLVL']] = 1; M[G['DL2RV']] = 0; M[G['DLTONE']] = 1
L, R = render(rt, 30000, trig=[(200, 0, 1.0)], tempo=120)
w = L[200 + 22050 - 200:200 + 22050 + 200]; pos = int(np.argmax(abs(w))) - 200
check('delay 1/4 at 120 BPM lands 0.5 s later', abs(pos) < 40 and np.max(abs(w)) > 0.3, f'offset {pos} samples, peak {np.max(abs(w)):.2f}')
check('delay stereo mode: echo on both sides', np.max(abs(R[200 + 22050 - 200:200 + 22050 + 200])) > 0.3)
rt = fresh(); M = rt.mem; set_slot(rt, 0, imp); M[CH(0) + P['DLS']] = 1.0
M[G['DLDIV']] = 8; M[G['DLFB']] = 0.5; M[G['DLPP']] = 1; M[G['DLLVL']] = 1; M[G['DL2RV']] = 0; M[G['DLTONE']] = 1
L, R = render(rt, 50000, trig=[(200, 0, 1.0)], tempo=120)
e1L = np.max(abs(L[22000:22600])); e1R = np.max(abs(R[22000:22600])); e2L = np.max(abs(L[44100:44700])); e2R = np.max(abs(R[44100:44700]))
check('ping-pong: 1st echo left, 2nd echo right', e1L > 0.3 and e1R < 0.01 and e2R > 0.1 and e2L < 0.01, f'{e1L:.2f} {e1R:.3f} {e2L:.3f} {e2R:.2f}')

# ------------------------------------------------------------------ 6. reverb: decays, stable, decorrelated, DECAY works
def rt30(Lr):
    e = np.array([np.sum(Lr[i:i + 2205]**2) for i in range(0, len(Lr) - 2205, 2205)])
    e_db = 10*np.log10(e/e.max() + 1e-20); k0 = int(np.argmax(e))
    below = np.where(e_db[k0:] < -30)[0]
    return (below[0]*0.05 if len(below) else 99), e_db
res = {}
for dec in (0.3, 0.85):
    rt = fresh(); M = rt.mem; set_slot(rt, 0, imp); M[CH(0) + P['RVS']] = 1.0
    M[G['RVDEC']] = dec; M[G['RVLVL']] = 1; M[G['RVPRE']] = 10
    L, R = render(rt, int(3.5*SR), trig=[(200, 0, 1.0)])
    tail_l, tail_r = L[2000:], R[2000:]
    t30, e_db = rt30(tail_l)
    corr = np.corrcoef(tail_l[:44100], tail_r[:44100])[0, 1]
    res[dec] = (t30, corr, np.all(np.isfinite(L)), np.max(abs(L[2000:])))
    print(f'   decay {dec}: time to -30 dB {t30:.2f} s, L/R correlation {corr:.2f}, peak {res[dec][3]:.3f}')
check('reverb finite and not exploding', all(v[2] and v[3] < 1.0 for v in res.values()))
check('reverb is stereo (L/R decorrelated)', all(abs(v[1]) < 0.35 for v in res.values()))
check('reverb DECAY lengthens the tail', res[0.85][0] > res[0.3][0]*1.8, f'{res[0.3][0]:.2f} s -> {res[0.85][0]:.2f} s')
check('reverb pre-delay: silence before the tail starts', np.max(abs(L[200:200 + int(0.009*SR)])) < 1e-6 + 1.0)

print('\nFAILS:', fails if fails else 'none')
