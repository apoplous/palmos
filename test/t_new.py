import eel
SR = 44100
rt = eel.Runtime('../Palmos.jsfx', SR)
rt.run('init'); rt.run('slider'); rt.process(8, 256, play=False)
M = rt.mem; g = rt.g
stp = lambda c, s: 4000 + (c*128 + s)*12
cel = lambda c, s, k: 60000 + ((c*128 + s)*16 + k)*5
rt.gfx_frame(); rt.gfx_frame()
def click(x, y, cap=1):
    rt.gfx_frame(x, y, cap, 0); rt.gfx_frame(x, y, 0, 0)
# ---- bars: + / - / x2 buttons. BARS block starts at x = 214+104+84+62 = 464
bx = 370
click(bx + 70, 35); print('bars +      ->', M[5])
click(bx + 10, 35); print('bars -      ->', M[5])
rt.process(1, 256, play=False)
click(bx + 101, 35); rt.process(1, 256, play=False)
print('bars x2     ->', M[5], 'nsteps', g['nsteps'], '| kick steps 16,26 copied:', M[stp(0, 16)], M[stp(0, 26)], '| hat s28 hits:', M[stp(3, 28) + 1])
# ---- tempo OWN toggle: seg at x=584
g['tempo'] = 128.0; rt.run('block') if False else None
rt.process(1, 256, tempo=128, play=False)
click(498 + 72, 35)
print('tempo OWN   -> mode', M[12], 'bpm initialised from project:', M[13])
rt.gfx_frame(); rt.img.save('ui3.png')
# ---- lanes: select hat step 13 (index 12)
by = g['gfx_h'] - g['BOTH'] - g['FOOT']; ex = g['PADX'] + 430; ew = g['gfx_w'] - 2*g['PADX'] - 430
ly0 = by + 86 + 16; LH = (g['BOTH'] - (ly0 - by) - 10 - 15)/4
lbx = ex + 190; lbw = ew - 190 - 14
M[6] = 3; M[7] = 12
rt.gfx_frame(); rt.gfx_frame()
n = int(M[stp(3, 12) + 1]); cw = lbw / n
pan_ly = ly0 + 3*(LH + 5)
# alternate shape on pan lane: 7th icon
lx = ex + 14
click(lx + 6*24.5 + 11, pan_ly + 18 + 7)
print('pan ALT     ->', [M[cel(3, 12, k) + 4] for k in range(n)])
# fine drag on velocity cell 1 with Shift: move up 20 px -> +10/127
vy = ly0 + LH/2; vx = lbx + cw*1.5
v0 = M[cel(3, 12, 1) + 1]
rt.gfx_frame(vx, vy, 1 | 8, 0); rt.gfx_frame(vx + 30, vy - 20, 1 | 8, 0); rt.gfx_frame(vx + 30, vy - 20, 0, 0)
print('vel fine    -> %.1f -> %.1f (of 127), cell 2 untouched: %.1f' % (v0*127, M[cel(3, 12, 1) + 1]*127, M[cel(3, 12, 2) + 1]*127))
# wheel on pitch cell 0: +1 st
py = ly0 + (LH + 5) + LH/2; px = lbx + cw*0.5
p0 = M[cel(3, 12, 0) + 2]
rt.gfx_frame(px, py, 0, 120); rt.gfx_frame(px, py, 0, 120)
print('pitch wheel -> %d -> %d' % (p0, M[cel(3, 12, 0) + 2]))
# double-click reset pitch cell 0
click(px, py); click(px, py)
print('dbl reset   ->', M[cel(3, 12, 0) + 2])
# ---- audio with pan lane: alternating L/R on hat roll -> check L/R energy
rt2 = eel.Runtime('../Palmos.jsfx', SR)
rt2.run('init'); rt2.run('slider'); rt2.process(8, 256, play=False)
for c in range(6):
    if c != 3: rt2.mem[1000 + c*64 + 12] = 1     # mute everything but hats
for s in range(16): rt2.mem[stp(3, s)] = 0
st = stp(3, 0); rt2.mem[st] = 1; rt2.mem[st + 1] = 2
rt2.mem[cel(3, 0, 0) + 4] = -1; rt2.mem[cel(3, 0, 1) + 4] = 1
rt2.g['dirty'] = 1
out = rt2.process(20, 256, tempo=120)
half = int(0.125 * 60/120 * SR)  # cell length = 1/32 note
eL = sum(abs(a) for a, b in out[:half]); eR = sum(abs(b) for a, b in out[:half])
eL2 = sum(abs(a) for a, b in out[half:2*half]); eR2 = sum(abs(b) for a, b in out[half:2*half])
print('pan audio   -> hit1 L/R energy %.2f/%.2f   hit2 L/R %.2f/%.2f' % (eL, eR, eL2, eR2))
# ---- own tempo timing in MIDI mode: 100 bpm while project says 140
rt3 = eel.Runtime('../Palmos.jsfx', SR)
rt3.run('init'); rt3.run('slider')
for c in range(6): rt3.mem[1000 + c*64] = 1; rt3.mem[1000 + c*64 + 15] = c + 1
rt3.mem[12] = 1; rt3.mem[13] = 100.0
rt3.g['dirty'] = 1
nb = int(4*60/100*SR/256) + 2
rt3.process(nb, 256, tempo=140)
ons = [((b*256 + off) / SR) for (b, off, m1, m2, m3) in rt3.midi_out if (m1 & 0xF0) == 0x90 and (m1 & 15) == 2]
print('own tempo   -> clap at %.4f s (expected %.4f s at 100 bpm)' % (ons[0], 2*60/100))
