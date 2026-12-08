import eel, math
SR = 44100
rt = eel.Runtime('../Palmos.jsfx', SR)
rt.run('init'); rt.run('slider'); rt.process(8, 256, play=False)
M = rt.mem; P = lambda c, i: 1000 + c*64 + i
stp = lambda c, s: 4000 + (c*128 + s)*12
cel = lambda c, s, k: 60000 + ((c*128 + s)*16 + k)*5
# hat: LP max reso, glide roll with cutoff sweep -6..+2 oct and pitch -12..+24
M[P(3, 4)] = 1; M[P(3, 6)] = 1.0; M[P(3, 5)] = 0.6
st = stp(3, 12); M[st + 6] = 1
for k, (pt, ct) in enumerate([(-12, -6), (0, -3), (12, 0), (24, 2)]):
    M[cel(3, 12, k) + 2] = pt; M[cel(3, 12, k) + 3] = ct
# 808: HP filter, reverse, attack, short decay
M[P(5, 4)] = 2; M[P(5, 5)] = 0.3; M[P(5, 25)] = 1; M[P(5, 7)] = 0.5; M[P(5, 8)] = 0.4
# open hat BP, output 2, start offset
M[P(4, 4)] = 3; M[P(4, 11)] = 2; M[P(4, 24)] = 0.3
# kick pitched far up and down
M[cel(0, 0, 0) + 2] = 36; M[cel(0, 10, 0) + 2] = -36
rt.g['dirty'] = 1
out = []
qn = 0.0
for b in range(int(2*4*60/140*SR/256)):
    rt.block_index = b
    g = rt.g; g['samplesblock'] = 256.0; g['tempo'] = 140.0; g['play_state'] = 1.0; g['beat_position'] = qn
    rt.run('block')
    for i in range(256):
        rt.frame = None; rt.code['sample']()
        out.append((g['spl0'], g['spl1'], g['spl2'], g['spl3']))
    qn += 256*140/60/SR
vals = [x for fr in out for x in fr]
print('nan:', sum(1 for x in vals if x != x), ' max |x| main:', round(max(abs(a) for a, b, c, d in out), 3), ' out2:', round(max(abs(c) for a, b, c, d in out), 3))
print('voices peak used:', rt.g['vhi'], 'triggered:', rt.g['vcount'] - 1, 'divzero', rt.divzero)
# glide moved pitch: a hat voice's rate should rise over the roll; check V_HZ of any live hat voice is finite
hz = [M.get(700000 + v*32 + 24, 0) for v in range(64)]
print('finite voice hz:', all(math.isfinite(h) for h in hz))
