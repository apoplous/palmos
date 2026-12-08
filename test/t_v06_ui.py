import eel
SR = 44100
CH = lambda c: 1000 + c*64
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def click(rt, x, y, n=1):
    rt.gfx_frame(x, y, 1); rt.gfx_frame(x, y, 0)

rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.process(4, 256, play=False)
M = rt.mem; g = rt.g
for _ in range(2): rt.gfx_frame()
X0, Y0 = 12, 790 - 290 - 24          # channel panel origin
# select the 808 (channel 5) by clicking its name
click(rt, 100, int(g['rack_ry'] + 5*g['ROWS'] + 10))
check('808 selected', M[6] == 5, str(M[6]))
rt.img.save('v06_sound.png')
# FX tab
click(rt, X0 + 420 - 192 + 90, Y0 + 19)
check('FX tab opens', M[24] == 1)
rt.gfx_frame(5, 5); rt.img.save('v06_fx_808.png')
# EQ: drag the low-mid dot up and right
gx, gy, gw, gh = X0 + 12, Y0 + 52, 420 - 24, 92
import math
ex = lambda f: gx + gw*math.log(f/20)/math.log(1000)
ey = lambda db: gy + gh*0.5 - db*(gh*0.5 - 7)/18
b = CH(5)
x0, y0 = ex(M[b + 38]), ey(M[b + 39])
rt.gfx_frame(x0, y0, 0); rt.gfx_frame(x0, y0, 1)
for k in range(1, 6): rt.gfx_frame(x0 + 8*k, y0 - 5*k, 1)
rt.gfx_frame(x0 + 40, y0 - 25, 0)
check('EQ drag: low mid moved up in frequency and boosted', M[b + 38] > 500 and M[b + 39] > 5, f"{M[b+38]:.0f} Hz {M[b+39]:.1f} dB")
xq, yq = ex(M[b + 38]), ey(M[b + 39])
q0 = M[b + 40]; rt.gfx_frame(xq, yq, 0, wheel=120)
check('EQ wheel on a mid dot changes Q', M[b + 40] > q0, f'{q0} -> {M[b+40]:.2f}')
rt.gfx_frame(xq, yq, 0); hint = rt.gets(rt.named_id('#hint'))
check('EQ hover readout + hint', 'LOW MID' in hint and 'Q' in hint, hint[:80])
# drag the high-cut dot left
x5 = ex(M[b + 46]); y5 = ey(0)
rt.gfx_frame(x5, y5, 0); rt.gfx_frame(x5, y5, 1); rt.gfx_frame(x5 - 60, y5, 1); rt.gfx_frame(x5 - 60, y5, 0)
check('EQ high cut moved down', M[b + 46] < 12000, f'{M[b+46]:.0f}')
# low shelf boost with the wheel
x1, y1 = ex(M[b + 36]), ey(M[b + 37])
rt.gfx_frame(x1, y1, 0, wheel=120); rt.gfx_frame(x1, y1, 0, wheel=120)
check('EQ wheel on the low shelf = +1 dB', abs(M[b + 37] - 1.0) < 1e-9, str(M[b + 37]))
# knobs: drive
kx, ky = X0 + 8, Y0 + 150
rt.gfx_frame(kx + 31, ky + 15, 0); rt.gfx_frame(kx + 31, ky + 15, 1)
for k in range(1, 6): rt.gfx_frame(kx + 31, ky + 15 - 8*k, 1)
rt.gfx_frame(kx + 31, ky + 15 - 40, 0)
check('DRIVE knob drag', M[b + 29] > 0.1, f'{M[b+29]:.2f}')
rt.gfx_frame(kx + 31, ky + 15); hint = rt.gets(rt.named_id('#hint'))
check('DRIVE tooltip text', hint.startswith('DRIVE: analog') and 'DRIVE:' in hint.split('   -   ')[1], hint[:90])
# sidechain picker: choose Kick (menu item 2)
rt.menu_answers = [2]; click(rt, kx + 3*62 + 31, ky + 14)
check('SIDECHAIN picker -> Kick', M[b + 32] == 1, str(M[b + 32]))
# threshold / ratio typed
rt.gfx_frame(kx + 62 + 31, ky + 15, 2); rt.gfx_frame(kx + 62 + 31, ky + 15, 0)
rt.keyq = [ord(ch) for ch in '-24'] + [13]; rt.gfx_frame(5, 5)
check('THRESH typed -24', abs(M[b + 30] + 24) < 1e-9, str(M[b + 30]))
rt.gfx_frame(kx + 2*62 + 31, ky + 15, 2); rt.gfx_frame(kx + 2*62 + 31, ky + 15, 0)
rt.keyq = [ord(ch) for ch in '8'] + [13]; rt.gfx_frame(5, 5)
check('RATIO typed 8 -> 8:1', abs(1 + 19*M[b + 31]**2 - 8) < 0.01, f'{1 + 19*M[b+31]**2:.2f}')
# sends + humanize
rt.gfx_frame(kx + 4*62 + 31, ky + 15, 0, wheel=120)
check('REVERB send wheel', M[b + 33] > 0, str(M[b + 33]))
rt.gfx_frame(kx + 31, ky + 52 + 6 + 15, 0, wheel=120)
check('HUMANIZE wheel', M[b + 28] > 0, str(M[b + 28]))
# run audio a little with these settings: sidechain on 808 etc.
out = rt.process(40, 256, play=True)
check('audio with 808 FX + sidechain is finite', all(abs(a) < 4 and a == a for a, _ in out), f'peak {max(abs(a) for a,_ in out):.2f}')
rt.gfx_frame(5, 5); rt.img.save('v06_fx_808b.png')
# bypass toggle
click(rt, kx + 3*62 + 6 + 40, ky + 58 + 6 + 10)
check('BYPASS FX toggle', M[b + 47] == 1)
click(rt, kx + 3*62 + 6 + 40, ky + 58 + 6 + 10)
# SPACE button
click(rt, kx + 5*62 + 4 + 20, ky + 58 + 6 + 10)
check('SPACE button opens the SPACE tab', M[24] == 2)
rt.gfx_frame(5, 5); rt.img.save('v06_space.png')
# space knobs: delay time wheel, ping-pong toggle
skx, sky = X0 + 8, Y0 + 54 + 16 + 52 + 8 + 18
d0 = M[30]; rt.gfx_frame(skx + 31, sky + 15, 0, wheel=120)
check('delay TIME wheel steps one division', M[30] == d0 + 1, f'{d0} -> {M[30]}')
rt.gfx_frame(skx + 31, sky + 15); hint = rt.gets(rt.named_id('#hint'))
check('delay TIME shows note value', '1/4' in hint, hint[:60])
pp0 = M[33]; click(rt, skx + 4*62 + 40, sky - 18 - 2 + 9)
check('PING-PONG toggle', M[33] != pp0)
rt.gfx_frame(skx + 3*62 + 31, sky - 18 - 8 - 52 + 15, 2); rt.gfx_frame(skx + 3*62 + 31, sky - 18 - 8 - 52 + 15, 0)
rt.keyq = [ord(ch) for ch in '60'] + [13]; rt.gfx_frame(5, 5)
check('PRE-DELAY typed 60 ms', M[28] == 60, str(M[28]))
# MIDI out channel: FX tab shows humanize
click(rt, X0 + 420 - 192 + 30, Y0 + 19)        # SOUND
click(rt, X0 + 420 - 156 + 108, Y0 + 32 + 9)    # MIDI OUT
check('mode seg (moved) still works', M[b + 0] == 1)
click(rt, X0 + 420 - 192 + 90, Y0 + 19)        # FX
rt.gfx_frame(5, 5); rt.img.save('v06_fx_midi.png')
click(rt, X0 + 420 - 192 + 30, Y0 + 19); click(rt, X0 + 420 - 156 + 36, Y0 + 32 + 9)
check('back to sampler', M[b + 0] == 0)
# random beat button
before = [M[4000 + (0*128 + s)*12] for s in range(16)] + [M[4000 + (3*128 + s)*12] for s in range(16)]
click(rt, 12 + 56, 54 + 8 + 11)
after = [M[4000 + (0*128 + s)*12] for s in range(16)] + [M[4000 + (3*128 + s)*12] for s in range(16)]
check('RANDOM BEAT button makes a new beat', before != after)
check('RANDOM BEAT creates an undo point', len(rt.sliderchanges) > 0 or g['undo_req'] == 1)
rt.gfx_frame(5, 5); rt.img.save('v06_random.png')
rt.menu_answers = [6]; click(rt, 12 + 125, 54 + 8 + 11)
check('random menu: density busy', M[36] == 2)
M[6] = 0; rt.menu_answers = [9]; click(rt, 12 + 125, 54 + 8 + 11)
check('random menu: Euclid 3/16 on the selected channel', [s for s in range(16) if M[4000 + s*12] > 0.5] == [0, 6, 11], str([s for s in range(16) if M[4000 + s*12] > 0.5]))
click(rt, 12 + 171, 54 + 8 + 11)
check('VARY button runs', True)
# tooltip over the random button
for _ in range(16): rt.gfx_frame(12 + 56, 54 + 8 + 11)
rt.img.save('v06_tip_random.png')
# help page FX & space
g['help_open'] = 1; g['help_page'] = 4; rt.gfx_frame(5, 5); rt.img.save('v06_help_fx.png')
check('help has 7 pages, FX page wraps', g['help_n'] > 10, str(g['help_n']))
g['help_open'] = 0
# channel menu: randomize / vary / move / delete numbering
n0 = M[0]; M[6] = 1
rt.menu_answers = [47]; rt.gfx_frame(100, int(g['rack_ry'] + 1*g['ROWS'] + 10), 2); rt.gfx_frame(100, int(g['rack_ry'] + 1*g['ROWS'] + 10), 0)
check('channel menu: Delete is now item 47 (v0.8: 20 built-in sounds in the menu)', M[0] == n0 - 1, f'{n0} -> {M[0]}')
print('\nFAILS:', fails if fails else 'none')
