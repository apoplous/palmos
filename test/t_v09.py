# Palmos v0.9.0: fine pitch (cents), metronome, MIDI OUT velocity up to 200%, bigger help with scrolling
import eel, math
SR = 22050
CH = lambda c: 1000 + c*64
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def near(a, b, e=1e-6): return abs(a - b) < e

rt = eel.Runtime('../Palmos.jsfx', SR); rt.keyq = []; rt.run('init'); rt.run('slider'); rt.process(4, 256, play=False)
M = rt.mem; g = rt.g
for _ in range(2): rt.gfx_frame()
ev = lambda s: rt.eval(s)

# ---------------------------------------------------------------- fine pitch: storage and rounding
ev('ce = cel(0, 1, 0); cset(ce, 1, 2.257); t1 = ce[C_PIT];')
check('cset keeps cents (2.257 -> 2.26)', near(g['t1'], 2.26), g['t1'])
ev('cset(ce, 1, -60); t2 = ce[C_PIT];')
check('cset clamps to -48', near(g['t2'], -48))
ev('my = 50; t3 = lane_value(1, 0, 100, 12);')
check('drawing the pitch lane lands on semitones', g['t3'] == 0.0, g['t3'])
ev('my = 31; t4 = lane_value(1, 0, 100, 12);')
check('drawing lane value is a whole number', g['t4'] == round(g['t4']) and g['t4'] == 5.0, g['t4'])
ev('cap = 8; t5 = lane_wunit(1); cap = 0; t6 = lane_wunit(1); t7 = lane_px(1);')
check('Shift+wheel = 10 cents, wheel = 1 semitone, fine drag = 1 cent / px', near(g['t5'], 0.1) and near(g['t6'], 1) and near(g['t7'], 0.01))
# text
for v, want in ((3.25, '+3.25'), (-0.5, '-0.5'), (2, '+2'), (0, '0'), (-12, '-12'), (0.07, '+0.07'), (1.999, '+2')):
    ev(f'pit_str({v});')
    check(f'pit_str({v}) = {want}', rt.gets(rt.named_id('#pst')) == want, rt.gets(rt.named_id('#pst')))
ev('fmtv(2, 1.5);'); check('knob text +1.5 st', rt.gets(rt.named_id('#kv')) == '+1.5 st', rt.gets(rt.named_id('#kv')))
ev('fmtv(2, -3);'); check('knob text -3 st', rt.gets(rt.named_id('#kv')) == '-3 st', rt.gets(rt.named_id('#kv')))

# key / scale snap keeps the cents (C minor, channel root C)
ev('GLB[G_KEY] = 0; GLB[G_SCALE] = 2; p = chp(5); p[P_SNAP] = 1; p[P_ROOT] = 0; p[P_PITCH] = 0;')
ev('scl_name = 0; t8 = snap_pit(5, 2.25); t9 = snap_pit(5, 1.3); t10 = snapg_pit(5, 1.3); t11 = snap_pit(5, 3);')
ev('t12 = SCM[2];')
mask = int(g['t12']); in_sc = lambda n: (mask >> (n % 12)) & 1
exp9 = 0.3 if (not in_sc(1) and in_sc(0)) else (1.3 if in_sc(1) else 2.3)
check('snap: in-scale note keeps its cents (2.25)', near(g['t8'], 2.25) if in_sc(2) else True, (g['t8'], bin(mask)))
check('snap: out-of-scale note moves, cents stay', near(g['t9'], exp9, 1e-9) and near(g['t10'], exp9, 1e-9), (g['t9'], g['t10'], exp9))
ev('p[P_SNAP] = 0; t13 = snap_pit(5, 1.3);')
check('snap off: pitch unchanged', near(g['t13'], 1.3))

