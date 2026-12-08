import eel
SR = 44100; BS = 256
stp = lambda c, s: 4000 + (c*128 + s)*12
cel = lambda c, s, k: 60000 + ((c*128 + s)*16 + k)*5
P = lambda c, i: 1000 + c*64 + i
def fresh():
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.process(8, BS, play=False)
    for _ in range(2): rt.gfx_frame()
    return rt
def click(rt, x, y, cap=1):
    rt.gfx_frame(x, y, cap, 0); rt.gfx_frame(x, y, 0, 0)
def dbl(rt, x, y):
    click(rt, x, y); click(rt, x, y)
def typ(rt, text):
    rt.keyq = [ord(ch) for ch in text] + [13]; rt.gfx_frame()
# ---------- 1. typing values
rt = fresh(); M = rt.mem; g = rt.g
M[12] = 1; rt.gfx_frame()                          # tempo OWN
tx = 112 + 104 + 84 + 70 + 128 + 100 + 5           # bpm box
dbl(rt, tx, 35); print('1 edit active   -> ed_id', g['ed_id'], 'text', rt.strings[rt.named_ids['#ed']])
typ(rt, '128.5'); print('  tempo typed    ->', M[13])
sx = tx + 70 + 5
dbl(rt, sx, 35); typ(rt, '35'); print('  swing typed    -> slider1', g['slider1'], 'swing_amt', g['swing_amt'])
by = g['gfx_h'] - g['BOTH'] - g['FOOT']; kx = g['PADX'] + 8; ky = by + 52
M[6] = 0; rt.gfx_frame()
click(rt, kx + 30, ky + 15, 2); typ(rt, '-6')
print('  volume "-6"    ->', round(M[P(0, 1)], 4), '(expected', round(0.8*10**(-6/40), 4), ')')
click(rt, kx + 62 + 30, ky + 15, 2); typ(rt, 'L30'); print('  pan "L30"      ->', M[P(0, 2)])
click(rt, kx + 30, ky + 52 + 6 + 15, 2); typ(rt, '2.5k')
import math
print('  cutoff "2.5k"  ->', round(M[P(0, 5)], 4), '(expected', round(math.log(125)/math.log(1000), 4), ')')
click(rt, kx + 4*62 + 30, ky + 15, 2); typ(rt, '250 ms'); print('  decay "250 ms" ->', round(M[P(0, 8)], 4), '->', round(10*400**M[P(0, 8)]), 'ms')
gx = g['rk_gx']; hy = 54 + 8
inx = gx + 54 + 8*23 + 10 + 46 + 5
dbl(rt, inx, hy + 10); typ(rt, 'C2'); print('  keys base "C2" ->', M[20])
# click outside commits
dbl(rt, tx, 35); rt.keyq = [ord(c) for c in '99']; rt.gfx_frame(); click(rt, 600, 200)
print('  click outside  -> tempo', M[13], 'ed_id', g['ed_id'])
dbl(rt, tx, 35); rt.keyq = [ord(c) for c in '77'] + [27]; rt.gfx_frame(); print('  Esc cancels    -> tempo', M[13])
# ---------- 2. meter: dropdown + typed
mx_ = 112 + 104 + 5
rt.menu_answers = [11]; click(rt, mx_, 35); print('2 meter menu 7/8 -> ', M[2], '/', M[3], 'own', M[1])
rt.menu_answers = [19]; click(rt, mx_, 35); rt.gfx_frame(); typ(rt, '5/4'); print('  meter typed 5/4 ->', M[2], '/', M[3])
rt.menu_answers = [1]; click(rt, mx_, 35); print('  follow project   -> own', M[1])
gx_grid = 112 + 104 + 84 + 5
rt.menu_answers = [5]; click(rt, gx_grid, 35); print('  grid dropdown #5 ->', M[4], '| menu:', rt.menus[-1])
M[4] = 16
# ---------- 3. COND dropdown + presets
M[6] = 3; M[7] = 12; rt.gfx_frame()
ex = g['PADX'] + 430; cx = ex + 14 + 86 + 86 + 84 + 50 + 50 + 5
rt.menu_answers = [7]; click(rt, cx, by + 50 + 10); print('3 cond dropdown  -> F_COND', M[stp(3, 12) + 9], '| menu:', rt.menus[-1][:70])
px = ex + 14 + 86 + 86 + 5
rt.menu_answers = [7]; click(rt, px, by + 60); print('  preset speed-up -> span', M[stp(3, 12) + 2], 'hits', M[stp(3, 12) + 1], 'curve', M[stp(3, 12) + 10])
rt.menu_answers = [13]; click(rt, px, by + 60); print('  save user 1     -> used', M[398000])
M[7] = 6; rt.gfx_frame()
rt.menu_answers = [17]; click(rt, px, by + 60); print('  load user 1 @s7 -> span', M[stp(3, 6) + 2], 'hits', M[stp(3, 6) + 1], 'curve', M[stp(3, 6) + 10])
# compiled times for the speeding-up roll
rt.process(1, BS, play=False)
evb = 400000 + 3*2048*4
n = int(M[670000 + 3])
ts = sorted(M[evb + i*4] for i in range(n) if M[evb + i*4 + 1] == 12)
print('  roll times (QN)  ->', [round(t, 3) for t in ts], 'gaps', [round(b - a, 3) for a, b in zip(ts, ts[1:])])
# ---------- 4. patterns
rt = fresh(); M = rt.mem; g = rt.g
gx = g['rk_gx']; hy = 54 + 8
click(rt, gx + 54 + 23*1 + 8, hy + 10)          # pattern B
rt.process(1, BS, play=False); rt.gfx_frame()
print('4 pattern B      -> G_PAT', M[19], 'slider9', g['slider9'], 'kick s1 on', M[stp(0, 0)], '(empty)')
M[stp(0, 4)] = 1; M[stp(0, 12)] = 1
click(rt, gx + 54 + 8, hy + 10); rt.process(1, BS, play=False); rt.gfx_frame()
print('  back to A       -> kick', [int(M[stp(0, s)]) for s in range(16)])
g['slider9'] = 1; rt.run('slider'); rt.process(1, BS, play=False)
print('  automation -> B -> G_PAT', M[19], 'kick', [int(M[stp(0, s)]) for s in range(16)])
rt.gfx_frame(); print('  pattern marks    ->', [int(M.get(3870 + i, 0)) for i in range(8)])
rt.menu_answers = [1]; click(rt, gx + 54 + 23*2 + 8, hy + 10, 2)   # copy B into C
data = rt.serialize_write()
rt2 = eel.Runtime('../Palmos.jsfx', SR); rt2.run('init'); rt2.run('slider'); rt2.serialize_read(data)
print('  save/load        -> cur', rt2.mem[19], 'kick', [int(rt2.mem[stp(0, s)]) for s in range(16)])
rt2.g['pat_req'] = 0; rt2.process(1, BS, play=False)
print('  loaded pattern A -> kick', [int(rt2.mem[stp(0, s)]) for s in range(16)], 'hat s13 hits', rt2.mem[stp(3, 12) + 1])
rt2.g['pat_req'] = 2; rt2.process(1, BS, play=False)
print('  loaded pattern C -> kick', [int(rt2.mem[stp(0, s)]) for s in range(16)], '(copy of B)')
# channel ops keep patterns aligned: delete Snare (ch 1) in pattern C, then check pattern A hats moved to ch 2
rt2.run('gfx') if False else None
rt2.gfx_frame(); rt2.code  # init gfx funcs
# ---------- 5. conditions: kick step 1 with 1:2 plays every other loop (MIDI out)
rt = fresh(); M = rt.mem
for c in range(6): M[P(c, 0)] = 1; M[P(c, 15)] = c + 1; M[P(c, 12)] = 1 if c else 0
M[stp(0, 10)] = 0; M[stp(0, 0) + 9] = 12; M[stp(0, 4)] = 1; M[stp(0, 4) + 9] = 24
rt.g['dirty'] = 1
rt.process(int(4*4*60/120*SR/BS) + 2, BS, tempo=120)
ons = [round((b*BS + off)/SR*2, 2) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and (m1 & 15) == 0]
print('5 conditions     -> kick hits (QN):', ons, ' expected s1 (1:2) at QN 0 and 8, s5 (2:4) at QN 5 only')
# ---------- 6. MIDI in: live play, passthrough, step record
rt = fresh(); M = rt.mem; g = rt.g
v0 = g['vcount']
rt.midi_in = [(10, 0x90, 36, 100), (20, 0x80, 36, 0), (30, 0x90, 90, 80)]
rt.midi_out = []
rt.process(1, BS, play=False)
print('6 live hit ch0   -> voices', g['vcount'] - v0, '| passthrough', [(o, hex(a), b) for (_, o, a, b, c) in rt.midi_out])
M[21] = 1; M[6] = 2; M[7] = 3
rt.midi_in = [(0, 0x90, 38, 127)]; rt.process(1, BS, play=False)
print('  REC stopped     -> clap s4 on', M[stp(2, 3)], 'vel', M[cel(2, 3, 0) + 1], '| selection moved to step', M[7] + 1)
rt.midi_in = []
rt.process(int(1.0*60/120*SR/BS), BS, tempo=120)       # play to ~QN 1.0 (step 5)
rt.midi_in = [(0, 0x90, 37, 64)]; rt.process(1, BS, tempo=120, start_qn=1.0)
print('  REC playing     -> snare s5 on', M[stp(1, 4)], 'vel', round(M[cel(1, 4, 0) + 1], 3), '| rec_touch', g['rec_touch'])
