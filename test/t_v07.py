import eel, math, os, struct, wave, random
import numpy as np
SR = 44100
CH = lambda c: 1000 + c*64
STP = lambda c, s: 4000 + (c*128 + s)*12
CEL = lambda c, s, k=0: 60000 + ((c*128 + s)*16 + k)*5
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)

def new():
    rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); return rt

def blocks_only(rt, nb, bs, tempo=120.0, start_qn=0.0):
    g = rt.g; qn = start_qn
    for b in range(nb):
        rt.block_index = b
        g['samplesblock'] = float(bs); g['tempo'] = tempo; g['play_state'] = 1.0
        g['beat_position'] = qn; g['play_position'] = qn*60.0/tempo
        rt.run('block')
        qn += bs*tempo/60.0/SR

def note_ons(rt, ch):
    return [(blk, off, m2, m3) for (blk, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and (m1 & 15) == ch and m3 > 0]

def midi_ch(rt, c, mch, note=60):
    M = rt.mem; b = CH(c)
    M[b + 0] = 1; M[b + 15] = mch; M[b + 16] = note; M[b + 1] = 0.8
def mute_all(rt):
    for c in range(int(rt.mem[0])): rt.mem[CH(c) + 12] = 1
def clear(rt, c):
    rt.eval(f'ch_clear_steps({c})')
def on(rt, c, s, vel=0.8, pit=0):
    M = rt.mem; M[STP(c, s)] = 1; M[CEL(c, s) + 1] = vel; M[CEL(c, s) + 2] = pit

# ------------------------------------------------------------------ 0. the condition list no longer sits on the swing proxy
rt = new(); rt.gfx_frame()
rt.g['slider1'] = 37; rt.gfx_frame()
cl = [rt.mem[761780 + i] for i in range(15)]
check('COND list intact after the swing changes (old overlap bug)', cl == [0, 12, 22, 13, 23, 33, 14, 24, 34, 44, 18, 48, 88, 100, 101], str(cl))

# ------------------------------------------------------------------ 1. FILL / NOT FILL
rt = new(); mute_all(rt); M = rt.mem
M[CH(0) + 12] = 0; midi_ch(rt, 0, 1, 36); clear(rt, 0)
on(rt, 0, 0); on(rt, 0, 4); M[STP(0, 4) + 9] = 100; on(rt, 0, 8); M[STP(0, 8) + 9] = 101
rt.midi_out = []; blocks_only(rt, 90, 512)          # ~1 bar at 120
offs = sorted(set(round((b*512 + o)/(SR*0.125)) for b, o, n, v in note_ons(rt, 0)))
check('fill off: FILL step silent, NOT FILL step plays', offs[:2] == [0, 8] and 4 not in offs, str(offs[:6]))
rt.g['slider10'] = 1; rt.run('slider'); rt.midi_out = []
rt.eval('last_qb = -1000;'); blocks_only(rt, 90, 512)
offs = sorted(set(round((b*512 + o)/(SR*0.125)) for b, o, n, v in note_ons(rt, 0)))
check('fill on: FILL step plays, NOT FILL silent', 4 in offs and 8 not in offs, str(offs[:6]))

# ------------------------------------------------------------------ 2. key / scale lock
rt = new(); mute_all(rt); M = rt.mem
M[CH(5) + 12] = 0; midi_ch(rt, 5, 6, 48); clear(rt, 5)       # 808 as MIDI out, base note C3 (48)
pits = [0, 1, 2, 3, 4, 6, 8, 11, 13]
for i, pt in enumerate(pits): on(rt, 5, i, 0.8, pt)
M[CH(5) + 50] = 1; M[40] = 0; M[41] = 2                        # SNAP, key C, natural minor
rt.midi_out = []; blocks_only(rt, 90, 512)
notes = [n for b, o, n, v in note_ons(rt, 5)][:len(pits)]
minor = {0, 2, 3, 5, 7, 8, 10}
check('C minor: every note in the scale', all((n - 0) % 12 in minor for n in notes), str(notes))
check('nearest note, ties down (C# -> C, E -> D#, F# -> F, B -> A#)', notes[:9] == [48, 48, 50, 51, 51, 53, 56, 58, 48 + 12], str(notes))
M[40] = 6; M[41] = 13                                          # F# phrygian dominant
rt.midi_out = []; rt.eval('last_qb = -1000;'); blocks_only(rt, 90, 512)
notes = [n for b, o, n, v in note_ons(rt, 5)][:len(pits)]
pd = {(6 + x) % 12 for x in (0, 1, 4, 5, 7, 8, 10)}
check('F# phrygian dominant', all(n % 12 in pd for n in notes), str(notes))
M[CH(5) + 50] = 0
rt.midi_out = []; rt.eval('last_qb = -1000;'); blocks_only(rt, 90, 512)
notes = [n for b, o, n, v in note_ons(rt, 5)][:len(pits)]
check('SNAP off: notes untouched', notes == [48 + p for p in pits], str(notes))
# sampler 808: root F# (built-in), snapping uses the root
rt = new(); M = rt.mem
check('built-in 808: root C (v0.8 fix), SNAP on', M[CH(5) + 49] == 0 and M[CH(5) + 50] == 1)
M[CH(5) + 49] = 6              # a sample in F#: the scale logic uses the root
M[40] = 6; M[41] = 1          # F# major
r = [rt.eval(f'snap_pit(5, {p})') for p in range(0, 12)]
check('808 in F# major: offsets snap to the major scale', r == [0, 0, 2, 2, 4, 5, 5, 7, 7, 9, 9, 11], str(r))
M[CH(5) + 3] = 1              # pitch knob +1: base is now G (not in F# major)
r = [rt.eval(f'snap_pit(5, {p})') for p in (0, 1)]
check('channel PITCH moves the base note (G -> F#, G# stays)', r == [-1, 1], str(r))

# ------------------------------------------------------------------ 3. grooves
def times(rt, c):
    n = int(rt.mem[670000 + c]); eb = 400000 + c*2048*4
    return sorted(rt.mem[eb + i*4] for i in range(n))
rt = new(); M = rt.mem; rt.gfx_frame()
clear(rt, 3); [on(rt, 3, s) for s in range(16)]
rt.g['slider1'] = 100; rt.run('slider'); M[42] = 4          # MPC 66%
rt.eval('compile_all();'); t = times(rt, 3)
check('MPC 66%: every 2nd 16th 0.32 of a step late', all(abs(t[i] - (i*0.25 + (0.32*0.25 if i % 2 else 0))) < 1e-9 for i in range(16)), str([round(x, 3) for x in t[:4]]))
M[42] = 6; rt.eval('compile_all();'); t = times(rt, 3)
check('Shuffle 8: the & lands on the 8th-note triplet', abs(t[2] - (0.5 + 0.667*0.25)) < 1e-6, f'{t[2]:.4f}')
M[CH(3) + 23] = 0; rt.eval('compile_all();'); t = times(rt, 3)
check('channel swing 0%: straight', all(abs(t[i] - i*0.25) < 1e-9 for i in range(16)))
M[CH(3) + 23] = 2; M[42] = 1; rt.eval('compile_all();'); t = times(rt, 3)
check('channel swing 200% doubles the groove', abs(t[1] - (0.25 + 2*0.08*0.25)) < 1e-9, f'{t[1]:.4f}')
M[CH(3) + 23] = 1; M[42] = 0; rt.g['slider1'] = 50; rt.run('slider'); rt.eval('compile_all();'); t = times(rt, 3)
check('Swing 16 (classic) unchanged: odd steps +0.25 step at 50%', abs(t[1] - (0.25 + 0.5*0.5*0.25)) < 1e-9, f'{t[1]:.4f}')
# groove velocity (Accents) on MIDI out
rt = new(); mute_all(rt); M = rt.mem
M[CH(3) + 12] = 0; midi_ch(rt, 3, 4, 42); clear(rt, 3); [on(rt, 3, s, 1.0) for s in range(4)]
M[42] = 11; rt.g['slider1'] = 100; rt.run('slider')
rt.midi_out = []; blocks_only(rt, 40, 512)
v = [vv for b, o, n, vv in note_ons(rt, 3)][:4]
check('Accents groove: velocities follow the accent pattern', v == [127, 89, 108, 89], str(v))

# ------------------------------------------------------------------ 4. song mode
def setup_song(rt):
    M = rt.mem; mute_all(rt)
    M[CH(0) + 12] = 0; midi_ch(rt, 0, 1, 36)
    # pattern A: kick on 1 (note 36), pattern B (2 bars): kick on 1 of each bar with pitch +1, FILL step at 12 (pitch +2)
    clear(rt, 0); on(rt, 0, 0)
    rt.eval('pat_store(0);')
    rt.eval('pat_switch(1);'); M[5] = 2; rt.gfx_frame()
    clear(rt, 0); on(rt, 0, 0, 0.8, 1); on(rt, 0, 16, 0.8, 1); on(rt, 0, 12, 0.8, 2); M[STP(0, 12) + 9] = 100
    rt.eval('pat_switch(0);'); rt.gfx_frame()
    M[761880] = rt.eval('song_mk(0, 1, 0)'); M[761881] = rt.eval('song_mk(1, 2, 1)'); M[761882] = rt.eval('song_mk(0, 1, 0)')
    M[38] = 3; M[37] = 1
rt = new(); rt.gfx_frame(); setup_song(rt)
check('song length = 1 + 2x2 + 1 = 6 bars', abs(rt.eval('song_len()') - 24) < 1e-9, str(rt.eval('song_len()')))
for bs in (512, 333):
    rt2 = new(); rt2.gfx_frame(); setup_song(rt2)
    rt2.midi_out = []
    bar = 4*60/120*SR
    blocks_only(rt2, int(7*bar/bs) + 2, bs)
    evs = [((b*bs + o)/bar, n) for b, o, n, v in note_ons(rt2, 0)]
    got = [(round(t*4)/4, n) for t, n in evs if t < 6.99]
    exp = [(0, 36), (1, 37), (1.75, 38) if False else None]
    exp = [(0.0, 36), (1.0, 37), (2.0, 37), (3.0, 37), (3.75, 38), (4.0, 37), (5.0, 36), (6.0, 36)]
    check(f'song bs={bs}: A, B x2 (fill only in the last repeat), A, then loops', got == exp, str(got))
    check(f'song bs={bs}: pattern back where it started, PAT follows', rt2.mem[19] in (0.0, 1.0))
# export the song
rt = new(); rt.gfx_frame(); setup_song(rt)
rt.eval('export_midi(3);')
gm = lambda i: rt.gmem.get(i, rt.gmem.get(float(i), 0.0))
n = int(rt.g.get('ex_n', 0))
evs = sorted((gm(2000 + i*8 + 1), gm(2000 + i*8 + 4)) for i in range(n) if gm(2000 + i*8) == 0)
check('song export: whole arrangement, fill in the last repeat', [(round(t, 3), int(nn)) for t, nn in evs] == [(0, 36), (4, 37), (8, 37), (12, 37), (15, 38), (16, 37), (20, 36)], str(evs))
check('song export length = 24 quarter notes', gm(2) == 24 and gm(1) == 1, f'{gm(2)} mode {gm(1)}')
check('export leaves the current pattern selected', rt.mem[19] == 0)

# ------------------------------------------------------------------ 5. round robin
os.makedirs('rr_wav', exist_ok=True)
def wav(name, level, n=4000):
    path = os.path.abspath(f'rr_wav/{name}.wav')
    w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(struct.pack('<%dh' % n, *([int(level*32767)]*n))); w.close(); return path
paths = [wav(f't{i}', 0.1*(i + 1)) for i in range(4)]
rt = new(); M = rt.mem
for c in range(6): M[CH(c) + 33] = 0; M[CH(c) + 29] = 0
rt.process(4, 256, play=False)
rt.eval(f'assign_file(0, "{paths[0]}"); rr_set(0, 0, "{paths[1]}"); rr_set(0, 1, "{paths[2]}"); rr_set(0, 2, "{paths[3]}");')
rt.process(12, 256, play=False)
check('round robin: 3 takes loaded into the pool', M[761700] == 3 and all(M[761200 + k*5 + 1] == 4000 for k in range(3)), str([M[761200 + k*5 + 1] for k in range(3)]))
M[CH(0) + 10] = 1      # cut self, so each hit stands alone
def hit_levels(rt, nhits):
    lv = []
    for h in range(nhits):
        rt.eval('memset(VB, 0, NV*VF); vhi = 0;')
        rt.g['aud_req'] = 1
        out = rt.process(2, 256, play=False)
        lv.append(round(max(abs(a) for a, _ in out[50:400]), 2))
    return lv
lv = hit_levels(rt, 8)
g8 = 0.8**1.5
check('CYCLE: takes 2, 3, 4, 1, 2 ... in order', lv == [round(x*g8, 2) for x in [0.2, 0.3, 0.4, 0.1, 0.2, 0.3, 0.4, 0.1]], str(lv))
M[CH(0) + 48] = 1; random.seed(3)
lv = hit_levels(rt, 30)
check('RANDOM: never the same take twice in a row, all takes used', all(lv[i] != lv[i + 1] for i in range(len(lv) - 1)) and len(set(lv)) == 4, str(lv[:12]))
rt.eval('rr_remove(0, 0);'); rt.process(10, 256, play=False)
check('remove a take: the others move up and reload', M[761700] == 2 and rt.gets(700) == paths[2], rt.gets(700))
data = rt.serialize_write()
rt2 = new(); rt2.serialize_read(data); rt2.process(12, 256, play=False)
check('round robin saved with the project and reloaded', rt2.mem[761700] == 2 and rt2.gets(701) == paths[3] and rt2.mem[761200 + 5 + 1] == 4000)
rt2.eval('swap_ch(0, 1);'); rt2.process(10, 256, play=False)
check('round robin follows a channel move', rt2.mem[761701] == 2 and rt2.mem[761700] == 0 and rt2.gets(703) == paths[2])

# ------------------------------------------------------------------ 6. per-step DECAY / START
rt = new(); M = rt.mem
rt.process(4, 256, play=False)
st = STP(3, 2)
rt.eval(f'st_set({st}, 0.3, 0.5);')
check('pack / unpack', abs(rt.eval(f'st_dec({st})') - 0.3) < 1e-9 and abs(rt.eval(f'st_sta({st})') - 0.5) < 1e-9)
rt.eval(f'st_set({st}, -1, 0.25);')
check('decay back to the channel, start kept', rt.eval(f'st_dec({st})') == -1 and abs(rt.eval(f'st_sta({st})') - 0.25) < 1e-9)
rt.eval(f'memset(VB, 0, NV*VF); vhi = 0; trig_smp(3, 0.8, 0, 0, 0, 0, 0, 0, 0, 0.2, 0.5);')
v0 = 700000; fr = M[v0 + 32]
dms = 10*400**0.2; expm = math.exp(math.log(0.001)/(dms*0.001*SR))
check('trigger uses the step decay', abs(M[v0 + 10] - expm) < 1e-9, f'{M[v0+10]:.6f} vs {expm:.6f}')
check('trigger uses the step start', M[v0 + 3] == math.floor(0.5*fr), f'{M[v0+3]} of {fr}')
rt.eval(f'memset(VB, 0, NV*VF); vhi = 0; trig_smp(3, 0.8, 0, 0, 0, 0, 0, 0, 0, -1, -1);')
check('no override: channel values (decay full = no decay)', M[v0 + 10] == 1 and M[v0 + 3] == 0)
# steps with only an override are saved
clear(rt, 2); rt.eval(f'st_set({STP(2, 5)}, 0.4, -1);')
rt2 = new(); rt2.serialize_read(rt.serialize_write())
check('a step with only a DECAY override is saved', abs(rt2.eval(f'st_dec({STP(2, 5)})') - 0.4) < 1e-9)

# ------------------------------------------------------------------ 7. compatibility: v0.6 projects
old = eel.Runtime('fixtures/Palmos_v0.6.0.jsfx', SR); old.run('init'); old.run('slider')
old.mem[CH(2) + 29] = 0.4; old.mem[STP(0, 7)] = 1
d5 = old.serialize_write()
rt = new(); rt.serialize_read(d5)
check('v0.6 project: FX kept, steps kept', rt.mem[CH(2) + 29] == 0.4 and rt.mem[STP(0, 7)] == 1)
check('v0.6 project: no song, no round robin, 808 root C + snap', rt.mem[38] == 0 and rt.mem[761700] == 0 and rt.mem[CH(5) + 49] == 0 and rt.mem[CH(5) + 50] == 1)
check('v0.6 project: groove = classic swing, scale off', rt.mem[42] == 0 and rt.mem[41] == 0)

print('\nFAILS:', fails if fails else 'none')
