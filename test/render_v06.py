import eel, random, struct, wave, numpy as np
random.seed(7)
SR=44100; CH=lambda c:1000+c*64
rt = eel.Runtime('../Palmos.jsfx', SR); rt.run('init'); rt.run('slider'); rt.gfx_frame()
M=rt.mem
M[5]=2; rt.gfx_frame()                       # 2 bars
rt.eval('rnd_all()')
# channel FX
b=CH(0); M[b+44]=6000; M[b+45]=2.0; M[b+36]=60; M[b+37]=3.0       # kick: low + air
b=CH(1); M[b+33]=0.22; M[b+35]=150                               # snare: reverb, low cut
b=CH(2); M[b+33]=0.32; M[b+35]=200
b=CH(3); M[b+35]=350; M[b+28]=0.35; M[b+44]=9000; M[b+45]=2.5     # hats: low cut, humanize, air
b=CH(4); M[b+34]=0.35; M[b+33]=0.15; M[b+35]=400                 # open hat: delay
b=CH(5); M[b+29]=0.45; M[b+30]=-28; M[b+31]=0.8; M[b+32]=1       # 808: drive + sidechain from kick
M[30]=7; M[31]=0.4; M[34]=0.6                                    # delay 1/8D
rt.gfx_frame()
nb=int(4*4*60/140*SR/512)+40
out=rt.process(nb,512,tempo=140)
a=np.array(out); pk=np.max(abs(a)); print('peak',pk, 'finite', np.all(np.isfinite(a)))
a=a/max(1.0,pk)*0.95
w=wave.open('../out/Palmos v0.6.0 FX demo.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(b''.join(struct.pack('<hh',int(l*32000),int(r*32000)) for l,r in a)); w.close()
rt.gfx_frame(5,5); M[24]=1; M[6]=5; rt.gfx_frame(5,5); rt.img.save('../out/Palmos v0.6.0 FX tab.png')
