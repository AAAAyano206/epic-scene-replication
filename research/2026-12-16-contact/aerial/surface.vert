#version 330
in vec3 pos;
in vec3 uv;
out vec3 W;
out vec3 U;
out vec3 P;
uniform vec3 cars[2];
uniform vec2 dent;
uniform vec2 hit;
uniform vec2 pitch;
uniform vec4 shot;
uniform float tilt;
uniform int mode;
void main(){
 P=pos;U=uv;
 float a=shot.z;
 vec3 pt=pos;
 if(mode<0){
  W=vec3(shot.xy+pt.xy*23.,0.);
 }else{
  int k=mode%2;
  vec3 body=cars[k];
  float co=cos(body.z),si=sin(body.z);
  float flank=(k==0?1.:-1.);
  float mark=(k==0?hit.x:hit.y);
  float fade=exp(-pow(abs(pt.y-mark)/(k==0?.44:.58),2.))*smoothstep(.64,.93,pt.x*flank);
  float low=1.-smoothstep(.78,1.43,pt.z);
  pt.x-=flank*dent[k]*fade*(.6+.4*low);
  pt.z-=.43*dent[k]*fade*(.7+.3*cos(pt.y*27.+pt.x*7.));
  if(mode<2)pt.z+=pitch[k]*pt.x + .0045*sin(shot.y*1.63+float(k)*3.2);
  W=vec3(body.xy+mat2(co,si,-si,co)*pt.xy,pt.z);
 }
 vec3 r=W-vec3(shot.xy,.68);
 float yr=-sin(a)*r.x+cos(a)*r.y;
 float z=24.-r.z*cos(tilt)+yr*sin(tilt);
 vec2 screen=vec2(cos(a)*r.x+sin(a)*r.y,yr*cos(tilt)+sin(tilt)*r.z);
 gl_Position=vec4(screen*shot.w*vec2(.46886447,1.)*24.,z-10.,z);
}
