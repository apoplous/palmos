import eel, math
SR = 48000; BS = 333; TEMPO = 120.0
rt = eel.Runtime('../Palmos.jsfx', SR)
rt.run('init'); rt.run('slider')
M = rt.mem
CHP, CHS, STP, STF, CEL, CEF = 1000, 64, 4000, 12, 60000, 5
def chp(c): return CHP + c*CHS
def stp(c, s): return STP + (c*128 + s)*12
def cel(c, s, k): return CEL + ((c*128 + s)*16 + k)*5
for c in range(6):
    M[chp(c) + 0] = 1        # MIDI mode
    M[chp(c) + 15] = c + 1   # midi channel
    M[chp(c) + 17] = 0       # no CC
# tuplet on kick: step 4 span 4 (one beat), 3 hits
M[stp(0, 4) + 0] = 1; M[stp(0, 4) + 2] = 4; M[stp(0, 4) + 1] = 3
for k in range(3): M[cel(0, 4, k) + 0] = 1; M[cel(0, 4, k) + 1] = 0.8
rt.g['dirty'] = 1
nb = int(2.05 * 4 * 60 / TEMPO * SR / BS) + 2
rt.process(nb, BS, tempo=TEMPO)
ons = [(b*BS + off, m1 & 15, m2, m3) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x90 and m3 > 0]
offs = [(b*BS + off, m1 & 15, m2) for (b, off, m1, m2, m3) in rt.midi_out if (m1 & 0xF0) == 0x80]
def qn(smp): return smp / SR * TEMPO / 60
exp = {0: [0, 1, 1+1/3, 1+2/3, 2.5], 1: [2.0], 2: [2.0], 4: [3.75], 5: [0, 2.5, 3.5]}
hat = []
for s in range(0, 16, 2):
    n = {6: 3, 12: 4, 14: 2}.get(s, 1)
    hat += [s*0.25 + k*0.25/n for k in range(n)]
exp[3] = hat
ok = True
for ch, times in exp.items():
    got = sorted(qn(t) for t, c, n, v in ons if c == ch and qn(t) < 4 - 0.01)
    err = max((abs(a - b) for a, b in zip(got, times)), default=0) * 60 / TEMPO * SR
    status = 'OK' if len(got) == len(times) and err <= 0.51 else 'FAIL'
    if status == 'FAIL': ok = False
    print(f'ch{ch}: {len(got)}/{len(times)} hits, max err {err:.2f} samples  {status}')
# second bar repeats
bar2 = sum(1 for t, c, n, v in ons if 3.99 <= qn(t) < 7.99)
bar1 = sum(1 for t, c, n, v in ons if qn(t) < 3.99)
print('bar1 hits', bar1, 'bar2 hits', bar2)
# hat roll pitch: step 12 notes should rise 0,3,6,9? shape up range 12 over 4 -> 0,4,8,12
print('hat step12 notes:', [n for t, c, n, v in ons if c == 3 and abs(qn(t) - 3.0) < 0.24])
print('hat step12 vels :', [v for t, c, n, v in ons if c == 3 and abs(qn(t) - 3.0) < 0.24])
print('808 step14 note :', [n for t, c, n, v in ons if c == 5 and abs(qn(t) - 3.5) < 0.01], '(base 41 + 3 = 44)')
print('note-ons', len(ons), 'note-offs', len(offs), 'pending', rt.g['non'])
# every note-on is followed by its note-off before the next same note-on
from collections import defaultdict
ev = sorted([(t, 1, c, n) for t, c, n, v in ons] + [(t, 0, c, n) for t, c, n in offs])
state = defaultdict(int); bad = 0
for t, kind, c, n in ev:
    if kind == 1:
        if state[(c, n)]: bad += 1
        state[(c, n)] = 1
    else:
        state[(c, n)] = 0
print('overlapping same-note:', bad)
print('ALL TIMING OK' if ok else 'TIMING PROBLEM')
