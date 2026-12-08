import eel, os, wave, struct
SR = 44100
CH = lambda c: 1000 + c*64
STP = lambda c, s: 4000 + (c*128 + s)*12
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def click(rt, x, y, cap=1):
    rt.gfx_frame(x, y, cap); rt.gfx_frame(x, y, 0)
hint = lambda rt: rt.gets(rt.named_id('#hint'))

rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.process(4, 256, play=False)
M = rt.mem; g = rt.g
for _ in range(2): rt.gfx_frame()
HY = 62 + 11
# FILL button
click(rt, 536, HY)
check('FILL button turns the Fill parameter on', g['slider10'] == 1 and len(rt.sliderchanges) > 0)
rt.gfx_frame(536, HY); check('FILL tooltip', hint(rt).startswith('FILL:'), hint(rt)[:50])
click(rt, 536, HY); check('FILL button off again', g['slider10'] == 0)
# groove box: choose MPC 58 (3rd item) -> amount jumps to 100
gx = 668
rt.menu_answers = [3]; click(rt, gx + 50, 35)
check('GROOVE menu: MPC 58% chosen, amount set to 100%', M[42] == 2 and g['slider1'] == 100, f"{M[42]} {g['slider1']}")
rt.gfx_frame(gx + 50, 35, 0, wheel=-120)
check('GROOVE wheel: amount 99%', g['slider1'] == 99)
rt.gfx_frame(gx + 50, 35); check('GROOVE tooltip names the groove', 'MPC 58%' in hint(rt), hint(rt)[:60])
rt.gfx_frame(gx + 50, 35, 2); rt.gfx_frame(gx + 50, 35, 0)
rt.keyq = [ord(c) for c in '40'] + [13]; rt.gfx_frame(5, 5)
check('GROOVE right-click: type 40', g['slider1'] == 40, str(g['slider1']))
rt.img.save('v07_top.png')
# graph lanes: DECAY on the hat, drag sets per-step overrides
M[6] = 3; rt.gfx_frame()
click(rt, 22 + 4*39.67 + 20, 408 + 11)
check('graph lane DECAY selected', M[18] == 4)
x7 = g['rk_gx0'] + 6.5*g['rk_sw']; gy = 378 + 6; gh = 88 - 12
rt.gfx_frame(x7, gy + gh*0.7, 0); rt.gfx_frame(x7, gy + gh*0.7, 1); rt.gfx_frame(x7, gy + gh*0.7, 0)
d = rt.eval(f'st_decg({STP(3, 6)})')
check('graph drag sets the step DECAY', 0.2 < d < 0.4, f'{d:.3f}')
rt.img.save('v07_graph_decay.png')
rt.clock += 1
rt.gfx_frame(x7, gy + gh*0.7, 1); rt.gfx_frame(x7, gy + gh*0.7, 0); rt.gfx_frame(x7, gy + gh*0.7, 1); rt.gfx_frame(x7, gy + gh*0.7, 0)
check('graph double-click: back to the channel decay', rt.eval(f'st_decg({STP(3, 6)})') == -1)
# START lane
rt.clock += 1
click(rt, 22 + 5*39.67 + 20, 408 + 11)
rt.clock += 1
rt.gfx_frame(x7, gy + gh*0.5, 0); rt.gfx_frame(x7, gy + gh*0.5, 1); rt.gfx_frame(x7, gy + gh*0.5, 0)
check('graph START lane sets the step start', 0.4 < rt.eval(f'st_stag({STP(3, 6)})') < 0.6, str(rt.eval(f'st_stag({STP(3, 6)})')))
# PITCH lane: key row
M[6] = 5; click(rt, 22 + 1*39.67 + 20, 408 + 11)
rt.menu_answers = [10]; click(rt, 40, 436 + 11)
check('KEY dropdown: A', M[40] == 9)
rt.menu_answers = [3]; click(rt, 105, 436 + 11)
check('SCALE dropdown: Minor', M[41] == 2)
rt.gfx_frame(5, 5); rt.img.save('v07_graph_pitch.png')
check('808 SNAP shown on', M[CH(5) + 50] == 1)
# step editor (single hit): DECAY / START boxes
M[6] = 1; M[7] = 8; rt.gfx_frame()
sx = 12 + 430 + 14
rt.gfx_frame(sx + 424 + 45, 476 + 104 + 13, 0, wheel=-120)
check('step DECAY box: wheel sets an override for this step only', 0.9 < rt.eval(f'st_decg({STP(1, 8)})') < 1.0, str(rt.eval(f'st_decg({STP(1, 8)})')))
rt.gfx_frame(sx + 424 + 45, 476 + 104 + 13, 2); rt.gfx_frame(sx + 424 + 45, 476 + 104 + 13, 0)
check('step DECAY: right-click resets to the channel', rt.eval(f'st_decg({STP(1, 8)})') == -1)
rt.img.save('v07_step.png')
# COND dropdown has FILL
rt.menu_answers = [14]; click(rt, sx + 86 + 86 + 84 + 50 + 50 + 28, 476 + 50 + 11)
check('COND menu: FILL', M[STP(1, 8) + 9] == 100, str(M[STP(1, 8) + 9]))
# round robin: drop two files on take 2 of the snare
os.makedirs('rr_wav', exist_ok=True)
def wav(name, level, n=3000):
    path = os.path.abspath(f'rr_wav/{name}.wav')
    w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(struct.pack('<%dh' % n, *([int(level*32767)]*n))); w.close(); return path
