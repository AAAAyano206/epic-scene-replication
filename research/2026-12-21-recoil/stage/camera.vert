#version 330
uniform mat4 vp;
uniform mat3 ori;
uniform vec3 centre;
uniform vec2 crush;
uniform float spin,damage,sidewear;
uniform int type;
in vec3 pos,norm;
in vec2 tex;
in float indexM;
in vec3 pigment;
out vec3 w,n,local,base;
out vec2 uv;
flat out int mat;
out float broken;
float sq(float a){return a*a;}
void main(){
 vec3 p=pos;vec3 v=norm;
 mat=int(indexM+.1);uv=tex;local=pos;base=pigment;
 broken=0.;
 if(type<3){
  if(tex.x>.1){
   float a=spin;
   mat2 rot=mat2(cos(a),-sin(a),sin(a),cos(a));
   p.yz=pigment.yz+rot*(p.yz-pigment.yz);v.yz=rot*v.yz;
  }
  if(type==2){
   float depth=mix(crush.x,crush.y,smoothstep(-.56,.56,p.x));
   float roof=smoothstep(.1,.68,p.z);
   float rail=sin(18.*p.y+6.*p.x)*cos(p.y*3.2);
   float corner=exp(-sq((p.y-.33)*.81)-sq((p.x+.81)*1.73)-sq((p.z-.02)*2.2))*damage;
   float yield=clamp(depth*8.,0.,1.);
   p.z-=roof*(depth*(1.+.115*rail)+.015*yield);
   p.x+=roof*(depth*(.148*rail-.23*sign(p.x))+.012*yield*sin(p.y*41.));
   p.y+=roof*depth*.21;
   if(mat==11||mat==12||p.z>.77) p.z-=min(.134,depth*1.92);
   if(tex.x<.1){
    p.x+=(.078+.011*sin(12.*p.y+6.*p.z))*corner;
    p.y+=.027*corner;p.z+=.031*corner;
    v+=vec3(.15*rail,.27*sin(p.y*30.+p.z*23.),.28*sin(p.y*12.-p.z*21.))*(corner+roof*yield);
   }
   float outer=smoothstep(.21,.70,pos.x);
   float wear=sidewear*outer*float(tex.x<.5)*smoothstep(-.58,-.22,pos.z);
   float fold=(.64+.36*cos(19.*pos.z+pos.y*1.22))*smoothstep(-2.5,-1.,p.y)*(1.-smoothstep(1.2,2.05,p.y));
   p.x-=wear*(.083*fold+.016*sin(p.y*15.+p.z*24.)+.16*smoothstep(.96,1.06,pos.x));
   p.z-=wear*(.034*fold+.092*smoothstep(.96,1.06,pos.x));
   v+=vec3(.06,.17*sin(p.y*6.+p.z*9.),.36*cos(20.*p.z+pos.y*.9))*wear;
   broken=max(wear,max(corner,roof*yield));
  }
 }
 w=ori*p+centre;n=normalize(ori*v);
 gl_Position=vp*vec4(w,1.);
}
