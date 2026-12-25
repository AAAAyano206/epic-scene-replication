"""Reuse the unmodified fifth-round rig and supersede only the two named stages."""
import pathlib
here=pathlib.Path(__file__).resolve().parent
up=here/'scene.py'
if not up.exists():up=here.parents[1]/'2026-12-25-helios/code/scene.py'
base=up.read_text()
def inject(before,what):
    global base
    assert base.count(before)==1
    base=base.replace(before,what+'\n'+before)
inject("world=sc.world=",'''if a.edition>=3:
    exec(compile((here/'contact-load.py').read_text(),'contact-load.py','exec'))
    if a.edition<9: _PARALLAX_CLEARANCE_M=0.000003
    compression=apply_static_load(.011,.013)
    (dest/'load.json').write_text(json.dumps(compression,indent=1,allow_nan=False)+'\\n')
if a.edition>=4:
    exec(compile((here/'materials.py').read_text(),'materials.py','exec'))
if a.edition>=5:
    exec(compile((here/'cabin.py').read_text(),'cabin.py','exec'))
    if 'errors=0' not in sc.get('p1r7_cabin_summary',''):raise RuntimeError('check cabin material log')
if a.edition in (6,7,8):
    exec(compile((here/'trim.py').read_text(),'trim.py','exec'))
if a.edition in (7,8):
    exec(compile((here/'sidewall.py').read_text(),'sidewall.py','exec'))
if a.edition==8:
    exec(compile((here/'alloy.py').read_text(),'alloy.py','exec'))''')
inject('    sc.frame_set(i);', '''    if a.edition==9:
        from mathutils import Matrix
        entry=json.loads((here.parent/'cameras.json').read_text())['fit'][str([0,1,2,7,8,11][i-1])]
        cam.matrix_world=Matrix(entry['cam_to_world']+[[0,0,0,1]])
        camd.lens=entry['camera'][-1]*36/560
        camd.dof.use_dof=False
        sc.render.resolution_x=560;sc.render.resolution_y=375
        a.w,a.h=560,375
        sc.cycles.max_bounces=1
        sc.cycles.use_denoising=False''')
base=base.replace("if a.edition>=4:","if 4<=a.edition<9:").replace("if a.edition>=5:","if 5<=a.edition<9:")
__file__=str(up)
exec(compile(base,str(up),'exec'))
