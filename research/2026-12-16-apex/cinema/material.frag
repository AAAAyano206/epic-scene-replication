#version 330
in vec3 W;
in vec3 U;
in vec3 P;
in vec4 prevClip;
uniform vec2 sub;
uniform float tilt;
uniform float exposure;
uniform float clockSec;
layout(location=0) out vec4 color;
layout(location=1) out vec4 geometry;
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
  float shoulder=2.60+.08*sin(p.y*.025);
  float hard=mark(x-shoulder,.076)+mark(x+7.62,.074);
  float dashed=mark(x+1.09,.062)+mark(x+4.59,.064);
  float stain=textureLod(grain,p*vec2(.078,.004),1.5).x;
  float clear=.46+.14*n.x+.14*n.y+.22*noise(vec2(x*9.,p.y*.52));
  float sheen=.5+.5*sin(x*1.82+.16*sin(p.y*.5));
  for(int j=0;j<10;j++){
   float y=p.y+(float(j)-4.5)*exposure;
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
  // Shoulder joint with cracks, concrete edging, drain slats and a galvanised guard beam.
  if(x>shoulder+.21){
    float f=x-shoulder-.21;
    float seam=abs(mod(p.y-.13,3.55)-1.775);
    float luma=(.85+.15*n.x+.19*stain-.16*joint)*(.77+.23*smoothstep(.012,.105,seam));
    col*=.48+.38*smoothstep(.04,.25,f);
    if(f>.09) col=vec3(.40,.43,.434)*luma+(st*.1-.35)*.37;
    if(f>.135 && f<.545 && abs(mod(p.y,5.6)-2.8)<.60){
      float bars=smoothstep(.3,.84,cos(83.*p.y));
      col=vec3(.128,.151,.17)*luma+vec3(.12,.145,.17)*(bars*.81+.3);
      if(f<.154 || f>.525)col*=1.57;
    }
    if(f>.565) col=vec3(.081,.108,.119)*luma+.012*st;
    if(f>.98) col=vec3(.183,.245,.286)*(.91+.21*stain)+.037*n.x;
  }
  // Fine grooves, translucent standing water and the reflected frame of the cranes.
  float grime=textureLod(grain,p*vec2(.23,.0097),1.45).z;
  float shimmer=.7+.22*cos(1.14*p.x+.03*p.y+.55*grime);
  col*=.92+.15*grime;
  col+=vec3(.075,.088,.101)*shimmer*pool;
  float mottled=textureLod(grain,vec2(p.x*.0024+p.y*.00014,p.y*.00061),1.19).r;
  col*=.89+.22*mottled;
  // Long tyre-polished pools carry a cooler sky reflection than the aggregate.
  float ruts=exp(-sq((abs(x-.54)-.83)/.245))+exp(-sq((abs(x+2.84)-.81)/.29));
  col=mix(col,col*vec3(.82,.842,.857),ruts*(.5+.39*stain));
  float rutshine=smoothstep(.61,.82,.63*textureLod(grain,p*vec2(.12,.004),1.15).y+.45*stain);
  col+=vec3(.043,.052,.054)*rutshine;

  float drain=smoothstep(.36,.64,textureLod(grain,p*vec2(.0014,.0007),.7).r);
  col*=1.-.14*drain*exp(-sq((abs(x-1.32)-.79)/.20));
  float rip=abs(mod(p.y+.32*x,41.)-20.5);
  float puddle=smoothstep(.02,.40,grime)*exp(-sq((x-1.74)/.64));
  col+=vec3(.05,.06,.065)*puddle*(.5+pool);
  col*=1.-.07*exp(-sq((rip-.36)/.094))-.16*exp(-sq((rip-.63)/.065));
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
    // Mist remains in the lane vacated by each rear contact patch.
    float trail=max(.0,-r.y-1.43);
    float turb=textureLod(grain,vec2(p.x*.034+sin(trail*.76)*.002,(p.y-clockSec*8.)*.008),1.44).y;
    float air=(1.-exp(-2.2*trail))*exp(-.42*trail)*exp(-sq((abs(r.x)-.83-.102*trail)/(.082+trail*.17)));
    col=mix(col,vec3(.73,.80,.82),air*(.17+.32*turb+.18*pool));
  }
 }else if(mode>=4){
  vec3 nml=normalize(cross(dFdx(W),dFdy(W)));
  float v=abs(nml.z);
  if(mode==8 || mode==9) {
    float t=U.x;
    float rim=max(smoothstep(.80,.97,abs(2.*t-1.)),smoothstep(.73,.95,abs(U.y)));
    float ribbing=pow(.5+.5*cos(156.*t+U.z*8.),6.);
    float denture=sin(63.*t+5.*U.y+2.*sin(t*64.));
    float lens=smoothstep(-.09,.09,-U.z)*(1.-rim);
    float gleam=pow(abs(dot(nml,normalize(vec3(.37,-.44,.72)))),16.);
    vec3 socket=vec3(.037,.052,.06)*(.8+.34*v)+vec3(.032,.036,.04)*ribbing;
    vec3 face=mix(vec3(.12,.162,.18),vec3(.47,.554,.56),v*.64+ribbing*.31);
    if(t<.31)face*=vec3(1.22,.62,.215);
    if(mode==9)face=vec3(.7,.53,.128)*(.56+.26*v);
    col=mix(socket,face,lens);
    col+=vec3(.019,.025,.03)*denture+vec3(.39,.455,.51)*gleam*(.2+.8*lens);
    col*=.86+.14*smoothstep(.04,.18,abs(U.z-.24));
  }else if(mode==4) col=mix(vec3(.031,.052,.061),vec3(.69,.75,.76),U.x)*(.59+v*.52);
  else if(mode==5) col=mix(vec3(.12,.117,.10),vec3(.987,.756,.182),U.x)*(.53+v*.50);
  else if(mode==6) {
    float n=textureLod(grain,W.xy*vec2(.225,.012),1.).x;
    col=mix(vec3(.091,.126,.155),vec3(.49,.545,.56),U.x)*(.61+.27*v+.21*n);
    col+=U.y*vec3(.38,.223,.088);
  }
  else {
    col=mix(vec3(.23,.261,.288),vec3(.912,.697,.208),U.x)*(.62+.65*v);
  }
 }else if(mode>1){
  float angle=atan(P.z-(mode==2?.369:.329),P.y-sign(P.y)*(mode==2?1.44:1.33));
  col=vec3(.043,.047,.051)+.009*(.5+.5*cos(24.*(angle+phase[mode%2])));
 }else{
  vec3 N=normalize(cross(dFdx(W),dFdy(W)));
  if(N.z<0.)N=-N;
  vec3 eye=vec3(shot.xy+vec2(sin(shot.z),-cos(shot.z))*22.*sin(tilt),.68+22.*cos(tilt));
  vec3 V=normalize(eye-W);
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
  // A reflected overhead steel frame traverses hood and glass continuously in world space.
  float rib=mod(W.y+.39*W.x+R.y*3.17+R.x*1.11+5.,38.)-19.;
  float occlusion=exp(-sq((abs(rib)-.61)/.149))+.43*exp(-sq(rib/.87));
  float glass=(1.-smoothstep(.09,.39,abs(P.y-(mode==0?.847:.61))))*(1.-smoothstep(.72,.95,abs(P.x)));
  col*=1.-(.092+.092*glass)*occlusion;
  col+=vec3(.032,.04,.045)*exp(-sq((rib-1.03)/.30))*(.73+glass);
  float wet=textureLod(grain,P.xy*vec2(.92,.74),.8).r;
  col+=.028*(wet-.51);
  float sideX=mode==0?P.x:-P.x;
  float width=mode==0?1.03:.95;
  float dy=P.y-(mode==0?1.898:-1.519);
  float scar=exp(-sq(dy/.426))*smoothstep(width-.201,width-.028,sideX);
  float damage=clamp(dent[mode]*174.,0.,.87);
  float scratch=sin(sideX*390.+17.*dy+.78*sin(21.*dy)+cloud*4.);
  float wrinkle=smoothstep(.39,.84,scratch);
  vec3 paint=mode==0?vec3(.94,.68,.21):vec3(.078,.094,.119);
  col=mix(col,paint,damage*scar*(.39+.54*wrinkle));
  col=mix(col,vec3(.043,.046,.039),damage*scar*.4*exp(-sq((sideX-width+.087+.028*sin(5.*dy))/.025)));
  col*=1.-.19*load*scar;
  float groove=sin(292.*sideX+3.25*sin(8.*dy)+dy*67.+.56*sin(60.*dy));
  float chips=smoothstep(.37,.67,textureLod(grain,P.xy*vec2(.48,.088),.28).b+.19*groove);
  float rub=(1.-smoothstep(.024,.093,abs(sideX-width+.071+.079*dy*dy+.012*sin(6.*dy))));
  float fracture=smoothstep(.23,.89,groove)*rub*damage*scar;
  col=mix(col,vec3(.11,.118,.12),fracture*.81);
  col=mix(col,vec3(.65,.672,.688),damage*rub*scar*chips*.63);
  // Light streaks across the damp clearcoat are anchored to the gantry, not to the screen.
  float lineA=exp(-sq((rib+2.56)/.67))+.56*exp(-sq((rib-2.07)/.33));
  col+=vec3(.105,.118,.122)*lineA*(.36+.5*glass+bank*.54);
  col+=vec3(.05,.053,.049)*smoothstep(.75,.97,wet)*smoothstep(.17,.62,bank)*.51;
  col*=vec3(.986,.991,.991);

 }
 float vign=dot((W.xy-shot.xy)*.068,(W.xy-shot.xy)*.068);
 float shadow=1.-.22*exp(-sq((W.y-56.+W.x*.52)*.73))-.098*exp(-sq((W.y-143.-W.x*.48)*.59));
 col=col*shadow*(1.-.205*vign);
 float gate=W.y+W.x*.39;
 float zone=abs(mod(gate+6.5,42.)-21.);
 float shade=.155*exp(-sq(zone/1.09))+.089*exp(-sq((zone-1.31)/.27));
 col*=1.-shade;
 vec2 now=vec2(gl_FragCoord.x,600.-gl_FragCoord.y)-sub;
 vec2 old=(prevClip.xy/prevClip.w*vec2(.5,-.5)+.5)*vec2(1280.,600.);
 geometry=vec4(old-now,gl_FragCoord.z,1.);
 color=vec4(clamp(col*vec3(.977,1.,1.026),.015,.986),1.);
}