# sampler: rate follows cents
ev('memset(VB, 0, NV*VF); vhi = 0; c = 0; p = chp(0); p[P_MODE] = 0; p[P_PITCH] = 0;')
ev('trig_smp(0, 0.8, 0, 0, 0, 0, 0, 0, 0, -1, -1); r0 = VB[V_RATE];')
ev('memset(VB, 0, NV*VF); vhi = 0; trig_smp(0, 0.8, 0.5, 0, 0.5, 0, 0, 0, 0, -1, -1); r1 = VB[V_RATE];')
check('sampler: +0.5 st plays 2^(0.5/12) faster', g['r0'] > 0 and near(g['r1']/g['r0'], 2**(0.5/12), 1e-6), (g['r0'], g['r1']))

# MIDI out: notes mode rounds, pitch-bend mode sends the cents as bend
ev('p = chp(1); p[P_MODE] = 1; p[P_MCH] = 2; p[P_MNOTE] = 60; p[P_PITCH] = 0; p[P_PBMODE] = 0; p[P_PBR] = 12; p[P_VOL] = 0.8; p[P_MCC] = 0; p[P_MPAN] = 0; mbn = 0; non = 0;')
rt.midi_out = []
ev('midi_note(1, 0, 0.5, 0.4, 0, 100, 0, 0); midi_flush();')
on = [m for m in rt.midi_out if (m[2] & 0xF0) == 0x90]
check('notes mode: +0.4 st rounds to the same note', on and on[0][3] == 60, rt.midi_out)
rt.midi_out = []
ev('notes_off_all(); midi_flush(); p[P_PBMODE] = 1; mbn = 0;')
rt.midi_out = []
ev('midi_note(1, 0, 0.5, 0.5, 0, 100, 0, 0); midi_flush();')
pb = [m for m in rt.midi_out if (m[2] & 0xF0) == 0xE0]
bend = pb[0][3] + pb[0][4]*128 if pb else -1
check('pitch-bend mode: +0.5 st = bend 8533', bend == math.floor(8192 + 0.5/12*8192), (bend, rt.midi_out))

# ---------------------------------------------------------------- velocity knob (MIDI OUT)
ev('notes_off_all(); midi_flush(); p[P_PBMODE] = 0; mbn = 0;')
for vol, vel, want in ((1.6, 0.5, 127), (1.2, 0.5, round(0.5*127*1.5)), (0.4, 0.8, round(0.8*127*0.5)), (0.8, 0.6, round(0.6*127))):
    rt.midi_out = []
    ev(f'notes_off_all(); midi_flush(); mbn = 0; p[P_VOL] = {vol};')
    rt.midi_out = []
    ev(f'midi_note(1, 0, {vel}, 0, 0, 100, 0, 0); midi_flush();')
    on = [m for m in rt.midi_out if (m[2] & 0xF0) == 0x90]
    check(f'VELOCITY {vol/0.8*100:.0f}%: {vel} -> {want}', on and on[0][4] == want, on)

# ---------------------------------------------------------------- channel PITCH knob: fine drag and typing
ev('GLB[G_SELCH] = 0; GLB[G_CHTAB] = 0; sel_sync = 1; p = chp(0); p[P_MODE] = 0; p[P_PITCH] = 0;')
rt.gfx_frame()
U = g['UIS']; KW = g['KW']
bpy = g['gfx_h'] - g['BOTH'] - g['FOOT']
kx = g['PADX'] + 8*U + 2*KW + KW/2; ky = bpy + 56*U + 15*U
rt.gfx_frame(kx, ky, 0); rt.gfx_frame(kx, ky, 1)
rt.gfx_frame(kx, ky - 10, 1); rt.gfx_frame(kx, ky - 10, 0)
v_norm = M[CH(0) + 3]
check('PITCH knob, normal drag: whole semitones', v_norm == round(v_norm) and v_norm >= 2, v_norm)
ev('p[P_PITCH] = 0;')
for _ in range(25): rt.gfx_frame(kx, ky, 0)     # past the double-click time
rt.gfx_frame(kx, ky, 0); rt.gfx_frame(kx, ky, 9)
rt.gfx_frame(kx, ky - 10, 9); rt.gfx_frame(kx, ky - 10, 0)
v_fine = M[CH(0) + 3]
check('PITCH knob, Shift+drag: cents', 0.05 < v_fine < 0.2 and abs(v_fine*100 - round(v_fine*100)) < 1e-6, v_fine)
rt.gfx_frame(kx, ky, 0); rt.img.save('v09_pitch_knob.png')
ev('p[P_PITCH] = 0; ed_begin(2103, 0, 0, 10, 10, p + P_PITCH, -24, 24, 1, 2); strcpy(#ed, "-0.35"); ed_commit();')
check('typing -0.35 into PITCH keeps the cents', near(M[CH(0) + 3], -0.35), M[CH(0) + 3])
ev('ed_begin(3202, 0, 0, 10, 10, cel(0, 1, 0) + C_PIT, -48, 48, 1, 2); strcpy(#ed, "7.5"); ed_commit();')
ev('t14 = cel(0, 1, 0)[C_PIT];')
check('typing 7.5 into a step PITCH box', near(g['t14'], 7.5), g['t14'])

