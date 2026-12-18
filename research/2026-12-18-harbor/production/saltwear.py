"""World-space weathering along the eastern berth, no change to lens or vehicle clocks."""
import numpy as np
from district import moisture

def tint(m,scale,levels,stretch):
    n=m.node_tree.nodes;L=m.node_tree.links.new
    p=next(x for x in n if x.type=='BSDF_PRINCIPLED')
    uv=n.new('ShaderNodeTexCoord')
    k=n.new('ShaderNodeVectorMath');k.operation='MULTIPLY'
    L(uv.outputs['Object'],k.inputs[0]);k.inputs[1].default_value=stretch
    a=n.new('ShaderNodeTexNoise');L(k.outputs[0],a.inputs[0]);a.inputs['Scale'].default_value=scale
    a.inputs['Detail'].default_value=6;a.inputs['Roughness'].default_value=.68
    r=n.new('ShaderNodeValToRGB');L(a.outputs[0],r.inputs[0])
    for i,level in enumerate(levels):
        e=r.color_ramp.elements[i];e.position=.33+.31*i;e.color=(level,level*.98,level*.94,1)
    b=p.inputs['Base Color']
    t=n.new('ShaderNodeMixRGB');t.blend_type='MULTIPLY';t.inputs[0].default_value=1
    if b.is_linked:L(b.links[0].from_socket,t.inputs[1])
    else:t.inputs[1].default_value=b.default_value
    L(r.outputs[0],t.inputs[2]);L(t.outputs[0],b)

def colors(m):
    moisture(m['asphalt'],.57,(.11,.48),.57,.33)
    tint(m['asphalt'],.84,(.26,1.26),(.64,1.71,1))
    for k in [0,1,2,3,4,5,'safety','iron','curb','walk','white','channel']:
        tint(m[k],2.41,(.16,1.06),(2.7,.86,.32))
        moisture(m[k],.87,(.25,.74),.71,.27)

def side(box,x,y,z,l):
    a=-np.sign(y)
    p=y+a*1.286
    for u in [-1,1]:
        box('channel',x+u*(l*.5-.05),p,z+1.27,.117,.076,2.48)
        for h in (.12,2.42):
            box('safety',x+u*(l*.5-.115),p+.043*a,z+h,.198,.02,.089)
        for h in (.37,2.22):box('iron',x+u*(l*.5-.1),p+.039*a,z+h,.24,.032,.105)
    if int(x+z*134+y)%4:
        box('walk',x-4.4,p,z+1.88,1.44,.029,.41)
        for j in range(7):
            box('channel',x-4.97+j*.19,p+a*.023,z+1.88,.078+.012*(j%3),.03,.238)
    for j in range(2):box('safety' if j else 'white',x+4.48,p,z+1.98-j*.29,.34,.02,.16)

def details(box,girder):
    rng=np.random.default_rng(7120)
    for i,x in enumerate(np.arange(490.,844.,15.5)):
        box('patch',x,0,.0008,.076,17.,.0013)
        for s in [-1,1]:
            for j in range(3):
                y=s*rng.uniform(5.,7.86)
                box('patch',x+rng.uniform(-7,7),y,.0013,rng.uniform(.4,1.86),rng.uniform(.04,.21),.0018)
            box('channel',x,s*7.83,.002,1.4,.22,.0031)
            for j in range(12):box('iron',x-.63+j*.115,s*7.83,.004,.023,.232,.003)
            for k in [-4.5,3.2]:
                box('channel',x+k,s*8.52,.539,.12,.12,1.078)
                box('safety',x+k,s*8.52,.881,.127,.127,.15)
            if i%4:continue
            for j in range(12):
                girder('yellow',(x+j*.67-1.41,s*6.75,.005),(x+j*.67-.54,s*7.8,.005),.036)
            box('channel',x+3.21,s*9.28,1.81,.11,.11,3.2)
            box('safety',x+3.21,s*9.28,3.,.093,1.12,.79)
            for j in range(3):girder('channel',(x+3.14,s*(8.8+j*.29),2.77),(x+3.14,s*(9.07+j*.29),3.26),.083)
    for x in [538.,628.,704.,783.]:
        for s in [-1,1]:
            for j in range(19):
                box('safety',x-3.99,s*10.2,1.46+j*.435,.085,.68,.07)
            for z in [3.,7.,11.8]:
                for a in [-1.,1.]:girder('channel',(x+a*2.62,s*10.13,z),(x-a*2.12,s*10.13,z+3.82),.135)
            for j in range(7):box('channel',x-3.96,s*(9.65+j*.18),.8,.06,.088,1.08)
