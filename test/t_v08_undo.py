import eel, random
SR = 44100
CH = lambda c: 1000 + c*64
STP = lambda c, s: 4000 + (c*128 + s)*12
CEL = lambda c, s, k=0: 60000 + ((c*128 + s)*16 + k)*5
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def new():
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.keyq = []; rt.run('init'); rt.run('slider'); rt.gfx_frame(); return rt
def settle(rt, n=12):
    for _ in range(n): rt.gfx_frame()
def g(rt, name): return rt.g[name]
def edit(rt, code):
    rt.eval(code + ' changed();'); settle(rt)
def key(rt, k, cap=0):
    rt.keyq.append(k); rt.gfx_frame(cap=cap); settle(rt, 2)
def steps(rt, c, n=32):
    return [int(rt.mem.get(STP(c, s), 0)) for s in range(n)]

rt = new()
check('baseline snapshot on the first frame', g(rt, 'hist_n') == 1 and g(rt, 'hist_pos') == 0, (g(rt, 'hist_n'), g(rt, 'hist_pos')))
k0 = steps(rt, 0)
edit(rt, 'stp(0, 4)[0] = 1;')
edit(rt, 'stp(0, 6)[0] = 1; cel(0, 6, 0)[1] = 0.33;')
edit(rt, 'chp(0)[1] = 0.25;')
check('three edits -> three steps', g(rt, 'hist_n') == 4, g(rt, 'hist_n'))
key(rt, 26)
check('Ctrl+Z: volume back', abs(rt.mem[CH(0) + 1] - 0.8) < 1e-9, rt.mem[CH(0) + 1])
key(rt, 26)
check('Ctrl+Z again: step 6 off', rt.mem[STP(0, 6)] == 0 and rt.mem[STP(0, 4)] == 1)
key(rt, 25)
check('Ctrl+Y: step 6 back with its velocity', rt.mem[STP(0, 6)] == 1 and abs(rt.mem[CEL(0, 6) + 1] - 0.33) < 1e-9)
key(rt, 26, cap=8 | 4)
check('Ctrl+Shift+Z = redo', abs(rt.mem[CH(0) + 1] - 0.25) < 1e-9)
key(rt, 26); key(rt, 26); key(rt, 26); key(rt, 26); key(rt, 26)
check('undo stops at the first state', steps(rt, 0) == k0 and g(rt, 'hist_pos') == 0)
# branch: an edit after undo drops the redo steps
edit(rt, 'stp(0, 1)[0] = 1;')
check('new edit after undo drops redo', g(rt, 'hist_n') == 2 and g(rt, 'hist_pos') == 1, (g(rt, 'hist_n'), g(rt, 'hist_pos')))
# view-only changes do not make steps
n0 = g(rt, 'hist_n')
edit(rt, 'GLB[G_ZOOM] = 3; GLB[G_GRAPH] = 0; GLB[G_SELCH] = 2;')
check('zoom / graph / selection are not undo steps', g(rt, 'hist_n') == n0, g(rt, 'hist_n'))
# undo is not instant-lost: a quick edit followed by Ctrl+Z (no time to settle) is undone
rt.eval('stp(0, 3)[0] = 1; changed();'); rt.gfx_frame()
key(rt, 26)
check('quick edit then Ctrl+Z: the edit is undone', rt.mem[STP(0, 3)] == 0 and rt.mem[STP(0, 1)] == 1)

# ------------------------------------------------------------ delete channel, undo brings it back with its sound
rt = new()
nm = rt.gets(201); nch = rt.mem[0]
edit(rt, 'del_channel(1);')
check('channel deleted', rt.mem[0] == nch - 1 and rt.gets(201) != nm, rt.gets(201))
key(rt, 26)
check('undo: channel count, name, steps back', rt.mem[0] == nch and rt.gets(201) == nm and rt.mem[STP(1, 8)] == 1, (rt.mem[0], rt.gets(201)))
check('  the snare sound is the built-in snare again', rt.mem[CH(1) + 20] == 2)
rt.eval('i = 0; ld = 0; loop(GLB[G_NCH], strcmp(300 + CSL[i], make_key(i)) != 0 ? ( ld += 1; ); i += 1; );')
rt.blocks(4, 256) if hasattr(rt, 'blocks') else None