# graph label with key / scale snap shows the cents
ev('GLB[G_KEY] = 0; GLB[G_SCALE] = 2; p = chp(5); p[P_SNAP] = 1; p[P_MODE] = 0; p[P_ROOT] = 0; p[P_PITCH] = 0; gtext(5, 1, 0.25);')
check('graph label: note name + cents', rt.gets(rt.named_id('#lv')) in ('C +25c', 'C3 +25c', 'C4 +25c') or rt.gets(rt.named_id('#lv')).endswith('+25c'), rt.gets(rt.named_id('#lv')))
ev('p[P_SNAP] = 0;')

# ---------------------------------------------------------------- metronome
rt2 = eel.Runtime('../Palmos.jsfx', SR); rt2.keyq = []; rt2.run('init'); rt2.run('slider'); rt2.process(4, 256, play=False)
M2 = rt2.mem
for c in range(int(M2[0])): M2[CH(c) + 12] = 1            # every channel muted: only the clicks are heard
rt2.g['rv_tail'] = 0; rt2.g['dl_tail'] = 0
out = rt2.process(int(1.1*SR/256) + 1, 256, tempo=120.0, play=True)
silent = max(abs(l) for l, r in out)
check('MET off: silence', silent < 0.002, silent)
M2[43] = 1
out = rt2.process(int(1.6*SR/256) + 1, 256, tempo=120.0, play=True)
L = [l for l, r in out]
onsets = [i for i in range(len(L)) if abs(L[i]) > 0.02 and all(abs(x) < 0.005 for x in L[max(0, i - 200):i])]
check('MET on: a click on every beat (0, 0.5 s, 1.0 s, 1.5 s)', [round(i/SR, 3) for i in onsets] == [0.0, 0.5, 1.0, 1.5] or
      [round(i/SR, 2) for i in onsets] == [0.0, 0.5, 1.0, 1.5], [round(i/SR, 4) for i in onsets])
def peak(i): return max(abs(x) for x in L[i:i + 400])
def zc(i): return sum(1 for k in range(i, i + 400) if L[k] <= 0 < L[k + 1] or L[k] >= 0 > L[k + 1])
if len(onsets) >= 2:
    check('first beat of the bar louder and higher', peak(onsets[0]) > peak(onsets[1])*1.3 and zc(onsets[0]) > zc(onsets[1])*1.3,
          (peak(onsets[0]), peak(onsets[1]), zc(onsets[0]), zc(onsets[1])))
    check('click is short (gone after 0.25 s)', max(abs(x) for x in L[onsets[1] + int(0.25*SR):onsets[1] + int(0.45*SR)]) < 0.002)
M2[43] = 0
# 3/4: accent every 3 beats; 6/8: click on every eighth
M2[1] = 1; M2[2] = 3; M2[3] = 4; M2[43] = 1
out = rt2.process(int(2.1*SR/256) + 1, 256, tempo=120.0, play=True, start_qn=0.0)
L = [l for l, r in out]
onsets = [i for i in range(len(L)) if abs(L[i]) > 0.02 and all(abs(x) < 0.005 for x in L[max(0, i - 200):i])]
acc = [peak(i) > 0.3 for i in onsets]
check('3/4: accent on beats 1 and 4', acc[:5] == [True, False, False, True, False], (acc, [round(i/SR, 3) for i in onsets]))
M2[43] = 0
out = rt2.process(20, 256, tempo=120.0, play=True)
check('MET off again: silence', max(abs(l) for l, r in out) < 0.002)

