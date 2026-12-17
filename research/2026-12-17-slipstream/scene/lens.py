"""A single physical focus distance per frame. Axial falloff and ambient contact, no time remap."""
import moderngl as gl
import numpy as np
VS="""#version 330
out vec2 v;
void main(){
    v=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position=vec4(v*2.-1.,0.,1.);
}"""
FS="""#version 330
uniform sampler2D plate,zbuf;
uniform float focus;
uniform vec2 pixel;
in vec2 v;
layout(location=0)out vec4 rgb;
float dist(vec2 p){
    float z=texture(zbuf,p).r;
    return .068/(1.-z*(1.-.068/4400.));
}
const vec2 petal=vec2(-.73736888,.67549029);
void main(){
    vec3 sharp=texture(plate,v).rgb;
    float d=dist(v);
    float coc=clamp(10.4*abs(1./max(d,.14)-1./focus)+.87*smoothstep(30.,86.,d)*smoothstep(9.,35.,d-focus),0.,3.02);
    vec3 mixcol=sharp*2.;
    float norm=2.;
    float ao=0.;
    vec3 mist=vec3(0.);
    vec2 stepdir=vec2(.723,.691);
    for(int j=0;j<12;j++){
        stepdir=mat2(petal.x,petal.y,-petal.y,petal.x)*stepdir;
        float radius=sqrt((float(j)+.5)/12.);
        vec2 delta=stepdir*radius*pixel;
        vec2 p=v+delta*coc;
        float diff=abs(dist(p)-d);
        float w=mix(1.,.045,smoothstep(.19,1.64,diff));
        mixcol+=texture(plate,p).rgb*w;norm+=w;
        vec2 sampleAt=v+delta*clamp(74./d,3.,19.);
        float z=d-dist(sampleAt);
        ao+=smoothstep(.022,.12,z)*(1.-smoothstep(.13,.57,z));
        vec3 highlight=texture(plate,v+delta*8.).rgb;
        mist+=max(highlight-.731,vec3(0.))*.039;
    }
    vec3 c=mix(sharp,mixcol/norm,smoothstep(.075,.93,coc)*.83);
    c*=1.-ao*.032*(1.-smoothstep(10.,23.,d));
    c+=mist;
    // Toe, shoulder and very slight cool bias in the darker half of the curve.
    c+=vec3(-.009,.003,.007)*(1.-smoothstep(.08,.52,c.g));
    c=mix(c,vec3(.80)+.20*(1.-exp(-5.*max(c-.8,vec3(0.)))),smoothstep(.79,.881,c));
    rgb=vec4(clamp(c,0.,1.),1.);
}"""
class Lens:
    def __init__(self,g,size,plate,zbuf):
        self.g=g;self.size=size;self.plate=plate;self.zbuf=zbuf
        self.p=g.program(vertex_shader=VS,fragment_shader=FS)
        self.vao=g.vertex_array(self.p,[])
        self.t=g.texture(size,4,dtype='f2')
        self.fb=g.framebuffer([self.t])
        self.p['plate'].value=10;self.p['zbuf'].value=11
        self.p['pixel'].value=(1./size[0],1./size[1])
        plate.repeat_x=plate.repeat_y=zbuf.repeat_x=zbuf.repeat_y=False
        zbuf.compare_func=''
        zbuf.filter=(gl.NEAREST,gl.NEAREST)
    def expose(self,d):
        self.fb.use()
        self.g.disable(gl.DEPTH_TEST)
        self.p['focus'].value=max(1.,float(d))
        self.plate.use(10);self.zbuf.use(11)
        self.vao.render(vertices=3)
        self.g.enable(gl.DEPTH_TEST)
        return self.fb
