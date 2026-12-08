import eel
rt = eel.Runtime('../Palmos.jsfx', 44100)
rt.run('init'); rt.run('slider'); rt.process(8, 256, play=False)
M = rt.mem; g = rt.g
rt.gfx_frame(); rt.gfx_frame()
def geo():
    gx = g['PADX'] + g['NAMEW'] + 8; sw = (g['gfx_w'] - gx - g['PADX'])/16
    return gx, sw, g['rack_ry'], g['ROWS']
def step_xy(c, s):
    gx, sw, ry, R = geo(); return gx + s*sw + sw/2, ry + c*R + 10
def click(x, y, cap=1, wheel=0):
    rt.gfx_frame(x, y, cap, wheel); rt.gfx_frame(x, y, 0, 0)
stp = lambda c, s: 4000 + (c*128 + s)*12
cel = lambda c, s, k: 60000 + ((c*128 + s)*16 + k)*5
def idle(n=15):
    for _ in range(n): rt.gfx_frame(5, 5, 0, 0)

x, y = step_xy(0, 4); click(x, y)
print('1 click kick s5   -> on', M[stp(0, 4)], 'selected', M[6], M[7])
x, y = step_xy(3, 2); rt.gfx_frame(x, y, 0, -120); rt.gfx_frame(x, y, 0, -120)
print('2 wheel DOWN x2 hat s3 -> n', M[stp(3, 2) + 1])
x, y = step_xy(0, 4); rt.gfx_frame(x, y, 4, 120)
print('3 ctrl+wheel kick  -> span', M[stp(0, 4) + 2])
rt.gfx_frame(x, y, 0, 120); rt.gfx_frame(x, y, 0, 120)   # wheel up on a 1-hit step: stays 1
print('  wheel up on 1    -> n', M[stp(0, 4) + 1])
# select hat step 13 then click "peak" shape in pitch lane
x, y = step_xy(3, 12); click(x, y)
print('4 select hat s13   -> sel', M[6], M[7])
idle(2)
# find pitch lane shape icons: lx = PADX+430+14 ; pitch lane y computed: reproduce layout
by = g['gfx_h'] - g['BOTH'] - g['FOOT']; ex = g['PADX'] + 430; ew = g['gfx_w'] - 2*g['PADX'] - 430
ly0 = by + 86 + 16; LH = (g['BOTH'] - (ly0 - by) - 10 - 15)/4
lx = ex + 14
pitch_ly = ly0 + (LH + 5)
peak_x = lx + 2*24.5 + 11; peak_y = pitch_ly + 18 + 7
click(peak_x, peak_y)
print('5 peak shape pitch -> ', [M[cel(3, 12, k) + 2] for k in range(4)], 'shape code', M[stp(3, 12) + 7])
# drag in velocity lane: set all to top
bx = ex + 190; bw = ew - 190 - 14
vel_ly = ly0
rt.gfx_frame(bx + 2, vel_ly + 2, 1, 0)
rt.gfx_frame(bx + bw - 2, vel_ly + 2, 1, 0)
rt.gfx_frame(bx + bw - 2, vel_ly + 2, 0, 0)
print('6 vel lane drag    -> ', [round(M[cel(3, 12, k) + 1], 2) for k in range(4)], 'shape code', M[stp(3, 12) + 7])
# wheel up on that roll: 4 -> 5 hits, pitch peak re-applied
x, y = step_xy(3, 12); rt.gfx_frame(x, y, 0, -120)
print('7 wheel roll 4->5  -> pitches', [M[cel(3, 12, k) + 2] for k in range(5)])
# knob: cutoff of selected channel (hat) drag up 60px from min
kx = g['PADX'] + 8; ky = by + 52 + 52 + 6
M[1000 + 3*64 + 5] = 0.5
rt.gfx_frame(kx + 30, ky + 15, 1, 0); rt.gfx_frame(kx + 30, ky - 25, 1, 0); rt.gfx_frame(kx + 30, ky - 25, 0, 0)
print('8 cutoff knob drag -> ', round(M[1000 + 3*64 + 5], 3), ' slider6 synced:', round(g['slider6'], 3))
# right-drag erase hats 1..4
x1, y1 = step_xy(3, 0); x2, _ = step_xy(3, 4)
rt.gfx_frame(x1, y1, 2, 0); rt.gfx_frame((x1 + x2)/2, y1, 2, 0); rt.gfx_frame(x2, y1, 2, 0); rt.gfx_frame(x2, y1, 0, 0)
print('9 right-drag erase -> hats on', [int(M[stp(3, s)]) for s in range(0, 6)])
# undo point after idle
before = rt.sliderchanges.count(-1.0); idle(15)
print('10 undo points     -> ', rt.sliderchanges.count(-1.0) - before)
# channel menu: duplicate hat (item 22)
nm_x = g['PADX'] + 120; _, nm_y = step_xy(3, 0)
rt.menu_answers = [23]; rt.gfx_frame(nm_x, nm_y, 2, 0); rt.gfx_frame(nm_x, nm_y, 0, 0)
print('11 duplicate hat   -> nch', M[0], [rt.strings.get(200 + c) for c in range(int(M[0]))], 'slots', [int(M[3400 + c]) for c in range(int(M[0]))])
rt.process(3, 256, play=False)
print('   dup slot frames', M[3500 + int(M[3404])*4 + 2])
# move dup down (25) then delete it (26)
_, y4 = step_xy(4, 0)
rt.menu_answers = [30]; rt.gfx_frame(nm_x, y4, 2, 0); rt.gfx_frame(nm_x, y4, 0, 0)
print('12 move down       -> ', [rt.strings.get(200 + c) for c in range(int(M[0]))])
_, y5 = step_xy(5, 0)
rt.menu_answers = [31]; rt.gfx_frame(nm_x, y5, 2, 0); rt.gfx_frame(nm_x, y5, 0, 0)
print('13 delete          -> ', [rt.strings.get(200 + c) for c in range(int(M[0]))])
# + CHANNEL -> MIDI out
rt.menu_answers = [2]; bx2 = g['gfx_w'] - g['PADX'] - 40
rt.gfx_frame(bx2, 33, 1, 0); rt.gfx_frame(bx2, 33, 0, 0)
c = int(M[0]) - 1
print('14 add MIDI ch     -> ', rt.strings.get(200 + c), 'mode', M[1000 + c*64])
# channel menu: built-in 808 on new channel (item 8), length 12 (item 11), choke 2 (item 19)
_, yc = step_xy(c, 0)
for a in (8, 11, 19):
    rt.menu_answers = [a]; rt.gfx_frame(nm_x, yc, 2, 0); rt.gfx_frame(nm_x, yc, 0, 0)
print('15 menu builtin/len/choke ->', rt.strings.get(200 + c), 'len', M[1000 + c*64 + 14], 'choke', M[1000 + c*64 + 9], 'mode', M[1000 + c*64])
print('menu text sample:', rt.menus[0][:160])
rt.gfx_frame(); rt.img.save('ui2.png')
print('divzero', rt.divzero)
