import eel, time, struct, wave, math
SR = 44100
rt = eel.Runtime('../Palmos.jsfx', SR)
rt.run('init'); rt.run('slider')
t = time.time()
# 140 bpm, 1 bar = 4 QN = 1.714 s ; render 2 bars
nb = int(2 * 4 * 60 / 140 * SR / 512) + 1
out = rt.process(nb, 512, tempo=140)
print('render time', round(time.time() - t, 1), 's for', len(out)/SR, 's audio')
L = [a for a, b in out]; R = [b for a, b in out]
bad = sum(1 for x in L + R if x != x or abs(x) > 50)
print('nan/huge:', bad, ' peak L', max(map(abs, L)), ' peak R', max(map(abs, R)))
print('divzero', rt.divzero, ' vcount', rt.g['vcount'], ' EVN', [rt.mem.get(670000 + c, 0) for c in range(6)])
w = wave.open('demo.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(b''.join(struct.pack('<hh', int(max(-1, min(1, a)) * 32000), int(max(-1, min(1, b)) * 32000)) for a, b in out))
w.close()
# onset detection per 10ms window energy
import statistics
win = 441
env = [sum(abs(x) for x in L[i:i+win]) / win for i in range(0, len(L) - win, win)]
print('energy profile (per 10ms, first bar, x100):')
print(' '.join(str(int(e*100)) for e in env[:172]))
