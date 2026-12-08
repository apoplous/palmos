import eel, math, wave, struct
import numpy as np
SR = 44100
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider')
M = rt.mem
names = {}
out = []
for bid in range(1, 21):
    rt.eval(f'synth(0, {bid});')
    n = int(M[3500 + 2])
    x = np.array([M.get(2000000 + i, 0.0) for i in range(n)])
    rt.eval(f'builtin_name(#tn, {bid});')
    nm = rt.gets(rt.named_id('#tn')) if hasattr(rt, 'named_id') else str(bid)
    pk = np.max(np.abs(x)); rms = np.sqrt(np.mean(x[:min(n, 4410)]**2))
    ok = n > 100 and np.all(np.isfinite(x)) and 0.25 < pk <= 0.46
    check(f'sound {bid:2d} {nm:12s} len {n/SR:.2f}s peak {pk:.2f} rms(100ms) {rms:.3f}', ok)
    if bid in (6, 16, 17):
        seg = x[int(0.5*SR):int(1.2*SR)]
        f = np.fft.rfft(seg*np.hanning(len(seg)), 1 << 18); fr = np.fft.rfftfreq(1 << 18, 1/SR)
        lo = fr < 200
        f0 = fr[lo][np.argmax(abs(f[lo]))]
        check(f'  808 variant {bid} fundamental {f0:.1f} Hz (C2 = 65.4)', abs(f0 - 65.41) < 1.5)
    out.append(x); out.append(np.zeros(int(0.25*SR)))
    role = M[762000 + bid]
    check(f'  role of {bid} = {int(role)}', role in (1, 2, 3, 4, 5, 6, 7))
y = np.concatenate(out)
with wave.open('/tmp/palmos_sounds.wav', 'w') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v*1.8))*32767)) for v in y))
# menu maps every built-in exactly once
bm = sorted(int(M[762040 + i]) for i in range(20))
check('menu order covers ids 1..20 once', bm == list(range(1, 21)))
# set_builtin keeps a custom name, renames an automatic one
rt.eval('set_builtin(0, 7);'); n0 = rt.gets(200)
rt.eval('strcpy(201, "My Snare"); set_builtin(1, 9);'); n1 = rt.gets(201)
check('auto name follows the sound', n0 == 'Kick Punch', n0)
check('custom name is kept', n1 == 'My Snare', n1)
check('808 Growl gets SNAP + root C', (rt.eval('set_builtin(2, 17); chp(2)[50] * 10 + chp(2)[49];') or 0) == 10)
print('FAILS:', fails)
