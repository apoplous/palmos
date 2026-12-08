import eel, wave, struct, math
SR = 44100
# make a test stereo wav
w = wave.open('/tmp/test_perc.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
fr = [int(16000*math.sin(2*math.pi*440*i/48000)*math.exp(-i/4000)) for i in range(12000)]
w.writeframes(b''.join(struct.pack('<hh', x, -x) for x in fr)); w.close()

rt = eel.Runtime('../Palmos.jsfx', SR)
rt.run('init'); rt.run('slider')
rt.process(8, 256, play=False)          # loads the 6 built-ins, one per block
print('slot frames after load:', [rt.mem.get(3500 + j*4 + 2, 0) for j in range(6)])

# ---- drop a file onto row 1 (snare) through the UI
rt.gfx_frame()                           # first frame computes layout
ry = rt.g['rack_ry']; ROWS = rt.g['ROWS']
rt.dropfiles = ['/tmp/test_perc.wav']
rt.gfx_frame(mx=400, my=ry + ROWS*1 + 5)
print('ch1 name:', rt.strings.get(201), '| path:', rt.strings.get(101))
rt.process(2, 256, play=False)
j = rt.mem[3400 + 1]
print('ch1 slot', j, 'nch', rt.mem[3500 + j*4], 'sr', rt.mem[3500 + j*4 + 1], 'frames', rt.mem[3500 + j*4 + 2])

# ---- drop two files on empty area -> two new channels
rt.dropfiles = ['/tmp/test_perc.wav', '/tmp/test_perc.wav']
rt.gfx_frame(mx=400, my=ry + ROWS*6 + 10)
print('channels after dropping 2 on empty area:', rt.mem[0], [rt.strings.get(200 + c) for c in range(int(rt.mem[0]))])

# ---- edit some state then serialize
M = rt.mem
M[4000 + (3*128 + 4)*12 + 2] = 4            # hat step 4: span 4
M[4000 + (3*128 + 4)*12 + 1] = 5            # 5 hits (quintuplet)
M[1000 + 2*64 + 5] = 0.42                  # clap cutoff
M[1000 + 5*64 + 14] = 12                   # 808 length 12
data = rt.serialize_write()
print('serialized items:', len(data))

rt2 = eel.Runtime('../Palmos.jsfx', SR)
rt2.run('init'); rt2.run('slider')
used = rt2.serialize_read(data)
print('read consumed', used, 'of', len(data))
def region(r, a, n): return [r.mem.get(a + i, 0.0) for i in range(n)]
diffs = 0
nch = int(rt.mem[0])
diffs += region(rt, 0, 16) != region(rt2, 0, 16)
for c in range(nch):
    diffs += region(rt, 1000 + c*64, 32) != region(rt2, 1000 + c*64, 32)
    diffs += region(rt, 4000 + c*128*12, 128*12) != region(rt2, 4000 + c*128*12, 128*12)
    for s in range(128):
        n = int(rt.mem.get(4000 + (c*128 + s)*12 + 1, 1))
        diffs += region(rt, 40000 + (c*128 + s)*120, n*5) != region(rt2, 40000 + (c*128 + s)*120, n*5)
    diffs += rt.strings.get(100 + c, '') != rt2.strings.get(100 + c, '')
    diffs += rt.strings.get(200 + c, '') != rt2.strings.get(200 + c, '')
print('roundtrip differences:', diffs)
rt2.process(12, 256, play=False)
print('reloaded slots frames:', [rt2.mem.get(3500 + int(rt2.mem[3400 + c])*4 + 2, 0) for c in range(nch)])

# ---- undo-style re-read on the same instance must not reload unchanged samples
rt.serialize_read(data)
print('pending loads after same-state re-read:', [int(rt.mem.get(3200 + c*4, 0)) for c in range(nch)])
