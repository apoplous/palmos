import eel
SR = 44100; BS = 512; T = 137.0
def setup():
    rt = eel.Runtime('../Palmos.jsfx', SR)
    rt.run('init'); rt.run('slider')
    M = rt.mem
    for c in range(6):
        M[1000 + c*64 + 0] = 1; M[1000 + c*64 + 15] = c + 1; M[1000 + c*64 + 17] = 0
    return rt, M
stp = lambda c, s: 4000 + (c*128 + s)*12
qn = lambda smp: smp / SR * T / 60
def ons(rt): return [((b*BS + off), m1 & 15, m2) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and m3 > 0]
def check(name, got, exp):
    errs = [abs(a - b) * 60 / T * SR for a, b in zip(sorted(got), sorted(exp))]
    ok = len(got) == len(exp) and max(errs, default=0) <= 0.51
    print(f'{name}: {len(got)}/{len(exp)} max err {max(errs, default=0):.2f} smp', 'OK' if ok else 'FAIL')

# 1) swing 50% on hats (odd steps shift by 0.25 step)
rt, M = setup()
for s in range(16): M[stp(3, s)] = 1 if s % 2 else 0       # hats on odd steps only, n reset
for s in range(16): M[stp(3, s) + 1] = 1
rt.g['slider1'] = 50; rt.run('slider')
rt.process(int(4*60/T*SR/BS) + 2, BS, tempo=T)
got = [qn(t) for t, c, n in ons(rt) if c == 3 and qn(t) < 3.99]
check('swing 50%', got, [s*0.25 + 0.5*0.5*0.25 for s in range(1, 16, 2)])

# 2) own meter 7/8, 1/16 grid -> 14 steps, bar = 3.5 QN; kick every 2 steps
rt, M = setup()
rt.mem[1] = 1; rt.mem[2] = 7; rt.mem[3] = 8
for c in range(6):
    for s in range(128): M[stp(c, s)] = 0
for s in range(0, 14, 2): M[stp(0, s)] = 1
rt.g['dirty'] = 1
rt.process(int(7.5*60/T*SR/BS) + 2, BS, tempo=T)
got = [qn(t) for t, c, n in ons(rt) if c == 0 and qn(t) < 6.99]
check('7/8 own meter', got, [b*3.5 + s*0.25 for b in range(2) for s in range(0, 14, 2)])
print('   nsteps', rt.g['nsteps'], 'pat_len', rt.g['pat_len'])

# 3) polymeter: hat length 12 steps against 16-step pattern
rt, M = setup()
for c in range(6):
    for s in range(128): M[stp(c, s)] = 0
M[1000 + 3*64 + 14] = 12
M[stp(3, 0)] = 1
rt.g['dirty'] = 1
rt.process(int(8.2*60/T*SR/BS) + 2, BS, tempo=T)
got = [qn(t) for t, c, n in ons(rt) if c == 3 and qn(t) < 8.1]
check('polymeter 12 vs 16', got, [0, 3, 6])

# 4) transport loop jump: play 0..2 QN then jump back to 0 -> kick at 0 must fire again exactly once
rt, M = setup()
nb = int(2*60/T*SR/BS)
rt.process(nb, BS, tempo=T)
first = len([1 for t, c, n in ons(rt) if c == 0])
rt.midi_out = []
rt.process(5, BS, tempo=T, start_qn=0.0)
again = [t for t, c, n in ons(rt) if c == 0]
print('loop jump: kicks in first pass', first, '| after jump to 0:', len(again), 'at offset', again[:1], 'OK' if len(again) == 1 and again[0] == 0 else 'FAIL')

# 5) stop -> pending notes released
rt.process(1, BS, tempo=T, play=False)
print('after stop pending note-offs:', rt.g['non'])
