"""Re-expose native frame centres with motion vectors from the very same poses and optics."""
from stage import Scene,ROOT,gl,np,cv,filmout
from lens import VS
from pathlib import Path
import os,sys
FS="""#version 330
in vec2 v;
uniform sampler2D native,travel;
uniform vec2 size;
uniform float halfSpan;
layout(location=0)out vec4 rgb;
void main(){
    vec2 here=texture(travel,v).xy;
    // travel encodes top-left previous minus current, measured in pixels per 1/120 second.
    vec2 delta=here*vec2(1.,-1.)/size;
    delta*=min(1.,.034/max(.000001,length(delta)));
    vec3 c=vec3(0.);
    float total=0.;
    for(int j=-10;j<=10;j++){
        float phase=float(j)/10.;
        vec2 st=v+phase*halfSpan*delta;
        float jump=length(texture(travel,st).xy-here);
        float w=1.-smoothstep(1.65+.15*length(here),5.35+.25*length(here),jump);
        w*=1.-.52*phase*phase;
        c+=texture(native,st).rgb*w;
        total+=w;
    }
    rgb=vec4(c/max(.00001,total),1.);
}"""
def run():
    path=ROOT/'screen'
    s=Scene((1280,600),ROOT/'assets')
    g=s.ctx
    p=g.program(vertex_shader=VS,fragment_shader=FS)
    vao=g.vertex_array(p,[])
    p['native'].value=12;p['travel'].value=13;p['size'].value=s.size
    im=g.texture((1920,900),3);im.repeat_x=im.repeat_y=False
    s.mv.repeat_x=s.mv.repeat_y=False
    dst=g.framebuffer([g.texture((1920,900),3)])
    cap=cv.VideoCapture(str(path/'native.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert cap.isOpened()
    target=filmout(path/'exposure.mp4',1920,900,24,'14',2)
    try:
        for k in range(430):
            for i in range(5):
                assert cap.grab()
                if i==2:
                    ok,bgr=cap.retrieve();assert ok
            im.write(np.ascontiguousarray(bgr[::-1,:,::-1]).data)
            s.render(5*k+2)
            dst.use();g.disable(gl.DEPTH_TEST)
            # Smoothly narrow the shutter on the yellow / black ramp. No speed or phase change.
            q=np.clip(min((k-195)/20,(258-k)/20),0.,1.)
            p['halfSpan'].value=float(1.19-.922*q*q*(3.-2*q))
            s.mv.use(13);im.use(12);vao.render(vertices=3)
            g.enable(gl.DEPTH_TEST)
            a=np.frombuffer(dst.read(components=3,alignment=1),'u1').reshape(900,1920,3)
            target.stdin.write(a[::-1].tobytes())
            if k%100==0:print(k,flush=True)
        assert not cap.grab()
    finally:
        cap.release();target.stdin.close()
        assert target.wait()==0
if __name__=='__main__':run()
