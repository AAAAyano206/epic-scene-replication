#version 330
in vec3 pos,n,base,local;
in vec4 mat;
uniform sampler2D env,mark;
uniform vec3 eye;
uniform int tag,pass;
uniform float seconds;
uniform vec4 neural[12];
layout(location=0) out vec4 result;
layout(location=1) out vec4 geom;
float hash(vec3 p){
 p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);
}
float noise(vec3 p){
 vec3 a=floor(p),b=fract(p);b=b*b*(3.-2.*b);
 return mix(mix(mix(hash(a),hash(a+vec3(1,0,0)),b.x),mix(hash(a+vec3(0,1,0)),hash(a+vec3(1,1,0)),b.x),b.y),mix(mix(hash(a+vec3(0,0,1)),hash(a+vec3(1,0,1)),b.x),mix(hash(a+vec3(0,1,1)),hash(a+vec3(1)),b.x),b.y),b.z);
}
vec3 outside(vec3 r,float lod){
 vec2 tc=vec2(.5+atan(r.x,r.y)*.6,.39-.65*r.z);
 tc.x=abs(fract(tc.x*.5)*2.-1.);
 vec3 color=textureLod(env,clamp(tc,vec2(.004),vec2(.996)),lod).rgb;
 vec3 sky=mix(vec3(.34,.44,.54),vec3(.72,.81,.88),.5+.5*r.y);
 return mix(pow(color,vec3(2.2)),sky,smoothstep(.32,.89,r.z)*.84);
}
void main(){
 if(pos.z<-.002)discard;
 if(pass==2){result=vec4(.0,.0,.0,1.);geom=vec4(0);return;}
 vec3 v=normalize(eye-pos);
 vec3 N=normalize(n);if(dot(N,v)<0.)N=-N;
 vec3 r=reflect(-v,N);
 float nv=clamp(dot(N,v),0.,1.),rough=clamp(mat.x,.035,1.),metal=clamp(mat.y,0.,1.);
 vec3 albedo=base;
 float dirt=noise(local*6.)-.5;
 float grit=noise(local*55.)-.5;
 if(tag==2){
   float scratch=pow(abs(sin(local.z*82.+8.*noise(local*vec3(1.,2.,21.)))),42.)*noise(local*24.);
   float oxide=.48*step(.62,noise(local*2.3+vec3(1.22)))*noise(local*58.);
   albedo=mix(albedo,vec3(.165,.074,.036),oxide);
   albedo+=vec3(.13,.125,.109)*scratch;
   float edge=max(abs(local.x)/1.318,abs(local.z)/1.147);
   albedo*=.83+.48*smoothstep(.94,1.,edge);
   if(local.y<-1.146 && local.z<-.65 && local.z>-.81 && abs(local.x)<.51)
     albedo*=.38+.8*texture(mark,vec2(.5+local.x*.96,.78+(-local.z-.73)*1.31)).r;
   rough=.35+.23*dirt+.16*grit;metal=.48;
   float wear=pow(max(0.,1.-abs(fract(local.z*29.+noise(local*3.)*.3)-.5)*10.),6.);
   albedo*=1.+.57*dirt+.31*grit+.52*wear;
   albedo*=.49+.5*smoothstep(-1.17,.26,local.z);
 }
 float glass=mat.z;
 if(tag==1||tag==3||tag==4){
  if(local.y<-2.42 && abs(local.x)<.26 && local.z<-.066 && local.z>-.39){
   vec2 uv=vec2(local.x/.5+.5,(-local.z-.08)*3.3);
   float printval=texture(mark,clamp(uv,vec2(0.),vec2(1.,.308))).r;
   albedo=vec3(.028)+printval*vec3(.68,.676,.538);metal=.28;rough=.4;
  }
  if(tag==1 && local.y<-2.41 && abs(local.x)<.458 && local.z<.245 && local.z>.086){
   vec2 uv=vec2(local.x/.92+.5,.345+(.245-local.z)*1.43);
   albedo+=texture(mark,uv).r*vec3(.64,.65,.59);metal=.07;
  }
  if(tag==1 && abs(local.x)>.68 && local.z<.09 && local.z>-.35 && abs(local.y+.19)<.91 && base.r>.4){
   vec2 uv=vec2(.5+sign(local.x)*(local.y+.19)*.55,.35+(.08-local.z)*.50);
   albedo*=1.-.91*texture(mark,uv).r;
  }
  if(abs(local.x)>.64 && local.z<-.30)albedo+=vec3(.012,.009,.007)*(grit+.48);
 }
 if(glass>.5){albedo=vec3(.009,.017,.022);rough=.045;metal=.05;}
 vec3 l=normalize(vec3(-.33,-.48,.76));
 float nl=clamp(dot(N,l),0.,1.);
 float ao=.52+.48*smoothstep(0.,.52,pos.z);
 float lambert=.27+.24*N.z+.4*nl;
 vec3 light=vec3(.94,.99,1.04)*lambert*ao;
 vec3 F=mix(vec3(.046),albedo,metal);
 F+= (1.-F)*pow(1.-nv,5.);
 vec3 sky=outside(r,rough*5.);
 vec3 spec=sky*F*(1.-rough*.77)*ao;
 vec3 rgb=albedo*light*(1.-.72*metal)+spec;
 if(glass>.5){
   rgb+=sky*.095;
   if(local.y<-.83 && abs(N.y)>.3)rgb*=.74+.26*smoothstep(.0,.2,abs(sin(local.z*135.)));
 }
 if(tag==1||tag==3||tag==4){
  float coat=.018+.18*pow(1.-nv,3.);
  rgb+=coat*sky*max(0.,.98-rough)*ao;
 }
 if(tag==1||tag==3||tag==4){
   float red=step(1.9,albedo.r/max(.003,albedo.g))*step(.065,albedo.r)*step(local.y,-1.56);
   if(red>.7){
    float dots=.80+.2*sin(375.*local.x)*cos(local.z*231.);
    float ring=1.-smoothstep(.009,.028,abs(local.z-.19+.12*(abs(local.x)-.635)));
    float pulse=.76+.20*cos(seconds*6.);
    rgb=vec3(.245,.003,.002)*dots+vec3(1.,.095,.013)*ring*dots*pulse+sky*.053;
    if(abs(local.x)<.577 && local.z<.177)rgb=vec3(.45,.115,.028)*dots;
   }
   if(tag==1 && mat.w>.2)rgb+=vec3(.96,.028,.009)*mat.w;
   if(tag==1 && mat.w<-.2)rgb+=vec3(.01,.1,.98)*abs(mat.w);
   float low=(1.-smoothstep(-.53,-.24,local.z));
   rgb*=1.+.065*grit+.06*dirt;
   rgb+=low*.008*vec3(.83,.75,.65)*max(0.,1.+grit);
 }
 int slot=tag;
 if(tag==1)slot=glass< -1.5?8:glass< -.5?9:glass>.5?10:1;
 vec4 grade=neural[slot];
 rgb=rgb*grade.rgb+vec3(grade.a);
 rgb*=.89;
 vec3 film=pow(clamp(rgb,0.,1.),vec3(.4545));
 film=mix(film,vec3(.62,.68,.72),smoothstep(10.,85.,length(pos-eye))*.56);
 result=vec4(film,1.);
 geom=vec4(float(tag)/255.,(glass+2.)*.25,clamp(length(pos-eye)/65.,0.,1.),1.);
}
