import eel
SR = 44100; BS = 256
stp = lambda c, s: 4000 + (c*128 + s)*12
cel = lambda c, s, k: 60000 + ((c*128 + s)*16 + k)*5
P = lambda c, i: 1000 + c*64 + i
def fresh():
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.process(8, BS, play=False)
    return rt
# ---------- 1. sampler slide: 808 has hits on 0, 10, 14(slide) -> only 2 voices are started for the 808
rt = fresh(); M = rt.mem
for c in range(5): M[P(c, 12)] = 1           # mute all but 808
rt.g['dirty'] = 1
v0 = rt.g['vcount']
rt.process(int(4*60/140*SR/BS) - 2, BS, tempo=140)
print('1 sampler slide   -> 808 voices started in one bar:', rt.g['vcount'] - v0, '(expected 2: step 14 glides)')
v = [k for k in range(64) if M.get(700000 + k*36, 0)]
print('  live voice rate ratio vs base:', [round(M[700000 + k*36 + 4] / (1.0), 4) for k in v][:3])
# ---------- 2. MIDI slide, NOTES mode -> legato: note-on of step 14 before note-off of step 10
rt = fresh(); M = rt.mem
M[P(5, 0)] = 1; M[P(5, 15)] = 6
for c in range(5): M[P(c, 12)] = 1
M[stp(5, 10) + 4] = 4.0   # long gate so the note is still held at step 14
rt.g['dirty'] = 1
rt.process(int(4*60/140*SR/BS) + 2, BS, tempo=140)
ev = [(b*BS + off, m1 & 0xF0, m2) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 15) == 5]
order = [(t, 'on' if k == 0x90 else 'off', n) for t, k, n in ev if k in (0x80, 0x90)]
print('2 MIDI legato     ->', order[:6])
# ---------- 3. MIDI slide, PITCH BEND mode -> no new note-on at step 14, bend ramps up
rt = fresh(); M = rt.mem
M[P(5, 0)] = 1; M[P(5, 15)] = 6; M[P(5, 18)] = 1
for c in range(5): M[P(c, 12)] = 1
M[stp(5, 10) + 4] = 4.0
rt.g['dirty'] = 1
rt.process(int(4*60/140*SR/BS) + 2, BS, tempo=140)
ev = [(b*BS + off, m1 & 0xF0, m2, m3) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 15) == 5]
ons = [t for t, k, a, b in ev if k == 0x90]
pbs = [(t, a + b*128) for t, k, a, b in ev if k == 0xE0]
s14 = 14*0.25*60/140*SR
print('3 PB slide        -> note-ons at', ons, ' bends after step 14:', [v for t, v in pbs if t >= s14 - 1][:4], '...', [v for t, v in pbs if t >= s14 - 1][-1:], '(target', 8192 + int(3/12*8192), ')')
# ---------- 4. graph editor: select 808, pitch lane, drag a line + toggle slide
rt = fresh(); M = rt.mem; g = rt.g
M[6] = 5; M[7] = 0; M[18] = 1
rt.gfx_frame(); rt.gfx_frame()
gx, sw = g['rk_gx'], g['rk_sw']
gry = g['gry']; GRH = g['GRH']; gy = gry + 6; gh = GRH - 12 - 14
rt.gfx_frame(gx + sw*0.5, gy + gh*0.25, 1, 0)     # top-ish -> positive pitch
rt.gfx_frame(gx + sw*3.5, gy + gh*0.25, 1, 0)
rt.gfx_frame(gx + sw*3.5, gy + gh*0.25, 0, 0)
print('4 graph draw      -> 808 pitches s1-5:', [M[cel(5, s, 0) + 2] for s in range(5)])
rt.gfx_frame(gx + sw*10.5, gy + gh + 7, 1, 0); rt.gfx_frame(gx + sw*10.5, gy + gh + 7, 0, 0)
print('  slide toggle s11 ->', M[stp(5, 10) + 8], ' (s15 demo slide:', M[stp(5, 14) + 8], ')')
rt.gfx_frame(gx + sw*0.5, gy + gh*0.5, 0, 120)
print('  wheel on s1      ->', M[cel(5, 0, 0) + 2])
# lane VEL on a roll: graph moves all hits by the same amount
M[18] = 0; M[6] = 3
v_before = [round(M[cel(3, 12, k) + 1], 3) for k in range(4)]
rt.gfx_frame(); rt.gfx_frame(gx + sw*12.5, gy + 30, 0, 120); rt.gfx_frame(gx + sw*12.5, gy + 30, 0, 120)
print('  graph vel +2 on roll ->', v_before, '->', [round(M[cel(3, 12, k) + 1], 3) for k in range(4)])
# ---------- 5. keys: Ctrl+C / Ctrl+V / Del / arrows / Shift+arrow
rt = fresh(); M = rt.mem; g = rt.g
M[6] = 3; M[7] = 12
rt.keyq = [3]; rt.gfx_frame()                           # copy hat step 13 (roll of 4)
rt.keyq = [1919379572]; rt.gfx_frame()                   # right -> step 14
rt.keyq = [1919379572]; rt.gfx_frame()                   # right -> step 15 (14 has 2 hits, span 1)
print('5 arrows          -> selected step', M[7] + 1)
rt.keyq = [22]; rt.gfx_frame()
print('  ctrl+V          -> step 15 hits', M[stp(3, 14) + 1], 'pitches', [M[cel(3, 14, k) + 2] for k in range(4)])
rt.keyq = [6579564]; rt.gfx_frame()
print('  del             -> step 15 on', M[stp(3, 14)], 'hits', M[stp(3, 14) + 1])
before = [int(M[stp(0, s)]) for s in range(16)]
M[6] = 0; rt.keyq = [1919379572]; rt.gfx_frame(5, 5, 8, 0)
print('  shift+right kick ->', before, '->', [int(M[stp(0, s)]) for s in range(16)])
rt.keyq = [30064]; M[6] = 2; rt.gfx_frame()
print('  up              -> channel', M[6])
# ---------- 6. bar menu on ruler: copy bar 1, double bars, paste into bar 2
rt = fresh(); M = rt.mem; g = rt.g
rt.gfx_frame(); rt.gfx_frame()
M[5] = 2; rt.gfx_frame(); rt.gfx_frame()
ry = g['rack_ry']; RUL = g['RUL']; gx = g['rk_gx']; sw = g['rk_sw']
rt.menu_answers = [1]; rt.gfx_frame(gx + sw*2, ry - RUL/2, 2, 0); rt.gfx_frame(gx + sw*2, ry - RUL/2, 0, 0)
rt.menu_answers = [2]; rt.gfx_frame(gx + sw*20, ry - RUL/2, 2, 0); rt.gfx_frame(gx + sw*20, ry - RUL/2, 0, 0)
print('6 bar copy/paste  -> bar2 kick', [int(M[stp(0, s)]) for s in range(16, 32)], 'hat s29 hits', M[stp(3, 28) + 1])
print('  bar menu text   ->', rt.menus[-1])
# ---------- 7. rename: double-click name, type, Enter
rt = fresh(); M = rt.mem; g = rt.g
rt.gfx_frame(); rt.gfx_frame()
ny = g['rack_ry'] + 0*g['ROWS'] + 8; nx = g['PADX'] + 90
rt.gfx_frame(nx, ny, 1, 0); rt.gfx_frame(nx, ny, 0, 0); rt.gfx_frame(nx, ny, 1, 0); rt.gfx_frame(nx, ny, 0, 0)
print('7 rename mode     -> ren_c', g['ren_c'])
rt.keyq = [8, 8, 8, 8] + [ord(ch) for ch in 'BigKick'] + [13]; rt.gfx_frame()
print('  renamed          ->', rt.strings.get(200), '| ren_c', g['ren_c'])
# ---------- 8. mini knobs in the row
kx = g['PADX'] + 60 + (g['NAMEW'] - 60) - 16
vol0 = M[P(0, 1)]
rt.gfx_frame(kx, ny + 6, 0, 0)
ROWH = g['ROWH']; cy = g['rack_ry'] + ROWH/2
rt.gfx_frame(kx, cy, 1, 0); rt.gfx_frame(kx, cy - 40, 1, 0); rt.gfx_frame(kx, cy - 40, 0, 0)
print('8 mini pan knob   -> kick pan', round(M[P(0, 2)], 3), '| hint:', rt.strings.get(rt.named_ids.get('#hint'))[:40])
# ---------- 9. export: menu -> gmem
rt = fresh(); M = rt.mem; g = rt.g
rt.gfx_frame(); rt.gfx_frame()
ex_x = g['rk_gx'] + g['rk_gw'] - 64 - 96 - 76 - 84 + 38; ex_y = 54 + 8 + 10
rt.menu_answers = [2]; rt.gfx_frame(ex_x, ex_y, 1, 0); rt.gfx_frame(ex_x, ex_y, 0, 0)
print('9 export menu     -> export_req', g['export_req'], '| menu:', rt.menus[-1][:60])
rt.process(1, BS, play=False)
G = rt.gmem
n = int(G[3])
evs = [[G.get(2000 + i*8 + j, 0) for j in range(7)] for i in range(n)]
print('  gmem: counter', G[0], 'mode', G[1], 'len', G[2], 'events', n, 'channels', G[4])
from collections import Counter
print('  notes per channel:', dict(Counter(int(e[6]) for e in evs if e[0] == 0)))
print('  name ch3:', ''.join(chr(int(G[100 + 3*40 + j])) for j in range(39) if G.get(100 + 3*40 + j, 0)))
s808 = [e for e in evs if e[6] == 5 and e[0] == 0]
print('  808 notes (start, len, note):', [(round(e[1], 3), round(e[2], 3), int(e[4])) for e in s808])
import json; json.dump({'gmem': {str(k): v for k, v in G.items()}}, open('/tmp/gmem.json', 'w'))
# ---------- 10. UI size 125%
rt.gfx_frame(); bxu = g['gfx_w'] - g['PADX'] - 80 - 72 + 10
rt.gfx_frame(bxu, 35, 1, 0); rt.gfx_frame(bxu, 35, 0, 0)
print('10 UI size        -> G_UISZ', M[16], 'UIS', g['UIS'])
