import eel, os, shutil, re
from lupa import LuaRuntime
SR = 44100
CH = lambda c: 1000 + c*64
STP = lambda c, s: 4000 + (c*128 + s)*12
CEL = lambda c, s, k=0: 60000 + ((c*128 + s)*16 + k)*5
fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name, info)
    if not ok: fails.append(name)
def new(gm=None):
    rt = eel.Runtime('../Palmos.jsfx', SR, gm); rt.keyq = []
    rt.run('init'); rt.run('slider'); rt.gfx_frame(); return rt
def settle(rt, n=12, hook=None):
    for _ in range(n):
        if hook: hook()
        rt.gfx_frame()
def on_steps(rt, c, n=32): return [s for s in range(n) if rt.mem.get(STP(c, s), 0)]
def chan(rt, name):
    for c in range(int(rt.mem[0])):
        if rt.gets(200 + c).lower() == name.lower(): return c
    return -1
def pattern_dump(rt):
    out = {}
    for c in range(int(rt.mem[0])):
        out[rt.gets(200 + c)] = [(s, rt.mem[STP(c, s) + 1], round(rt.mem[CEL(c, s) + 1], 4), rt.mem[CEL(c, s) + 2], rt.mem[STP(c, s) + 8])
                                 for s in range(64) if rt.mem.get(STP(c, s), 0)]
    return out

# ------------------------------------------------------------ factory patterns on the default kit
rt = new()
for fid in range(1, 13):
    rt.eval(f'fac_apply({fid});'); settle(rt, 2)
    d = pattern_dump(rt)
    nm = rt.gets(rt.named_id('#fnm'))
    tot = sum(len(v) for v in d.values())
    check(f'factory {fid:2d} {nm:32s} {int(rt.mem[0])} ch, {tot} hits, bars {int(rt.mem[5])}', tot > 8 and rt.mem[0] <= 7)
rt.eval('fac_apply(1);'); settle(rt, 2)
check('trap basic: kick 0 7 10, clap 8', on_steps(rt, chan(rt, 'Kick')) == [0, 7, 10] and on_steps(rt, chan(rt, 'Clap')) == [8])
h = chan(rt, 'Hat')
check('trap basic: hat triplet roll on step 14', rt.mem[STP(h, 14) + 1] == 3, rt.mem[STP(h, 14) + 1])
rt.eval('fac_apply(2);'); settle(rt, 2)
b = chan(rt, '808')
check('bounce: 808 pitches + slide', [rt.mem[CEL(b, s) + 2] for s in (0, 3, 10, 13)] == [0, 0, 3, 5] and rt.mem[STP(b, 13) + 8] == 1)
check('bounce: other channels cleared (snare empty)', on_steps(rt, chan(rt, 'Snare')) == [])
rt.eval('fac_apply(4);'); settle(rt, 2)
check('drill: 2 bars, 808 -2 on step 18', rt.mem[5] == 2 and rt.mem[CEL(chan(rt, '808'), 18) + 2] == -2)
rt.eval('fac_apply(11);'); settle(rt, 2)
cb = chan(rt, 'Cowbell')
check('phonk adds a Cowbell channel with the built-in cowbell', cb >= 0 and rt.mem[CH(cb) + 20] == 18 and on_steps(rt, cb)[:3] == [0, 3, 6])
key8 = chan(rt, 'Kick')
key(rt := rt, ) if False else None
n0 = int(rt.mem[0])
rt.keyq.append(26); settle(rt, 3)
check('UNDO takes the factory pattern back (cowbell channel gone)', int(rt.mem[0]) == n0 - 1, (n0, rt.mem[0]))

# a kit with only a kick: the missing sounds are added as built-ins
rt = new()
for c in (5, 4, 3, 2, 1): rt.eval(f'del_channel({c});')
rt.eval('fac_apply(1);'); settle(rt, 2)
names = [rt.gets(200 + c) for c in range(int(rt.mem[0]))]
check('missing channels added: kick kit -> + snare clap hat 808', names == ['Kick', 'Snare', 'Clap', 'Hat', '808'], names)
# user channels named differently are found by role ("BD_hard" = kick, "OH" = open hat)
rt = new()
rt.eval('strcpy(200, "BD_hard"); assign_file(0, "x/BD_hard.wav"); strcpy(204, "OH crash");')
rt.eval('assign_file(4, "x/OH crash.wav");')
rt.eval('fac_apply(2);'); settle(rt, 2)
check('role match: BD_hard gets the kick, OH gets the open hat', on_steps(rt, 0) == [0, 3, 10, 13] and on_steps(rt, 4) == [6] and rt.mem[0] == 6)