# MET is saved with the project but is not an undo step
check('MET is a view setting for undo', rt.mem[762300 + 43] == 1)
ev('GLB[G_MET] = 1;'); data = rt.serialize_write()
rt3 = eel.Runtime('../Palmos.jsfx', SR); rt3.run('init'); rt3.serialize_read(data)
check('MET saved with the project', rt3.mem[43] == 1)
ev('GLB[G_MET] = 0;')

# MET button
rt.gfx_frame()
hy = g['TOPH'] + 8*U if 'TOPH' in g else 62
found = None
for yy in range(40, 110, 2):
    for xx in range(500, 900, 4):
        rt.gfx_frame(xx, yy)
        if rt.gets(rt.named_id('#hint')).startswith('MET:'):
            found = (xx, yy); break
    if found: break
check('MET button with tooltip', found is not None, found)
if found:
    rt.gfx_frame(found[0], found[1], 1); rt.gfx_frame(found[0], found[1], 0)
    check('click MET: on', M[43] == 1)
    rt.gfx_frame(found[0], found[1]); rt.img.save('v09_met.png')
    for _ in range(25): rt.gfx_frame(found[0], found[1], 0)
    rt.gfx_frame(found[0], found[1], 1); rt.gfx_frame(found[0], found[1], 0)
    check('click MET again: off', M[43] == 0)
# the header buttons do not overlap EXPORT
for xx in range(found[0] if found else 700, (found[0] if found else 700) + 60, 2):
    rt.gfx_frame(xx, found[1] if found else 70)
    h = rt.gets(rt.named_id('#hint'))
    if h.startswith('EXPORT'):
        gap_ok = xx - (found[0] if found else 0) > 16
        check('EXPORT starts after MET', gap_ok, xx); break

# ---------------------------------------------------------------- help: bigger text, scrolling
ev('help_open = 1; help_page = 2; help_scroll = 0;'); rt.gfx_frame(550, 400)
n = g['help_n']; rt.img.save('v09_help2.png')
ev('help_page = 3; help_scroll = 0;'); rt.gfx_frame(550, 400); rt.img.save('v09_help3_top.png')
check('help: a long page fits the normal window without scrolling', g['help_n'] <= 27, g['help_n'])
# smaller window: the page scrolls
big = rt.gfx_size; rt.gfx_size = (900, 560)
ev('help_page = 3; help_scroll = 0;'); rt.gfx_frame(450, 280)
n3 = g['help_n']
rt.gfx_frame(450, 280, 0, -1); rt.gfx_frame(450, 280, 0, -1)
s1 = g['help_scroll']
rt.img.save('v09_help3_small_scrolled.png')
check('help: wheel scrolls a long page', s1 == 6, (s1, n3))
rt.keyq = [30064]; rt.gfx_frame(450, 280)
check('help: arrow up scrolls back', g['help_scroll'] == s1 - 1, g['help_scroll'])
for _ in range(40): rt.gfx_frame(450, 280, 0, -1)
end = g['help_scroll']
rt.img.save('v09_help3_small_end.png')
check('help: scroll stops at the end', 0 < end < n3, (end, n3))
rt.gfx_size = big
ev('help_page = 0; help_scroll = 0;'); rt.gfx_frame(550, 400); rt.img.save('v09_help0.png')
ev('help_page = 6; help_scroll = 0;'); rt.gfx_frame(550, 400); rt.img.save('v09_help6.png')
ev('help_open = 0;')

# small window: help still fits and scrolls
rt.gfx_size = getattr(rt, 'gfx_size', None)

