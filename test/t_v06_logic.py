import eel, math, random
SR = 44100
CH = lambda c: 1000 + c*64
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)

def blocks_only(rt, nb, bs, tempo=140.0, start_qn=0.0):
    """run @block only (MIDI scheduling) - fast"""
    g = rt.g; qn = start_qn
    for b in range(nb):
        rt.block_index = b
        g['samplesblock'] = float(bs); g['tempo'] = tempo; g['play_state'] = 1.0
        g['beat_position'] = qn; g['play_position'] = qn*60.0/tempo
        rt.run('block')
        qn += bs*tempo/60.0/SR

def steps_on(rt, c, n=16):
    return [s for s in range(n) if rt.mem[4000 + (c*128 + s)*12] > 0.5]

# ------------------------------------------------------------------ humanize
def hum_run(hum, bs, loops=4):
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider')
    M = rt.mem
    for c in range(6): M[CH(c) + 12] = 1          # mute all
    b = CH(3); M[b + 12] = 0; M[b + 0] = 1; M[b + 28] = hum; M[b + 15] = 4   # hats -> MIDI out ch 4
    rt.midi_out = []
    tempo = 140.0; barsmp = 4*60/tempo*SR
    nb = int(loops*barsmp/bs) + 2
    blocks_only(rt, nb, bs, tempo)
    ons = [blk*bs + off for (blk, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and (m1 & 15) == 3 and m3 > 0]
    vels = [m3 for (blk, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and (m1 & 15) == 3 and m3 > 0]
    return rt, ons, vels, barsmp

rt0, ons0, vel0, barsmp = hum_run(0, 512)
per_loop0 = [o for o in ons0 if o < barsmp - 50]
print('   hits per loop (hats, demo):', len(per_loop0))
for bs in (512, 333):
    rt, ons, vels, barsmp = hum_run(1.0, bs, loops=4)
    loops_seen = 3   # compare the 2nd..4th loops (the 1st has no 'previous loop')
    grid = sorted(per_loop0)
    nper = len(grid)
    # match each hit to the nearest expected time
    devs = []; counts = [0]*6
    for o in ons:
        L = int((o + 0.02*SR) // barsmp); t = o - L*barsmp
        j = min(range(nper), key=lambda i: abs(grid[i] - t))
        devs.append((L, j, t - grid[j]))
        if L < 6: counts[L] += 1
    maxdev = max(abs(d) for (_, _, d) in devs)
    by_loop = {}
    for L, j, d in devs: by_loop.setdefault(L, {})[j] = d
    differ = sum(1 for j in range(nper) if 1 in by_loop and 2 in by_loop and j in by_loop[1] and j in by_loop[2] and by_loop[1][j] != by_loop[2][j])
    check(f'humanize bs={bs}: every hit exactly once per loop', counts[1] == nper and counts[2] == nper and counts[3] == nper, f'{counts[:4]} expected {nper}')
    check(f'humanize bs={bs}: offsets within +-15 ms', maxdev <= 0.015*SR + 2, f'max {maxdev/SR*1000:.1f} ms')
    check(f'humanize bs={bs}: different on every loop', differ >= nper*0.7, f'{differ}/{nper} hits moved differently')
    check(f'humanize bs={bs}: velocities vary', len(set(vels)) > 4, f'{sorted(set(vels))[:8]}...')
rt, ons, vels, _ = hum_run(0, 333)
grid_ok = all(min(abs(o % barsmp - g) for g in per_loop0) <= 1 or abs(o % barsmp - barsmp) <= 1 for o in ons)
check('humanize off: exact grid (no change from before)', grid_ok)

# ------------------------------------------------------------------ randomize
rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.gfx_frame()
M = rt.mem
roles = [int(rt.eval(f'rnd_role({c})')) for c in range(6)]
check('roles of the demo channels', roles == [1, 2, 3, 4, 5, 6], str(roles))
random.seed(1)
pats = set(); kick0 = True; snare8 = True; hats_ok = True; b808 = True; follow = []
for i in range(25):
    rt.eval('rnd_all()')
    k = steps_on(rt, 0); sn = steps_on(rt, 1); cl = steps_on(rt, 2); hh = steps_on(rt, 3); b8 = steps_on(rt, 5)
    pats.add((tuple(k), tuple(hh), tuple(b8)))
    kick0 &= (0 in k); snare8 &= (8 in sn and 8 in cl); hats_ok &= len(hh) >= 4; b808 &= len(b8) >= 1
    follow.append(len(set(b8) & set(k))/max(1, len(b8)))
check('random beat: kick on the downbeat every time', kick0)
check('random beat: snare + clap on beat 3 (half-time) every time', snare8)
check('random beat: hats always present', hats_ok)
check('random beat: 808 present and mostly following the kick', b808 and sum(follow)/len(follow) > 0.6, f'{sum(follow)/len(follow):.2f}')
check('random beat: different every press', len(pats) >= 23, f'{len(pats)}/25 unique')
# rolls appear in hats sometimes
nroll = 0
for i in range(20):
    rt.eval('rnd_all()')
    nroll += sum(1 for s in range(16) if M[4000 + (3*128 + s)*12 + 1] > 1)
check('random beat: hat rolls / triplets appear', nroll >= 10, f'{nroll} rolls in 20 beats')
# vary keeps most
rt.eval('rnd_all()')
before = [steps_on(rt, c) for c in range(6)]
rt.eval('c = 0; loop(GLB[G_NCH], rnd_vary(c); c += 1; );')
after = [steps_on(rt, c) for c in range(6)]
changed = sum(len(set(a) ^ set(b)) for a, b in zip(before, after)); total = sum(len(b) for b in before)
check('vary: small changes only', 0 < changed <= max(6, total*0.6), f'{changed} step changes over {total} hits')
check('vary: kick downbeat kept', 0 in after[0])
rt.eval('rnd_euclid(0, 5, 16)')
check('euclid 5 over 16', steps_on(rt, 0) == [0, 4, 7, 10, 13] or len(steps_on(rt, 0)) == 5, str(steps_on(rt, 0)))
rt.eval('rnd_euclid(0, 3, 8)')
check('euclid 3 over 8 = tresillo x2', steps_on(rt, 0) == [0, 3, 6, 8, 11, 14], str(steps_on(rt, 0)))
# density
rt.mem[36] = 0; d0 = 0
for i in range(10): rt.eval('rnd_all()'); d0 += sum(len(steps_on(rt, c)) for c in range(6))
rt.mem[36] = 2; d2 = 0
for i in range(10): rt.eval('rnd_all()'); d2 += sum(len(steps_on(rt, c)) for c in range(6))
check('density: busy makes more hits than sparse', d2 > d0*1.2, f'{d0} -> {d2}')
# other meter: 7/8 still sane
rt.mem[1] = 1; rt.mem[2] = 7; rt.mem[3] = 8; rt.gfx_frame()
rt.eval('rnd_all()')
check('random beat in 7/8 works', 0 in steps_on(rt, 0, int(rt.g['nsteps'])), f"nsteps {rt.g['nsteps']}")
rt.mem[1] = 0; rt.gfx_frame()
# named channels: role by name
rt.eval('c = add_channel(); strcpy(200 + c, "Big Kick 02.wav"); c2 = add_channel(); strcpy(200 + c2, "OH tight"); c3 = add_channel(); strcpy(200 + c3, "Open HH 3");')
r = [int(rt.eval(f'rnd_role({c})')) for c in (6, 7, 8)]
check('roles from file names', r == [1, 5, 5], str(r))

# ------------------------------------------------------------------ serialization (v5 roundtrip and v4 projects)
rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider')
M = rt.mem
b = CH(2)
vals = {28: 0.4, 29: 0.55, 30: -18.0, 31: 0.6, 32: 1, 33: 0.3, 34: 0.25, 35: 80, 37: 4.5, 39: -3, 40: 2.2, 44: 7000, 45: -2, 46: 15000, 47: 1}
for k, v in vals.items(): M[b + k] = v
glb = {25: 0.8, 26: 0.7, 27: 0.3, 28: 40, 29: 0.5, 30: 5, 31: 0.6, 32: 0.2, 33: 0, 34: 0.9, 35: 0.4, 36: 2, 24: 1}
for k, v in glb.items(): M[k] = v
data = rt.serialize_write()
rt2 = eel.Runtime('../Palmos.jsfx', SR); rt2.run('init'); rt2.serialize_read(data)
ok = all(abs(rt2.mem[b + k] - v) < 1e-9 for k, v in vals.items()) and all(abs(rt2.mem[k] - v) < 1e-9 for k, v in glb.items())
check('v5 roundtrip: channel FX + shared FX + tab', ok)
check('v5 roundtrip: steps intact', steps_on(rt2, 0) == steps_on(rt, 0) and steps_on(rt2, 3) == steps_on(rt, 3))
old = eel.Runtime('fixtures/Palmos_v0.5.0.jsfx', SR); old.run('init'); old.run('slider')
old.mem[4000 + (0*128 + 5)*12] = 1
d4 = old.serialize_write()
rt3 = eel.Runtime('../Palmos.jsfx', SR); rt3.run('init'); rt3.serialize_read(d4)
b0 = CH(0)
check('v4 project loads: steps kept', steps_on(rt3, 0) == steps_on(old, 0), str(steps_on(rt3, 0)))
check('v4 project loads: FX defaults (flat EQ, no drive, no sends)',
      rt3.mem[b0 + 38] == 400 and rt3.mem[b0 + 35] == 20 and rt3.mem[b0 + 46] == 20000 and rt3.mem[b0 + 29] == 0 and rt3.mem[b0 + 33] == 0)
check('v4 project loads: shared FX defaults', abs(rt3.mem[25] - 0.6) < 1e-9 and rt3.mem[30] == 7 and rt3.mem[33] == 1)
check('v4 project loads: other settings intact', rt3.mem[0] == old.mem[0] and rt3.mem[16] == old.mem[16] and rt3.mem[19] == old.mem[19])

# ------------------------------------------------------------------ sidechain references follow moves / deletes
rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider')
M = rt.mem
M[CH(5) + 32] = 1     # 808 keyed by kick (ch 0)
rt.eval('swap_ch(0, 1)')
check('sidechain follows a channel move', M[CH(5) + 32] == 2)
rt.eval('del_channel(1)')
check('sidechain cleared when its key is deleted', M[CH(4) + 32] == 0, str(M[CH(4) + 32]))

print('\nFAILS:', fails if fails else 'none')
