#version 330
in vec3 P;
in vec3 N;
in vec3 base;
in vec4 prop;
in vec4 shadowPos;
uniform vec3 eye;
uniform float instance;
uniform sampler2D shadowMap;
layout(location=0) out vec4 beauty;
layout(location=1) out float label;
layout(location=2) out float depth;
const vec3 sun=vec3(0.615,0.388,0.686);
float hash(vec2 p){
 vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);
}
float noise(vec2 p){
 vec2 i=floor(p);vec2 f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
}
float visibility(){
 vec3 uv=shadowPos.xyz/shadowPos.w*.5+.5;
 if(any(lessThan(uv,vec3(0)))||any(greaterThan(uv,vec3(1)))) return 1.;
 float result=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
    float ref=texture(shadowMap,uv.xy+vec2(i,j)/2048.).r;
    result+=smoothstep(-.00036,.00036,ref-uv.z+.00058);
 }
 return result/9.;
}
void main(){
 vec3 V=normalize(eye-P); vec3 n=normalize(N);
 if(dot(n,V)<0.)n=-n;
 vec3 c=base; int mode=int(prop.x+.5);
 float metal=prop.y; float rough=prop.z;
 float dist=length(P-eye);
 float sha=visibility();
 vec3 refl=reflect(-V,n);
 float fr=pow(max(0.,1.-dot(n,V)),4.);
 if(mode==1){
   c*=.86+.26*noise(P.xy*.64)+.24*(noise(P.xy*14.)-.5);
   c+=.003*sin(P.y*3.+P.x*.7);
 }
 if(mode==2)c*=.87+.17*noise(P.xy*9.);
 if(mode==3||mode==4){
   vec2 st=vec2(P.x*.57+P.y,P.z*1.4+P.x*.38);
   c*=.73+.40*noise(st*.64)+.23*noise(st*3.8)+.15*(noise(st*11.)-.45);
 }
 float shade=clamp(dot(sun,n),0.,1.);
 vec3 amb=mix(vec3(.15,.115,.10),vec3(.50,.585,.69),n.z*.5+.5);
 vec3 lit=c*(amb+vec3(1.28,1.15,.96)*shade*sha);
 if(instance>0.||mode==5){
   vec3 env=mix(vec3(.042,.052,.058),vec3(.51,.69,.90),smoothstep(-.13,.22,refl.z));
   env*=.54+.44*smoothstep(-.1,.6,refl.z);
   float h=pow(max(dot(n,normalize(V+sun)),0.),mix(190.,10.,rough));
   float shine=mix(.04,.17,metal)+fr*(.60+metal*.12);
   if(prop.w>0.)lit+=c*prop.w*1.6;
   lit+=env*shine*(1.-.64*rough)*(.5+.5*sha)+vec3(1.,.94,.80)*h*sha*(.35+1.1*metal);
   if(instance>0.)lit*=.65+.35*smoothstep(0.,.66,P.z);
 }
 if(mode==6){
   float wave=noise(P.xy*vec2(.35,2.5))+noise(P.xy*vec2(.6,7.))*.35;
   lit=mix(vec3(.018,.22,.28),vec3(.21,.45,.52),wave*.53+fr*.4);
   lit+=vec3(.92,.80,.63)*smoothstep(1.08,1.27,wave)*.33;
 }
 lit=mix(lit,vec3(.65,.77,.86),1.-exp(-max(0.,dist-14.)*.0035));
 lit*=1.06;
 lit=lit/(1.+lit*.42);
 beauty=vec4(pow(max(vec3(0),lit),vec3(.454545)),1.);
 label=instance/255.;
 depth=1./gl_FragCoord.w;
}
