"""Camera-independent supplementary materials. None of the lens contours are measured optics."""
import bpy
from hub import caps

def texture(mat,scale,height,gain,channel='Normal'):
    nt=mat.node_tree;nd=nt.nodes;link=nt.links.new
    surf=nd['Principled BSDF'];uv=nd.new('ShaderNodeTexCoord')
    noise=nd.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=3.5
    link(uv.outputs['Object'],noise.inputs['Vector'])
    bump=nd.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=height;bump.inputs['Strength'].default_value=gain
    link(noise.outputs[0],bump.inputs['Height']);link(bump.outputs[0],surf.inputs[channel])

def optics(mat,rear):
    nt=mat.node_tree;nodes=nt.nodes;link=nt.links.new
    p=nodes['Principled BSDF'];co=nodes.new('ShaderNodeTexCoord')
    xyz=nodes.new('ShaderNodeSeparateXYZ');link(co.outputs['Object'],xyz.inputs[0])
    def op(fn,*args):
        n=nodes.new('ShaderNodeMath');n.operation=fn
        for a,inp in zip(args,n.inputs):
            if isinstance(a,(float,int)):inp.default_value=a
            else:link(a,inp)
        return n.outputs[0]
    y=op('ABSOLUTE',xyz.outputs['Y']);z=xyz.outputs['Z']
    def circle(u,v):
        a=op('SUBTRACT',y,u);b=op('SUBTRACT',z,v)
        return op('SQRT',op('ADD',op('MULTIPLY',a,a),op('MULTIPLY',b,b)))
    dist=op('MINIMUM',circle(.658,.816),circle(.558,.823)) if rear else op('MINIMUM',circle(.632,.694),circle(.501,.685))
    lens=op('SINE',op('MULTIPLY',dist,265))
    ribs=op('SINE',op('MULTIPLY',z if rear else y,1430))
    mask=op('LESS_THAN',dist,.055 if rear else .059)
    m=op('ADD',op('MULTIPLY',op('MULTIPLY_ADD',lens,.31,.42),mask),op('MULTIPLY_ADD',ribs,.09,.12))
    ramp=nodes.new('ShaderNodeValToRGB');link(m,ramp.inputs[0])
    ramp.color_ramp.elements[0].color=(.066,.0013,.0011,1) if rear else (.014,.018,.023,1)
    ramp.color_ramp.elements[1].color=(.59,.021,.01,1) if rear else (.64,.688,.712,1)
    link(ramp.outputs[0],p.inputs[0])
    p.inputs['Metallic'].default_value=.4 if rear else .72
    p.inputs['Roughness'].default_value=.23
    p.inputs['Coat Weight'].default_value=.7
    bump=nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.0015
    bump.inputs['Strength'].default_value=.34
    link(m,bump.inputs['Height']);link(bump.outputs[0],p.inputs['Normal'])

def enrich(mats,ob,mode):
    caps(mats,mats['wheel_log'])
    for name in ('windshield','glass'):
        nt=mats[name].node_tree;nd=nt.nodes;link=nt.links.new
        glass=next(x for x in nd if x.type=='BSDF_GLASS')
        out=next(x for x in nd if x.type=='OUTPUT_MATERIAL')
        # Keep actual camera and glossy ray refraction. Give shadow rays a
        # transmittance approximation in place of treating every pane as opaque.
        path=nd.new('ShaderNodeLightPath');mix=nd.new('ShaderNodeMixShader')
        trans=nd.new('ShaderNodeBsdfTransparent')
        trans.inputs[0].default_value=tuple(.94*x for x in glass.inputs[0].default_value[:3])+(1.,)
        link(path.outputs['Is Shadow Ray'],mix.inputs[0]);link(glass.outputs[0],mix.inputs[1])
        link(trans.outputs[0],mix.inputs[2]);link(mix.outputs[0],out.inputs[0])
    for k in ('headlight','taillight'):optics(mats[k],k=='taillight')
    texture(mats['tire'],495.,.00075,.43)
    texture(mats['seat'],620.,.00085,.59)
    texture(mats['paint'],510.,.000044,.17,'Coat Normal')
    p=mats['paint'].node_tree.nodes['Principled BSDF']
    p.inputs['Metallic'].default_value=.54;p.inputs['Roughness'].default_value=.24
    p.inputs['Coat Weight'].default_value=.93;p.inputs['Coat Roughness'].default_value=.067
