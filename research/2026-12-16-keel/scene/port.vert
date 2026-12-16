#version 330
in vec3 coord,normal,colour;
in float tag;
uniform mat4 model,lastModel,vp,prev,body,oldBody;
uniform vec2 column;
vec3 steer(vec3 p,float a){
    vec3 hub=vec3(-.47,.347,1.141);
    vec3 q=p-hub;
    float c=cos(a),s=sin(a);
    q.xz=mat2(c,-s,s,c)*q.xz;
    return hub+q;
}
uniform vec3 eye,lastEye;
uniform vec2 resolution,jitter;
uniform bool mirror;
uniform int mode,car;
uniform sampler3D cage,oldCage;
uniform vec4 ground,oldGround;
uniform float width,radius;
out vec3 at,nn,base,local;
out float strain;
out vec4 now,before;
flat out int role;
vec3 layer(vec3 c) {
    vec3 u=clamp((c-vec3(-.96,-2.22,.28))/vec3(1.92,4.44,1.6),0.,1.);
    return (u*vec3(4,8,4)+.5)/vec3(5,9,5);
}
vec3 rubber(vec3 v,mat4 m,vec4 plane) {
    vec3 w=(m*vec4(v,1.)).xyz;
    vec3 centre=m[3].xyz;
    float r=length(v.yz);
    float limit=clamp(radius+plane.w-dot(centre,plane.xyz),0.,.084);
    float h=dot(w,plane.xyz)-plane.w;
    float belt=smoothstep(.73,.96,r/radius);
    float t=1.-smoothstep(.0,.32*radius,h);
    float sidewall=(1.-smoothstep(.90,1.,r/radius))*smoothstep(.64,.89,r/radius);
    float swell=sidewall*min(.032,limit*.49)*smoothstep(.0,width*.4,abs(v.x));
    w+=plane.xyz*max(-h+.001,0.)*belt+m[0].xyz*sign(v.x)*swell*t;
    return w;
}
void main(){
    vec3 v=coord,p=coord,n=normal;
    strain=0.;
    role=int(tag+.5);
    if(mode==1&&role==47){
        v=steer(coord,column.x);p=steer(coord,column.y);
        n=steer(coord+n,column.x)-v;
    }else if(mode==1&&car==0){
        vec3 d=texture(cage,layer(v)).rgb;
        strain=clamp(length(d)*3.18,0.,1.);
        vec3 a=abs(n.z)<.8?normalize(cross(n,vec3(0,0,1))):normalize(cross(n,vec3(1,0,0)));
        vec3 b=cross(n,a);
        n=normalize(cross(a*.033+texture(cage,layer(v+.033*a)).rgb-d,b*.033+texture(cage,layer(v+.033*b)).rgb-d));
        v+=d;
        p+=texture(oldCage,layer(p)).rgb;
    }
    vec3 w=(model*vec4(v,1.)).xyz;
    vec3 old=(lastModel*vec4(p,1.)).xyz;
    if(mode==1&&car==0){
        w.z=max(.002,w.z);old.z=max(.002,old.z);
    }
    if(mode==5){
        float lock=smoothstep(.016,.21,coord.y)*smoothstep(.86,1.048,coord.z);
        w=mix(w,(body*vec4(steer(coord,column.x),1.)).xyz,lock);
        old=mix(old,(oldBody*vec4(steer(coord,column.y),1.)).xyz,lock);
        n=normalize(mix(n,steer(coord+n,column.x)-steer(coord,column.x),lock));
    }
    if(mode==2&&role==3){
        w=rubber(v,model,ground);old=rubber(p,lastModel,oldGround);
    }
    if(mode==3){w+=eye;old+=lastEye;}
    if(mode==4){old=colour;w.z=max(w.z,.001);old.z=max(.001,old.z);}
    at=w;nn=mat3(model)*n;base=mode==4?vec3(.14,.18,.2):colour;local=coord;
    if(mirror){w.z=-w.z;old.z=-old.z;}
    now=vp*vec4(w,1.);
    before=prev*vec4(old,1.);
    gl_Position=now;
    if(!mirror)gl_Position.xy+=jitter*gl_Position.w*2./resolution;
}