# ------------------------------------------------------------ my library: save, change, load
rt = new()
rt.eval('fac_apply(3);'); settle(rt, 2)
before = pattern_dump(rt)
rt.eval('strcpy(#t, "Rolls 1"); ok = lib_save(4, #t);')
check('save into slot 5', rt.g['ok'] == 1 and rt.eval('lib_used(4);') == 1)
rt.eval('lib_name(4, #t);'); check('  name stored', rt.gets(rt.named_id('#t')) == 'Rolls 1')
rt.eval('fac_apply(8);'); settle(rt, 2)
rt.eval('lib_load(4);'); settle(rt, 2)
after = pattern_dump(rt)
check('load brings back exactly the saved pattern', after == before and rt.mem[5] == 2)
# another grid: 1/8 keeps the steps that fall on the grid
rt.eval('GLB[G_RES] = 8; update_geom(); lib_load(4);'); settle(rt, 2)
k = chan(rt, 'Kick')
check('1/8 grid: kick steps remapped by time (0, 5, 8, 11.5->dropped)', on_steps(rt, k) == [0, 5, 8], on_steps(rt, k))
rt.eval('GLB[G_RES] = 16; update_geom();')
# delete
rt.eval('lib_delete(4);')
check('delete leaves a dated empty slot', rt.eval('lib_used(4);') == 0 and rt.mem[50000000 + 4*30000 + 1] > 0)
# too big: 32 channels full of 16-hit rolls do not fit
rt = new()
rt.eval('i = 6; loop(26, add_channel(); i += 1; ); c = 0; loop(32, s = 0; loop(64, stp(c, s)[0] = 1; step_set_n(c, s, 16); s += 1; ); c += 1; );')
check('a pattern too big for a slot is refused', rt.eval('strcpy(#t, "big"); lib_save(0, #t);') == 0 and rt.eval('lib_used(0);') == 0)

# ------------------------------------------------------------ the library travels with the project (v7)
rt = new()
rt.eval('fac_apply(6); strcpy(#t, "plugg mine"); lib_save(2, #t);')
data = rt.serialize_write()
rt2 = new(); rt2.serialize_read(data); settle(rt2, 2)
rt2.eval('lib_name(2, #t);')
check('library saved in the project', rt2.eval('lib_used(2);') == 1 and rt2.gets(rt2.named_id('#t')) == 'plugg mine')
# a v0.7.0 project: no library, 808 marked F# -> C
old = eel.Runtime('fixtures/Palmos_v0.7.0.jsfx', SR); old.run('init'); old.run('slider')
odata = old.serialize_write()
rt3 = new(); rt3.serialize_read(odata); settle(rt3, 2)
check('v0.7.0 project loads: library empty, 808 root fixed to C', all(rt3.eval(f'lib_used({i});') == 0 for i in range(24)) and rt3.mem[CH(5) + 49] == 0, rt3.mem[CH(5) + 49])

# ------------------------------------------------------------ disk library through the helper (shared gmem)
res = '/tmp/palmos_res'; shutil.rmtree(res, ignore_errors=True); os.makedirs(res)
G = {}
def mk_helper():
    lua = LuaRuntime(unpack_returned_tuples=True)
    st = {'deferred': None, 'atexit': None}
    api = {
        'gmem_attach': lambda ns: None,
        'gmem_read': lambda i: float(G.get(int(i), 0.0)), 'gmem_write': lambda i, v: G.__setitem__(int(i), float(v)),
        'GetResourcePath': lambda: res,
        'RecursiveCreateDirectory': lambda p, i: os.makedirs(p, exist_ok=True) or 1,
        'get_action_context': lambda: (False, '', 0, 1), 'SetToggleCommandState': lambda *a: None, 'RefreshToolbar2': lambda *a: None,
        'defer': lambda f: st.__setitem__('deferred', f), 'atexit': lambda f: st.__setitem__('atexit', f),
    }
    lua.globals().reaper = lua.table_from(api)
    lua.execute(open('../Palmos_Helper.lua').read())
    return st
