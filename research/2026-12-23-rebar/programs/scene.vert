#version 330
in vec3 xyz,normal,color;
in vec4 surface;
uniform mat3 camera,R;
uniform vec3 eye,T;
uniform vec4 K;
uniform int pass;
out vec3 pos,n,base,local;
out vec4 mat;
void main(){
 local=xyz;pos=R*xyz+T; n=R*normal;base=color;mat=surface;
 vec3 p=pos;
 if(pass==1)p.z=-p.z;
 if(pass==2){p.xy+=vec2(.075,-.05)*p.z;p.z=0.;}
 vec3 c=camera*(p-eye);
 gl_Position=vec4(c.xy*K.xy+c.z*K.zw,c.z*1.001-.201,c.z);
}
