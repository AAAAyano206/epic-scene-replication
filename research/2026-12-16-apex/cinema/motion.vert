#version 330
in vec3 pos;
in vec3 uv;
in vec3 oldPos;
out vec3 W;
out vec3 U;
out vec3 P;
out vec4 prevClip;
uniform vec3 cars[2];
uniform vec3 oldCars[2];
uniform vec2 dent;
uniform vec2 oldDent;
uniform vec2 pitch;
uniform vec2 oldPitch;
uniform vec4 shot;
uniform vec4 oldShot;
uniform float tilt;
uniform float oldTilt;
uniform vec2 sub;
uniform int mode;
vec3 vehicle(vec3 p,vec3 car,float lean,float crush,int k) {
 float side=k==0?1.:-1.;
 float lip=exp(-pow(abs(p.y-(k==0?1.91:-1.50))/(k==0?.40:.51),2.))*smoothstep(.63,.94,p.x*side);
 if(mode<2){
  p.x-=side*crush*lip;
  p.z-=crush*lip*(.5+.25*sin(p.y*34.));
  p.z+=lean*p.x+.0045*sin(car.y*1.63+float(k)*3.2);
 }
 return vec3(car.xy+mat2(cos(car.z),sin(car.z),-sin(car.z),cos(car.z))*p.xy,p.z);
}
vec4 project(vec3 world,vec4 frame,float t){
 vec3 r=world-vec3(frame.xy,.68);
 float c=cos(frame.z),s=sin(frame.z);
 float yr=-s*r.x+c*r.y;
 float depth=22.-r.z*cos(t)+yr*sin(t);
 vec2 v=vec2(c*r.x+s*r.y,yr*cos(t)+sin(t)*r.z);
 return vec4(v*frame.w*vec2(.46875,1.)*22.,depth-8.,depth);
}
void main(){
 P=pos;
 U=uv;
 vec3 before;
 if(mode==-1){
  W=vec3(shot.xy+pos.xy*16.,0.);
  before=W;
 } else if(mode>=4){
  W=pos;
  before=oldPos;
 } else {
  int k=mode%2;
  W=vehicle(pos,cars[k],pitch[k],dent[k],k);
  before=vehicle(oldPos,oldCars[k],oldPitch[k],oldDent[k],k);
 }
 prevClip=project(before,oldShot,oldTilt);
 gl_Position=project(W,shot,tilt);
 gl_Position.xy+=sub*vec2(2./1280.,-2./600.)*gl_Position.w;
}