p2, p3 = wav('sn2', 0.3), wav('sn3', 0.4)
M[24] = 0; rt.gfx_frame()
rx, ry = 12 + 14 + 1*70 + 30, 476 + 56 + 58 + 56 + 32 + 14 + 12
rt.gfx_frame(rx, ry)
rt.dropfiles = [p2, p3]; rt.gfx_frame(rx, ry)
check('drop 2 files on "take 2": two takes added', M[761701] == 2 and rt.gets(703) == p2 and rt.gets(704) == p3, f'{M[761701]} {rt.gets(703)[-8:]}')
rt.process(10, 256, play=False); rt.gfx_frame(5, 5)
rt.img.save('v07_rr.png')
rt.gfx_frame(12 + 14 + 2*70 + 30, ry, 2); rt.gfx_frame(12 + 14 + 2*70 + 30, ry, 0)
check('right-click take 3: removed', M[761701] == 1)
click(rt, 12 + 14 + 4*70 + 80, ry)
check('RANDOM order', M[CH(1) + 48] == 1)
# SONG strip
click(rt, 560 + 25, HY)
check('SONG button shows the arrangement', M[39] == 1)
click(rt, 130 + 31, 408 + 11)          # + ADD (pattern A)
rt.eval('pat_select(1); pat_switch(1);'); rt.gfx_frame()
click(rt, 130 + 31, 408 + 11); click(rt, 130 + 31, 408 + 11)
check('+ ADD three blocks (A, B, B)', M[38] == 3 and [int(rt.eval(f'song_ent_ui({i}, 0)')) for i in range(3)] == [0, 1, 1], str(M[38]))
bx = g['rk_gx'] + g['rk_gw']*0.5
rt.gfx_frame(bx, 378 + 40, 0, wheel=120)
check('wheel on a block: repeats 2', rt.eval('song_ent_ui(1, 1)') == 2 or rt.eval('song_ent_ui(2, 1)') == 2)
rt.menu_answers = [25]; rt.gfx_frame(bx, 378 + 40, 2); rt.gfx_frame(bx, 378 + 40, 0)
check('right-click a block: fill on the last time', rt.eval('song_ent_ui(1, 2)') + rt.eval('song_ent_ui(2, 2)') == 1)
click(rt, 22 + 52, 408 + 11)
check('SONG MODE on', M[37] == 1)
out = rt.process(60, 512, play=True, tempo=140)
check('song plays (audio finite)', all(a == a and abs(a) < 4 for a, _ in out))
rt.gfx_frame(5, 5); rt.img.save('v07_song.png')
rt.menu_answers = [3]; click(rt, 1088 - 64 - 96 - 76 - 84 + 38, HY)
check('EXPORT menu: song item', g['export_req'] == 3, str(g['export_req']))
click(rt, 856 + 34, HY)
check('GRAPH button brings the graph back', M[39] == 0 and M[17] == 1)
# help page
g['help_open'] = 1; g['help_page'] = 5; rt.gfx_frame(5, 5); rt.img.save('v07_help_patterns.png')
check('help page fits', g['help_n'] < 30, str(g['help_n']))
g['help_page'] = 3; rt.gfx_frame(5, 5); check('help sound page fits', g['help_n'] < 30, str(g['help_n'])); rt.img.save('v07_help_sound.png')
g['help_open'] = 0
print('\nFAILS:', fails if fails else 'none')