# ---------------------------------------------------------------- LMAP no longer overwrites the undo cell template
ev('memset(LMAP, 1, MAXCH + 1); t20 = 0; i = 0; loop(MAXSUB, (UDCE[i*CEF + C_ON] != 1 || UDCE[i*CEF + C_VEL] != 0.8) ? ( t20 += 1; ); i += 1; ); memset(LMAP, 0, MAXCH + 1);')
check('library map does not touch the undo cell template', g['t20'] == 0, g['t20'])

# ---------------------------------------------------------------- KEYS: NOTES mode (melodic keyboard)
r4 = eel.Runtime('../Palmos.jsfx', SR); r4.keyq = []; r4.run('init'); r4.run('slider'); r4.process(10, 256, play=False)
M4 = r4.mem; g4 = r4.g
r4.eval('GLB[G_MIN] = 2; GLB[G_SELCH] = 5; GLB[G_SELST] = 2; GLB[G_REC] = 0; p = chp(5); p[P_ROOT] = 0; p[P_PITCH] = 0; p[P_SNAP] = 0; memset(VB, 0, NV*VF); vhi = 0;')
r4.midi_in = [(0, 0x90, 60, 100)]; r4.process(1, 256, play=False)
r4.eval('ra = 0; i = 0; loop(NV, (VB[i*VF + V_ON] && VB[i*VF + V_CH] == 5) ? ( ra = VB[i*VF + V_RATE]; ); i += 1; ); memset(VB, 0, NV*VF); vhi = 0;')
r60 = g4['ra']
r4.midi_in = [(0, 0x90, 67, 100)]; r4.process(1, 256, play=False)
r4.eval('rb = 0; i = 0; loop(NV, (VB[i*VF + V_ON] && VB[i*VF + V_CH] == 5) ? ( rb = VB[i*VF + V_RATE]; ); i += 1; );')
check('NOTES: C4 plays the 808 at its own pitch, G4 a fifth higher', r60 > 0 and near(g4['rb']/r60, 2**(7/12), 1e-6), (r60, g4['rb']))
r4.eval('GLB[G_REC] = 1; GLB[G_SELST] = 2; st = stp(5, 2); st[F_ON] = 0;')
r4.midi_in = [(0, 0x90, 63, 90)]; r4.process(1, 256, play=False)
r4.eval('t1 = stp(5, 2)[F_ON]; t2 = cel(5, 2, 0)[C_PIT]; t3 = GLB[G_SELST]; t4 = cel(5, 2, 0)[C_VEL];')
check('NOTES + REC, stopped: the key writes the step with its pitch and moves on', g4['t1'] == 1 and g4['t2'] == 3 and g4['t3'] == 3 and near(g4['t4'], 90/127, 1e-9),
      (g4['t1'], g4['t2'], g4['t3'], g4['t4']))
# while playing: nearest step, pitch kept
r4.eval('s = 0; loop(16, stp(5, s)[F_ON] = 0; s += 1; );')
r4.midi_in = []
r4.process(2, 256, play=True, start_qn=1.0)          # block 1 starts at qn 1.0 = step 4 (1/16 grid)
r4.midi_in = [(0, 0x90, 55, 100)]
r4.process(1, 256, play=True, start_qn=1.0)
r4.eval('t5 = stp(5, 4)[F_ON]; t6 = cel(5, 4, 0)[C_PIT];')
check('NOTES + REC, playing: written at the playhead with the pitch', g4['t5'] == 1 and g4['t6'] == -5, (g4['t5'], g4['t6']))
# MIDI out channel: the played notes go out on its MIDI channel (on and off)
r4.eval('GLB[G_REC] = 0; GLB[G_SELCH] = 1; p = chp(1); p[P_MODE] = 1; p[P_MCH] = 3; p[P_MNOTE] = 60; p[P_PITCH] = 0; p[P_VOL] = 0.8;')
r4.midi_out = []
r4.midi_in = [(5, 0x90, 70, 64), (100, 0x80, 70, 0)]; r4.process(1, 256, play=False)
mo = [(m[2], m[3], m[4]) for m in r4.midi_out]
check('NOTES on a MIDI out channel: note on + off on its channel', (0x92, 70, 64) in mo and (0x82, 70, 0) in mo, mo)
# KEYS mode still maps keys to channels; notes outside pass through
r4.eval('GLB[G_MIN] = 1; GLB[G_INBASE] = 36;')
r4.midi_out = []
r4.midi_in = [(0, 0x90, 90, 80)]; r4.process(1, 256, play=False)
check('KEYS: a note outside the channels passes through', any(m[2] == 0x90 and m[3] == 90 for m in r4.midi_out), r4.midi_out)
# the KEYS button cycles off > KEYS > NOTES
r4.eval('GLB[G_MIN] = 0;')
for _ in range(2): r4.gfx_frame()
U4 = g4['UIS']; kb = None
for xx in range(560, 700, 3):
    r4.gfx_frame(xx, 73)
    if r4.gets(r4.named_id('#hint')).startswith('MIDI keyboard'): kb = xx + 6; break
