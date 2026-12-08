import json, lupa
from lupa import LuaRuntime
G = {int(k): v for k, v in json.load(open('/tmp/gmem.json'))['gmem'].items()}
lua = LuaRuntime(unpack_returned_tuples=True)
calls = []
state = {'tracks': [], 'deferred': None, 'atexit': None}
class Take:
    def __init__(s, item): s.item = item; s.notes = []; s.ccs = []; s.name = ''
class Item:
    def __init__(s, tr, t0, t1): s.tr = tr; s.t0 = t0; s.t1 = t1; s.take = Take(s)
class Track:
    def __init__(s): s.name = ''; s.items = []
def gmem_read(i): return float(G.get(int(i), 0.0))
def gmem_write(i, v): G[int(i)] = v
TEMPO = 120.0
api = {
 'gmem_attach': lambda ns: calls.append(('attach', ns)),
 'gmem_read': gmem_read, 'gmem_write': gmem_write,
 'GetCursorPosition': lambda: 2.0,
 'TimeMap2_timeToQN': lambda p, t: t*TEMPO/60, 'TimeMap2_QNToTime': lambda p, q: q*60/TEMPO,
 'GetSelectedTrack': lambda p, i: None,
 'CountTracks': lambda p: len(state['tracks']),
 'InsertTrackAtIndex': lambda i, d: state['tracks'].insert(int(i), Track()),
 'GetTrack': lambda p, i: state['tracks'][int(i)],
 'GetMediaTrackInfo_Value': lambda tr, k: state['tracks'].index(tr) + 1,
 'GetSetMediaTrackInfo_String': lambda tr, k, v, s: setattr(tr, 'name', v) or (True, v),
 'CreateNewMIDIItemInProj': lambda tr, t0, t1, q: (tr.items.append(Item(tr, t0, t1)) or tr.items[-1]),
 'GetActiveTake': lambda it: it.take,
 'GetSetMediaItemTakeInfo_String': lambda tk, k, v, s: setattr(tk, 'name', v) or (True, v),
 'MIDI_GetPPQPosFromProjQN': lambda tk, qn: (qn - tk.item.t0*TEMPO/60)*960,
 'MIDI_InsertNote': lambda tk, sel, mut, s, e, ch, p, v, ns: tk.notes.append((s, e, ch, p, v)),
 'MIDI_InsertCC': lambda tk, sel, mut, ppq, msg, ch, a, b: tk.ccs.append((ppq, msg, ch, a, b)),
 'MIDI_Sort': lambda tk: None,
 'Undo_BeginBlock': lambda: None, 'Undo_EndBlock': lambda d, f: calls.append(('undo', d)),
 'PreventUIRefresh': lambda n: None, 'UpdateArrange': lambda: None,
 'GetResourcePath': lambda: '/tmp/palmos_res2', 'RecursiveCreateDirectory': lambda p, i: 1,
 'get_action_context': lambda: (False, '', 0, 12345),
 'SetToggleCommandState': lambda s, c, v: calls.append(('toggle', v)),
 'RefreshToolbar2': lambda s, c: None,
 'defer': lambda f: state.__setitem__('deferred', f),
 'atexit': lambda f: state.__setitem__('atexit', f),
}
lua.globals().reaper = lua.table_from(api)
lua.execute(open('../Palmos_Helper.lua').read())
for _ in range(3): state['deferred']()
print('calls:', calls)
print('ack gmem[6] =', G[6], 'request', G[0], 'heartbeat', G[5])
for tr in state['tracks']:
    it = tr.items[0]
    print(f"  track {tr.name!r:22} item {it.t0:.2f}-{it.t1:.2f}s  notes {len(it.take.notes)}  first {it.take.notes[0] if it.take.notes else None}")
state['atexit']()
print('after stop heartbeat', G[5], calls[-1])
# mode 1 on a fresh run: one item with all notes
G[1] = 1; G[0] = G[0] + 1
state['tracks'].clear()
lua.execute(open('../Palmos_Helper.lua').read())
state['deferred']()
tr = state['tracks'][0]; tk = tr.items[0].take
print('mode 1 -> track', repr(tr.name), 'take', repr(tk.name), 'notes', len(tk.notes), 'channels', sorted(set(n[2] for n in tk.notes)))
