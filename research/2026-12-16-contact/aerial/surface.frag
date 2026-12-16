#version 330
in vec3 W;
in vec3 U;
in vec3 P;
out vec4 color;
uniform sampler2D material;
uniform sampler2D grain;
uniform sampler2D road;
uniform vec3 cars[2];
uniform vec2 dent;
uniform vec2 hit;
uniform vec4 shot;
uniform float load;
uniform vec2 phase;
uniform int mode;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float mark(float x,float w){return 1.-smoothstep(w-.009,w+.012,abs(x));}
float noise(vec2 p){return textureLod(grain,p/62.,0.).r;}
float box(vec2 p, vec2 b){
 vec2 q=abs(p)-b;
 return length(max(q,0.))+min(max(q.x,q.y),0.);
}
vec2 local(vec2 p,vec3 c){
 float a=c.z;
 return mat2(cos(a),-sin(a),sin(a),cos(a))*(p-c.xy);
}
void main(){
 vec3 col;
 if(mode<0){
  vec2 p=W.xy;
  vec2 n=textureLod(grain,p*vec2(.013,.007),0.).rg-.5;
  float st=0.;float line=0.;
  float x=p.x;
  float shoulder=2.38;
  float hard=mark(x-shoulder,.076)+mark(x+7.62,.074);
  float dashed=mark(x+1.09,.062)+mark(x+4.59,.064);
  float stain=textureLod(grain,p*vec2(.078,.004),1.5).x;
  float clear=.46+.14*n.x+.14*n.y+.22*noise(vec2(x*9.,p.y*.52));
  float sheen=.5+.5*sin(x*1.82+.16*sin(p.y*.5));
  for(int j=0;j<10;j++){
   float y=p.y+(float(j)-4.5)*.046;
   vec2 samplepos=vec2(x,y);
   float g=textureLod(road,samplepos/vec2(5.84,9.52),.62).r;
   float ci=mod(y+4.,10.);
   line+=hard+dashed*smoothstep(.0,.045,ci)*(1.-smoothstep(3.19,3.23,ci));
   st+=g;
  }
  float joint=1.-smoothstep(.01,.245,abs(mod(p.y,17.7)-8.85));
  float rut=.07*cos((x+.16)*7.2)+.035*sin(x*2.8)+.028*sin(11.*x);
  float wet=.9+.065*sheen+rut+.063*stain;
  float pool=smoothstep(.34,.72,stain*.26+n.x*.11+textureLod(grain,p*vec2(.012,.005),1.6).x*.36+sheen*.21);
  col=vec3(.197,.245,.276)*wet*1.03+vec3(.123,.134,.142)*pool+(.10*st-.36)*.69+.055*(clear-.58);
  col+=vec3(.055,.075,.088)*sheen*.71;
  col=mix(col,vec3(.73,.78,.78),sat(line*.087)*(.94+.12*n.x));
  float markWear=1.-.24*textureLod(grain,p*vec2(.83,.12),.82).r;
  col*=1.-(1.-markWear)*.28;
  if(x>shoulder+.59){
    float f=x-shoulder-.59;
    col*=.47+.36*smoothstep(.06,.40,f);
    float s=(.72+.08*n.x+.13*stain-.10*joint);
    if(f>.17&&f<.51) col=mix(vec3(.76,.51,.107),vec3(.98,.83,.41),smoothstep(.17,.3,f))*s;
    if(f>.51)col=vec3(.16,.18,.19)+n.x*.065;
    float div=1.-smoothstep(.018,.24,abs(mod(p.y+1.8,3.56)-1.78));
    if(f>.165&&f<.52)col*=1.-.31*div;
    if(f>.45&&f<.47)col*=.64;
  }
  float tar=abs(fract(.242*(x-p.y*.00075))-.47);
  float repair=(1.-smoothstep(.001,.013,tar))*(.39+.61*stain);
  float streak=textureLod(grain,p*vec2(.62,.003),.78).g;
  col*=1.-joint*.125-repair*.17;
  col+=(streak-.51)*.061;
  float rivet=1.-smoothstep(.015,.051,abs(abs(x+1.09)-.108));
  col+=vec3(.20,.206,.161)*rivet*max(0.,1.-abs(mod(p.y,10.)-6.67)*3.39);
  for(int k=0;k<2;k++){
    vec2 r=local(p,cars[k]);
    float d=box(r-vec2(.02,-.095),k==0?vec2(.87,2.06):vec2(.81,1.96))-.18;
    float shadow=.70*exp(-max(d,0.)*(k==0?4.:6.8))+.17*exp(-max(d,0.)*1.8);
    col*=1.-shadow;
    float reflect=exp(-2.5*abs(r.y+.1)-4.1*abs(abs(r.x)-1.));
    col+=reflect*vec3(.115,.069,.001)*float(k)*(.5+pool);
    float head=exp(-11.8*sq(abs(r.x)-.69)-1.1*sq(r.y-2.55));
    col+=vec3(.54,.493,.346)*head*(.38+pool*.46+stain*.28);
    col+=vec3(.117,.016,.008)*exp(-10.*sq(abs(r.x)-.73)-1.6*sq(r.y+2.42))*(.5+pool);
    float tail=max(0.,-r.y-1.52);
    float wake=(1.-exp(-tail*4.))*exp(-tail*.59)*exp(-sq((abs(r.x)-.85-tail*.159)/(.22+.18*tail)));
    col=mix(col,vec3(.78,.84,.89),wake*(.18+.245*noise(p*vec2(12.,2.7))+.14*stain));
  }
 }else if(mode>1){
  float angle=atan(P.z-(mode==2?.369:.329),P.y-sign(P.y)*(mode==2?1.44:1.33));
  col=vec3(.043,.047,.051)+.009*(.5+.5*cos(24.*(angle+phase[mode%2])));
 }else{
  vec3 N=normalize(cross(dFdx(W),dFdy(W)));
  if(N.z<0.)N=-N;
  vec3 V=normalize(vec3(shot.xy,24.)-W);
  vec3 R=reflect(-V,N);
  vec3 orig=texture(material,U.xy/vec2(1344.,768.)).rgb;
  col=orig;
  if(mode==0 && P.x>.74 && P.y<.9){
    float v=smoothstep(.74,.91,P.x);
    col=mix(col,vec3(dot(col,vec3(.241,.558,.201)))*vec3(.72,.87,1.01),v*.91);
  }
  if(mode==1 && P.y>.97 && P.x>.64 && orig.r<.47)col=vec3(.958,.815,.29);
  if(mode==1 && P.z<.99 && P.y< -1.35)col*=1.-.39*exp(-sq((P.y+1.84+.12*P.x*P.x)/.144));
  if(mode==1)col*=vec3(.986,.934,.905);
  float side=clamp(U.z,0.,1.);
  float bank=smoothstep(.12,.41,abs(R.x)*.55+abs(R.y)*.15);
  float cloud=textureLod(grain,R.xy*.59+W.xy*.002,3.).r;
  float gloss=sin(W.x*1.48+W.y*.25+R.x*2.5+R.y*1.6);
  float glint=smoothstep(.76,.99,gloss)*(.17+.31*bank);
  float crossing=sin(.85*W.x+W.y*.51+R.x*.86);
  col*=.97+.025*crossing;
  float skybeam=exp(-sq((W.y-33.+W.x*.54+R.y*.64)/.29))+exp(-sq((W.y-108.-W.x*.65+R.x*.63)/.33));
  col+=skybeam*vec3(.09,.11,.12)*(.4+.5*bank);
  vec3 env=vec3(.61,.728,.81)*(.57+cloud*.39+glint);
  float f=.045+.20*pow(1.-abs(dot(N,V)),3.);
  col=col*(.985+.038*gloss)+env*(.012+glint*.16);
  col=mix(col,env,f*(.25+bank));
  col*=1.-side*.68;
  if(mode==0 && P.y< -2.10 && abs(P.x)>.655 && P.z<.91 && P.z>.73)
    col+=vec3(.47,.01,.005)*smoothstep(.65,.77,abs(P.x));
  if(mode==0 && P.x>.974 && P.y>1.19 && P.z<1.303){
    col=vec3(.083,.105,.129)+glint*.17+vec3(.071,.076,.08)*smoothstep(1.17,1.27,P.z);
  }
  float sideX=mode==0?P.x:-P.x;
  float width=mode==0?1.03:.95;
  float dy=P.y-(mode==0?1.898:-1.519);
  float scar=exp(-sq(dy/.426))*smoothstep(width-.201,width-.028,sideX);
  float damage=clamp(dent[mode]*186.,0.,.79);
  float scratch=sin(sideX*390.+17.*dy+.78*sin(21.*dy)+cloud*4.);
  float wrinkle=smoothstep(.39,.84,scratch);
  vec3 paint=mode==0?vec3(.94,.68,.21):vec3(.078,.094,.119);
  col=mix(col,paint,damage*scar*(.39+.54*wrinkle));
  col=mix(col,vec3(.043,.046,.039),damage*scar*.4*exp(-sq((sideX-width+.087+.028*sin(5.*dy))/.025)));
  col*=1.-.19*load*scar;
 }
 float vign=dot((W.xy-shot.xy)*.068,(W.xy-shot.xy)*.068);
 float shadow=1.-.22*exp(-sq((W.y-56.+W.x*.52)*.73))-.098*exp(-sq((W.y-143.-W.x*.48)*.59));
 col=col*shadow*(1.-.205*vign);
 color=vec4(clamp(col*vec3(.977,1.,1.026),.015,.986),1.);
}