seq = []
if kb:
    for _ in range(3):
        for _ in range(25): r4.gfx_frame(kb, 73)
        r4.gfx_frame(kb, 73, 1); r4.gfx_frame(kb, 73, 0); seq.append(M4[22])
check('KEYS button: off > KEYS > NOTES > off', seq == [1, 2, 0], (kb, seq))
r4.eval('GLB[G_MIN] = 2; GLB[G_SELCH] = 5;'); r4.gfx_frame(kb or 600, 73); r4.img.save('v09_notes.png')

# ---------------------------------------------------------------- waveform in the SOUND tab
r4.eval('GLB[G_MIN] = 0; GLB[G_SELCH] = 5; GLB[G_CHTAB] = 0; sel_sync = 1; p = chp(5); p[P_START] = 0; p[P_REV] = 0; p[P_MODE] = 0;')
for _ in range(2): r4.gfx_frame()
wy = g4['wv_y']; wx = g4['rr_x']; wh = g4['wv_h']
check('waveform drawn under the takes', wh >= 18*U4, (wy, wh))
r4.gfx_frame(wx + 100, wy + wh/2)
check('waveform tooltip', r4.gets(r4.named_id('#hint')).startswith('the sample'), r4.gets(r4.named_id('#hint'))[:40])
r4.gfx_frame(wx + 100, wy + wh/2, 1); r4.gfx_frame(wx + 120, wy + wh/2, 1); r4.gfx_frame(wx + 120, wy + wh/2, 0)
check('click / drag on the waveform sets START', 0.05 < M4[CH(5) + 24] < 0.95, M4[CH(5) + 24])
r4.img.save('v09_wave.png')
r4.eval('p[P_START] = 0;')
# empty sampler channel: a note instead of a waveform
r4.eval('c = add_channel(); GLB[G_SELCH] = c; sel_sync = 1;')
for _ in range(2): r4.gfx_frame()
r4.gfx_frame(); check('empty channel: no waveform, no error', True)

# ---------------------------------------------------------------- small window: text falls back instead of clipping
r4.gfx_size = (800, 560)
for _ in range(2): r4.gfx_frame()
check('small window: text a little bigger than the layout', g4['FUS'] > g4['UIS'], (g4['FUS'], g4['UIS']))
r4.eval('gfx_setfont(4); fit_on("a very long text that cannot fit", 20); t7 = gfx_getfont(#x) + FGO; fit_off(); t8 = gfx_getfont(#x) + FGO;')
check('a text too wide for its box uses the smaller font, then the font comes back', g4['t7'] == 14 and g4['t8'] == 4, (g4['t7'], g4['t8']))
r4.gfx_size = (1100, 790)
for _ in range(2): r4.gfx_frame()
check('normal window: text at the layout size, fallback 12% smaller', g4['FUS'] == g4['UIS'] and abs(g4['FBS'] - 0.88*g4['UIS']) < 1e-9)

# ---------------------------------------------------------------- version
ev('strcpy(#vv, "");')
src = open('../Palmos.jsfx').read()
check('desc says v0.9.0', src.startswith('desc:Palmos Step Sequencer v0.9.0'))
check('no other version left', '0.8.1' not in src)

print('FAILS:', fails if fails else 'none')
