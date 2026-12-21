#version 330
uniform vec3 eye;
uniform sampler2D hdri,atlas,roadmap;
uniform float time;
uniform vec3 police,bar;
uniform float lit;
uniform int type;
in vec3 w,n,local,base;
in vec2 uv;
flat in int mat;
in float broken;
out vec4 col;
float hash(vec2 v){return fract(52.982*fract(dot(v,vec2(.06711056,.00583715))));}
vec3 sky(vec3 r,float lod){
 vec2 u=vec2(atan(r.x,r.y)*.159155+.545,.5-asin(clamp(r.z,-1.,1.))*.31831);
 vec3 a=textureLod(hdri,u,lod).rgb;
 return min(vec3(2.6),pow(max(vec3(.0),a),vec3(.55))*vec3(1.05,1.09,1.1));
}
vec3 block(int i,vec2 pt){return texture(atlas,(vec2(i%3,i/3)+clamp(pt,.004,.996))/3.).rgb;}
float flash(float side){float t=fract(time*2.3+side);return float(t<.13||(t>.205&&t<.33));}
void main(){
 vec3 V=normalize(eye-w),N=normalize(n);if(dot(V,N)<0.)N=-N;
 vec3 r=reflect(-V,N);
 float fres=pow(1.-max(0.,dot(N,V)),4.);
 vec3 paint=vec3(.033,.038,.046);
 float d=length(eye-w);
 float a=clamp(N.z*.52+.52,.04,1.);
 float light=.31+.61*a+.21*max(0.,dot(N,normalize(vec3(.53,.1,.65))));
 vec3 c;
 if(type<3){
  float dirt=texture(roadmap,local.xy*.42+local.z*.68).g;
  vec3 refl=sky(r,1.1);
  float bottom=smoothstep(-.87,.15,local.z);
  float cavity=mix(.46,1.,bottom);
  if(mat==1)paint=vec3(.84,.838,.82);
  if(mat==2)paint=type==0?vec3(1.,.72,.023):vec3(.016,.198,.62);
  if(mat<3){
   c=paint*light*(.94+.15*dirt)+refl*(.23+.52*fres)*(.96-.66*broken);
   c*=.96+.04*sin(local.z*14.);
   c+=vec3(.04)*broken*hash(floor(local.yz*390.));
   float scar=texture(roadmap,vec2(local.y*.234,local.z*2.05+local.y*.092)).r;
   c=mix(c,vec3(.155,.169,.174)+sky(r,4.)*.22,broken*smoothstep(.395,.59,scar+.045*sin(local.z*270.+local.y*3.)));
   c*=1.-.51*broken*smoothstep(.32,.68,scar);
  }else if(mat==3){
   c=vec3(.028,.046,.05)+refl*vec3(.38,.46,.47)*(.6+fres);
   if(broken>.24){
    float glint=hash(floor(local.xy*77.+local.z*33.));
    c=mix(c,vec3(.047,.067,.078)+min(1.,pow(glint,22.))*vec3(.35),min(1.,broken*1.42));
   }
  }else if(mat==4){
   c=vec3(.088,.088,.091)*(.54+light*.72)+refl*(.027+.093*fres);
  }else if(mat==5||mat==6||mat==14){
   c=vec3(mat==6?.19:.12)*light+sky(r,mat==5?1.2:3.)*(mat==5?.64:mat==6?.39:.24);
  }else if(mat==7||mat==8){
   c=vec3(mat==8?.104:.137)*(.53+.62*light)+sky(r,3.)*(.055+.16*fres);
   c*=.77+.58*dirt;
  }else if(mat==9){
   c=vec3(.57,.023,.014)*(.6+light)*(.7+.26*step(.39,fract(local.z*79.)))*max(.18,1.-broken*1.5)+refl*.117;
  }else if(mat==10)c=vec3(1.1,1.08,1.02)*.84+refl*.31;
  else if(mat==11||mat==12){
   vec3 tint=mat==11?vec3(1.,.026,.018):vec3(.04,.22,1.);
   c=tint*(.46+1.9*flash(mat==11?.0:.5))*max(.03,1.-broken*1.35)+refl*.174+vec3(.42)*flash(mat==11?.0:.5)*max(.0,1.-broken*2.);
  }else if(mat==13)c=vec3(.82,.33,.035)*light;
  else if(mat==15)c=block(2,vec2(.5+local.x/.563,(-local.z-.037)/.205))*(.84+.31*light);
  else c=vec3(.08,.09,.1)*light+refl*.042;
  if(mat==1&&type==2&&local.z<-.38)c*=mix(.17,1.,smoothstep(-.58,-.42,local.z));
  if(mat==9)c*=1.-broken*.62;
  if(type==2&&abs(local.y)>1.12&&abs(local.y)<1.94&&local.z<-.15)c*=.3+.7*smoothstep(-.4,-.15,local.z);
  c*=cavity;
  if(type==2)c*=.81+.19*smoothstep(.04,.59,w.z);
  c*=.51+.49*smoothstep(0.,.22,w.z);
 } else if(mat==30||mat==31){
  c=block(mat==30?0:1,uv)*(.92+.43*light)+sky(r,4.)*(.028+.088*fres);
  c=mix(c,vec3(dot(c,vec3(.25,.655,.095))),.68)*vec3(.825,.857,.872);
  c+=vec3(.016,.019,.018);
  c+=sky(r,3.)*(.027+.065*fres);
  float dist=length(w-police);
  vec3 ray=w-bar;
  c+=mix(vec3(.038,.19,.96),vec3(1.,.042,.018),flash(.0))*.42*exp(-.069*dist*dist-5.*ray.z*ray.z)*lit*(.13+.87*max(flash(.0),flash(.5)));
  c*=.74+.26*smoothstep(.01,.57,w.z);
 } else if(mat==34||mat==35){
  c=base*light+sky(r,2.)*(.15+.235*fres);
  c*=.48+.52*smoothstep(.01,.18,w.z);
 } else if(mat==39){c=base;
 } else if(mat>=40){
  vec2 p=vec2(abs(n.x)>.5?w.y:w.x,-w.z);
  vec2 rep=mat==44?vec2(4.,5.8):vec2(3.46,3.56);
  vec2 cell=fract(p/rep);
  vec2 t=fract(p/(rep*vec2(5.,6.)));
  float colvar=hash(floor(p/rep));
  vec3 face=block(mat==40?3:mat==41?4:mat==42?5:mat==43?8:4,t);
  float line=step(.06,cell.x)*step(.045,cell.y);
  float glass=step(.16,cell.y)*step(.094,cell.x)*line;
  float window=.51+.31*colvar;
  c=mix(vec3(.24,.27,.29),face*(.48+.54*light),.83)*(.76+.22*line);
  c=mix(c,c*vec3(.41,.52,.6)*window+vec3(.085,.125,.156)+sky(r,4.5)*.15,glass*.83);
  c*=base*(.72+.48*smoothstep(.0,21.,w.z));
  c+=vec3(.44,.32,.14)*float(colvar>.946)*glass;
  if(mat==44){
   float h=hash(vec2(floor(p.x/11.),9.));
   vec2 within=fract(vec2(p.x/11.,p.y*.155));
   if(h>.51)within.x=1.-within.x;
   c=block(h<.23?5:7,within)*vec3(.75,.79,.73)*(.81+.43*h);
  }
  if(mat==40)c=face*(.46+.33*colvar)*(.83+.15*line);
  c*=.88+.12*step(.03,fract(p.y/3.5));
  c*=mix(.8,1.,smoothstep(3.,10.,w.z));

 } else {
  vec3 grunge=block(6,fract(vec2((abs(n.x)>.5?w.y:w.x)*.24,-w.z*.127)));
  float grain=texture(roadmap,(w.xy+w.z)*.4).r;
  c=base*light;
  if(mat==26||mat==27||mat==28)c*=.65+.52*grain+.36*grunge.r;
  if(mat==27){
   c=grunge*(.91+.67*light)*(.48+.57*smoothstep(.0,4.,w.z));
   c*=.73+.23*step(.012,fract(w.z*.8));
  }
  if(mat==25||mat==26){
   c*=.83+.27*grain;
   c*=.64+.36*smoothstep(.205,.85,w.z);
   c*=.87+.13*step(.05,fract((w.x+w.y)*.34));
  }
  if(mat==28)c+=vec3(.0,.043,.04);
  if(mat==26&&abs(w.x-5.803)<.19&&w.z<.31){
   float caution=step(.5,fract((w.y+.7*w.z)*.82));
   c*=mix(vec3(.24,.22,.21),vec3(1.67,1.19,.37),caution);
  }
 }
 if(type==2&&w.z>.02){
  vec3 ray=w-bar;
  c+=mix(vec3(.029,.14,1.),vec3(1.,.051,.018),flash(.0))*.71*exp(-4.3*dot(ray,ray))*lit*max(flash(.0),flash(.5));
 }
 float fog=1.-exp(-max(0.,d-7.)*.0037);
 c=mix(c,vec3(.976,.986,1.),fog);
 col=vec4(c,1.);
}