# ------------------------------------------------------------ other patterns are part of the history
rt = new()
edit(rt, 'pat_switch(1);')
edit(rt, 'stp(0, 2)[0] = 1; stp(0, 3)[0] = 1;')
edit(rt, 'pat_switch(0);')
edit(rt, 'pat_clear(1);')
used_before = rt.eval('pat_used(1);')
key(rt, 26)
check('undo "clear pattern B" while on A', rt.eval('pat_used(1);') == 1 and used_before == 0)
check('  B content right', rt.mem[52000000 + 1*(33*128*12) + 0*128*12 + 2*12] == 1)
check('  switching patterns alone made no step', g(rt, 'hist_n') == 3, g(rt, 'hist_n'))

# ------------------------------------------------------------ names, files and round robin come back
rt = new()
edit(rt, 'assign_file(0, "C:/kits/Kick Ψ 01.wav"); rr_set(0, 0, "C:/kits/kick2.wav");')
b100, b200 = rt.gets(100), rt.gets(200)
edit(rt, 'strcpy(200, "BOOM"); rr_remove(0, 0); set_builtin(0, 8);')
key(rt, 26)
check('undo: file path, name, round robin take', rt.gets(100) == b100 and rt.gets(200) == b200 and len(b100) > 20 and rt.mem[761700] == 1 and rt.gets(700) == "C:/kits/kick2.wav",
      (rt.gets(100), rt.gets(200), rt.mem[761700], rt.gets(700)))

# ------------------------------------------------------------ limit of 60 steps, ring wrap with big snapshots
rt = new()
for i in range(75):
    rt.eval(f'chp(0)[1] = {i/100};changed();'); settle(rt, 12)
check('at most 60 steps kept', g(rt, 'hist_n') == 60, g(rt, 'hist_n'))
for _ in range(59): rt.keyq.append(26)
settle(rt, 3)
check('59 undos -> the oldest kept state', abs(rt.mem[CH(0) + 1] - 0.15) < 1e-9, rt.mem[CH(0) + 1])
# force a tiny ring so entries wrap around and old ones get dropped
rt = new()
size = int(g(rt, 'HIS') and rt.mem[762200])
rt.eval(f'UNDR1 = UNDR0 + {int(size*3.5)};')
vals = []
for i in range(12):
    rt.eval(f'chp(2)[1] = {0.1 + i/50};changed();'); settle(rt, 12); vals.append(0.1 + i/50)
nk = int(g(rt, 'hist_n'))
ok = nk >= 2 and nk <= 4
got = []
for _ in range(nk - 1):
    key(rt, 26); got.append(round(rt.mem[CH(2) + 1], 4))
exp = [round(v, 4) for v in vals[-2::-1][:nk - 1]]
check(f'ring wrap: {nk} steps fit, undo walks them in order', ok and got == exp, (got, exp))
addrs = [(int(rt.mem[762100 + i]), int(rt.mem[762200 + i])) for i in range(nk)]
inside = all(a >= g(rt, 'UNDR0') and a + n <= g(rt, 'UNDR1') for a, n in addrs)
check('  all entries inside the ring, no overlaps', inside and all(not (a1 < a2 + n2 and a2 < a1 + n1) for i, (a1, n1) in enumerate(addrs) for (a2, n2) in addrs[i+1:]), addrs)

# ------------------------------------------------------------ a loaded state (REAPER undo / project load) is a new step
rt = new()
data = rt.serialize_write()
edit(rt, 'stp(0, 5)[0] = 1;')
rt.serialize_read(data); settle(rt)
check('state from REAPER is a new step, and Palmos undo goes back to before it', g(rt, 'hist_n') == 3 and rt.mem[STP(0, 5)] == 0, g(rt, 'hist_n'))
key(rt, 26)
check('  undo after it brings the edit back', rt.mem[STP(0, 5)] == 1)
# a snapshot is not taken while a pattern switch is under way
rt = new(); rt.eval('pat_gen = 1; stp(0,7)[0]=1; changed();'); settle(rt)
check('no snapshot during a pattern switch', g(rt, 'hist_n') == 1)
rt.eval('pat_gen = 2;'); settle(rt)
check('  taken right after it', g(rt, 'hist_n') == 2)
print('FAILS:', fails)
