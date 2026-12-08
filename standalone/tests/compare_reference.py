# Compares the ysfx render (work/ysfx_render_4bars.wav, from build_and_run.sh) with the reference
# EEL2 interpreter in ../../test: same attack times and the same loudness in bar 1.
import sys, os, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'test'))
import eel

SR, BPM = 48000, 140.0
bar = 4*60/BPM
def onsets(m, hop=48):
    e = np.array([m[i:i+hop].max() for i in range(0, len(m) - hop, hop)]); o = []
    for i in range(10, len(e)):
        if e[i] > 0.03 and e[i] > 2.0*e[i-10:i].max() and (not o or i - o[-1] > 40): o.append(i)
    return np.array(o)*hop/SR

rt = eel.Runtime(os.path.join(HERE, '..', '..', 'Palmos.jsfx'), SR); rt.run('init'); rt.run('slider')
rt.process(20, 512, play=False)
ref = np.array(rt.process(int(1.05*bar*SR/512) + 1, 512, tempo=BPM, play=True))
w = wave.open(os.path.join(HERE, 'work', 'ysfx_render_4bars.wav'))
b = np.frombuffer(w.readframes(w.getnframes()), dtype=np.uint8).reshape(-1, 3)
v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)); v[v >= 1 << 23] -= 1 << 24
y = v.reshape(-1, 2).astype(float)/8388607
tr = onsets(np.abs(ref).max(1)); ty = onsets(np.abs(y).max(1))
tr, ty = tr[tr < bar], ty[ty < bar]
match = all(np.min(np.abs(tr - t)) < 0.002 for t in ty)
rr = np.sqrt(np.mean(ref[:int(bar*SR)]**2)); ry = np.sqrt(np.mean(y[:int(bar*SR)]**2))
print('reference attacks', np.round(tr, 4)); print('ysfx attacks     ', np.round(ty, 4))
print('rms bar 1: reference %.4f  ysfx %.4f' % (rr, ry))
ok = match and abs(rr - ry) < 0.02*rr
print('PASS' if ok else 'FAIL', 'ysfx plays like the reference interpreter')
