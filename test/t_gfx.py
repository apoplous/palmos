import eel
rt = eel.Runtime('../Palmos.jsfx', 44100)
rt.run('init'); rt.run('slider')
rt.process(8, 256, play=False)
rt.process(30, 256, play=True)    # playhead somewhere in beat 1
rt.gfx_frame()
rt.gfx_frame(mx=600, my=200)
rt.img.convert('RGB').save('ui.png')
print('ok', rt.img.size, 'menus', rt.menus, 'sliderchanges', rt.sliderchanges[:5])
