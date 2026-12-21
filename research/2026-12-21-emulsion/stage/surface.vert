#version 330
uniform mat4 vp;
in vec3 position;
out vec3 w;
void main(){w=position;gl_Position=vp*vec4(w,1.);}
