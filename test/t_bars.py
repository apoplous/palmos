import eel
rt = eel.Runtime('../Palmos.jsfx', 44100)
rt.run('init'); rt.run('slider')
M = rt.mem; g = rt.g
stp = lambda c, s: 4000 + (c*128 + s)*12
# NO @block calls at all (REAPER stopped): UI must still work and load samples
for _ in range(15): rt.gfx_frame()
print('built-ins loaded from gfx while stopped:', [int(M.get(3500 + j*4 + 2, 0)) for j in range(6)])
def click(x, y, cap=1):
    rt.gfx_frame(x, y, cap, 0); rt.gfx_frame(x, y, 0, 0)
bx = 370
click(bx + 70, 35); click(bx + 70, 35)
print('+ +  -> bars', M[5], 'nsteps', g['nsteps'])
click(bx + 10, 35)
print('-    -> bars', M[5], 'nsteps', g['nsteps'])
click(bx + 101, 35)
print('x2   -> bars', M[5], 'nsteps', g['nsteps'])
click(bx + 10, 35); click(bx + 10, 35); click(bx + 10, 35)
print('- x3 -> bars', M[5], 'nsteps', g['nsteps'])
click(bx + 70, 35); click(bx + 70, 35); click(bx + 70, 35)
print('+ x3 -> bars', M[5], 'nsteps', g['nsteps'], '(data kept in bar 2: kick s16 =', M[stp(0, 16)], ')')
rt.gfx_frame(); rt.img.save('bars4_fit.png')
# zoom: header buttons at right: x = gx + gw - 236 ; gx = 12+214+8 = 234 ; gw = 1080-234-12 = 834
gx_ = 272; gw_ = 1100 - 272 - 12; zx = gx_ + gw_ - 64 - 136; hy = 54 + 8
click(zx + 104 + 5, hy + 10)   # +
print('zoom + -> G_ZOOM', M[15], 'visible cols', g['rack_vcols'])
click(zx + 104 + 5, hy + 10)
print('zoom + -> G_ZOOM', M[15], 'visible cols', g['rack_vcols'])
# scroll with wheel over ruler
rt.gfx_frame(500, hy + 34, 0, -120)
print('wheel ruler -> hscroll', g['hscroll'])
rt.gfx_frame(); rt.img.save('bars4_zoom.png')
# click a step in scrolled view: visible column 0 should be step hscroll
gx = 272; sw = (1100 - 284) / g['rack_vcols']
ry = g['rack_ry']; R = g['ROWS']
before = M[stp(1, int(g['hscroll']))]
click(gx + sw*0.5, ry + 1*R + 8)
print('click first visible snare step', int(g['hscroll']) + 1, ':', before, '->', M[stp(1, int(g['hscroll']))])
# follow playhead: play into bar 3 -> view jumps
rt.process(int((2*4 + 0.5)*60/140*44100/256), 256, tempo=140)
rt.gfx_frame()
print('follow -> hscroll', g['hscroll'], 'cur_qn', round(g['cur_qn'], 2))
click(zx + 62 + 5, hy + 10)
print('FIT -> G_ZOOM', M[15], 'cols', g['rack_vcols'])
