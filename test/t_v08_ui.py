import eel
SR = 44100
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def click(rt, x, y, cap=1):
    rt.gfx_frame(x, y, cap); rt.gfx_frame(x, y, 0)
hint = lambda rt: rt.gets(rt.named_id('#hint'))
rt = eel.Runtime('../Palmos.jsfx', SR); rt.keyq = []; rt.run('init'); rt.run('slider'); rt.process(4, 256, play=False)
M = rt.mem; g = rt.g
for _ in range(2): rt.gfx_frame()
print('UIS', g['UIS'], 'size', rt.gfx_size)
HY = 62 + 11
rt.gfx_frame(290, HY); check('PATTERN button tooltip', hint(rt).startswith('PATTERN presets'), hint(rt)[:40])
rt.img.save('v08_header.png')
# footer buttons
fy = 790 - 12
ubx = 1100 - 12 - 124 - 118
rt.gfx_frame(ubx + 27, fy); check('UNDO tooltip', hint(rt).startswith('UNDO'), hint(rt)[:50])
rt.eval('stp(0, 1)[0] = 1; changed();')
for _ in range(12): rt.gfx_frame()
click(rt, ubx + 27, fy)
for _ in range(2): rt.gfx_frame()
check('UNDO button undoes', M[4000 + 12] == 0)
click(rt, ubx + 58 + 27, fy)
for _ in range(2): rt.gfx_frame()
check('REDO button redoes', M[4000 + 12] == 1)
rt.gfx_frame(ubx + 27, fy); rt.img.save('v08_footer.png')
# sound tab of the kick (built-in): > steps to Kick Punch and auditions
rt.eval('GLB[G_SELCH] = 0; sel_sync = 1;'); rt.gfx_frame()
bx0 = 12 + 14; by0 = 790 - 290 - 24 + 31
click(rt, bx0 + 22 + 10, by0 + 10)
check('> picks the next built-in (Kick Punch) and plays it', M[1000 + 20] == 7 and rt.gets(200) == 'Kick Punch' and g['aud_req'] == 1, (M[1020], rt.gets(200), g['aud_req']))
click(rt, bx0 + 10, by0 + 10)
check('< goes back to Kick', M[1000 + 20] == 1 and rt.gets(200) == 'Kick')
rt.menu_answers = [2 + 15]          # list: header + 808 Punch is the 16th sound
click(rt, bx0 + 90, by0 + 10)
check('click on the name: list, 808 Punch chosen', M[1020] == 16 and M[1000 + 50] == 1, (M[1020], M[1050]))
rt.gfx_frame(bx0 + 90, by0 + 10); rt.img.save('v08_soundtab.png')
rt.eval('assign_file(1, "C:/samples/my snare.wav");'); rt.eval('GLB[G_SELCH] = 1; sel_sync = 1;'); rt.gfx_frame()
rt.gfx_frame(12 + 420 - 236 + 30, by0 + 10); rt.img.save('v08_soundtab_file.png')
check('file channel shows BUILT-IN button', 'built-in sounds' in hint(rt), hint(rt)[:50])
# save dialog
rt.eval('lib_ent = 3; strcpy(#lname, "My trap 1");'); rt.gfx_frame(); rt.img.save('v08_dialog.png')
rt.keyq = [27]; rt.gfx_frame(); check('Esc closes the name box', g['lib_ent'] == 0)
# help pages
for pg in (0, 1, 5):
    rt.eval(f'help_open = 1; help_page = {pg};'); rt.gfx_frame(); rt.img.save(f'v08_help{pg}.png')
rt.eval('help_open = 0;')
print('FAILS:', fails)