hp = mk_helper()
tick = lambda: hp['deferred']()
a = new(G); settle(a, 4, tick)
check('helper running and library ready', a.g['helper_on'] == 1 and G.get(300000) == 1)
a.eval('fac_apply(5); strcpy(#t, "rage A"); lib_save(0, #t);'); settle(a, 20, tick)
txt = open(res + '/Data/Palmos/library.txt').read() if os.path.exists(res + '/Data/Palmos/library.txt') else ''
check('saved slot written to Data/Palmos/library.txt', txt.count('\nslot 0 ') == 1, txt[:80])
# a second Palmos (another project) gets it while the helper runs
b2 = new(G); settle(b2, 20, tick)
b2.eval('lib_name(0, #t);')
check('another instance receives the slot', b2.eval('lib_used(0);') == 1 and b2.gets(b2.named_id('#t')) == 'rage A')
b2.eval('lib_load(0);'); settle(b2, 2, tick)
a.eval('fac_apply(5);')
check('  and loads the same pattern', pattern_dump(b2) == pattern_dump(a))
# REAPER restarted: new gmem, helper reads the file, a fresh instance gets the slot
hp['atexit'](); G.clear()
hp = mk_helper(); tick = lambda: hp['deferred']()
c3 = new(G); settle(c3, 20, tick)
check('after a restart the library comes back from disk', c3.eval('lib_used(0);') == 1)
# delete in one instance -> gone everywhere, also on disk
c3.eval('lib_delete(0);'); settle(c3, 20, tick); settle(b2, 20, tick)
txt = open(res + '/Data/Palmos/library.txt').read()
m = re.findall(r'slot 0 (\S+) ', txt)
check('a delete reaches the other instance and the file', b2.eval('lib_used(0);') == 0 and m == ['0'], (b2.eval('lib_used(0);'), m))
# saved while the helper was off -> pushed when it starts
hp['atexit']()
d4 = new(G); settle(d4, 60)
check('helper stopped: helper_on goes off', d4.g['helper_on'] == 0)
d4.eval('fac_apply(7); strcpy(#t, "offline one"); lib_save(7, #t);')
hp = mk_helper(); tick = lambda: hp['deferred']()
settle(d4, 20, tick)
txt = open(res + '/Data/Palmos/library.txt').read()
check('slot saved offline goes to disk when the helper starts', '\nslot 7 ' in txt)

# ------------------------------------------------------------ the UI: PATTERN button -> save -> name box -> Enter
rt = new()
UIS = rt.g['UIS']; gx = rt.g['rk_gx']; hy = rt.g['TOPH'] + 8*UIS
rt.menu_answers = [2 + 12 + 24 + 3]               # "Save pattern A to my library" -> slot 4
rt.gfx_frame(gx + 10*UIS, hy + 10*UIS, 1); rt.gfx_frame(gx + 10*UIS, hy + 10*UIS, 0)
check('PATTERN button opens the menu, save opens the name box', rt.g['lib_ent'] == 4 and 'Factory patterns' in rt.menus[-1], rt.g['lib_ent'])
rt.eval('strcpy(#lname, "");')
for ch in 'my beat': rt.keyq.append(ord(ch))
rt.keyq.append(13); settle(rt, 3)
rt.eval('lib_name(3, #t);')
check('typed name + Enter saves into slot 4', rt.eval('lib_used(3);') == 1 and rt.gets(rt.named_id('#t')) == 'my beat' and rt.g['lib_ent'] == 0)
rt.menu_answers = [3]                              # factory #2
rt.gfx_frame(gx + 10*UIS, hy + 10*UIS, 1); rt.gfx_frame(gx + 10*UIS, hy + 10*UIS, 0)
check('factory pick from the menu loads it', on_steps(rt, chan(rt, 'Kick')) == [0, 3, 10, 13])
print('FAILS:', fails)
