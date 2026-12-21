#version 330
uniform vec3 eye;
uniform bool measured,trace,taurus;
uniform sampler2D bankView;
uniform vec2 drawsize;
uniform sampler2D citytex,bodytex,bridge,fracture,belly,tailtex,rearplate;
uniform mat3 ori;

uniform sampler2D hdri,atlas,roadmap;
uniform float time;
uniform vec3 police,bar;
uniform float lit;
uniform int type,extra;
uniform sampler2D cement;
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
vec3 plate(vec2 pt){
 // Separate registrations for the trucks, by transposing two glyphs.
 if(type==1&&pt.y>.225&&pt.y<.927){
  if(pt.x>=.532&&pt.x<.683)pt.x+=.151;
  else if(pt.x>=.683&&pt.x<.834)pt.x-=.151;
 }
 if(taurus&&type==2){
  if(pt.y>.225&&pt.y<.927){
   if(pt.x>=.689&&pt.x<.836)pt.x+=.147;
   else if(pt.x>=.836&&pt.x<.983)pt.x-=.147;
  }
  return block(2,pt)*vec3(.65,.81,.91);
 }
 return block(2,pt);
}
float flash(float side){float t=fract(time*2.3+side);return float(t<.13||(t>.205&&t<.33));}

// The video panorama is fixed in the same metric world as the reflected subject.
vec3 walls(vec3 pos,float lod){
 float period=clamp(23.*float(textureSize(citytex,0).x)/768.,48.,132.);
 float u=(pos.y+25.+pos.x*.137)/period;
 float h=max(0.,pos.z);
 float v=mix(.985,.218,clamp(h/24.,0.,1.));
 if(h>24.)v=.65-.41*fract(h/19.);
 return textureLod(citytex,vec2(u,v),lod).rgb;
}
vec3 district(vec3 pt,vec3 r,float lod){
 float t=max(.1,(21.-sign(r.x)*pt.x)/max(.04,abs(r.x)));
 vec3 samplept=pt+t*r;
 vec3 facade=walls(samplept,lod);
 float air=smoothstep(18.,32.,samplept.z)*smoothstep(.02,.46,r.z);
 vec3 base=mix(facade*vec3(.76,.8,.84),vec3(.93,.955,.991),air);
 float road=1.-smoothstep(-2.,.5,samplept.z);
 vec3 ground=.21+textureLod(roadmap,(pt.xy+r.xy*6.)/8.4,lod+1.).rgb*.28;
 return mix(base,ground,road);
}
vec3 coat(vec3 reflectDir,float lod){
 vec3 a=district(w,reflectDir,lod);
 vec3 b=sky(reflectDir,lod);
 return a*.76+min(vec3(1.25),b)*.24;
}
vec3 policeglass(vec3 N,vec3 V,vec3 r,vec3 ln,float fres){
 float vertical=clamp((local.z-.265)/.414,0.,1.);
 bool side=abs(ln.x)>.61;
 float across=side?(local.y+1.33)/2.23:.5+local.x/1.7;
 vec2 pane=vec2(across,1.-vertical);
 vec2 body=vec2(.30+across*.335,.383+.098*(1.-vertical));
 vec3 film=texture(bodytex,body).rgb;
 vec3 dark=vec3(.047,.063,.070);
 vec3 filmTint=min(vec3(.42),film)*vec3(.36,.41,.43);
 vec3 glare=coat(r,1.7);
 vec3 color=mix(dark+filmTint,glare*vec3(.82,.94,.97),.33+.44*fres+.11*vertical);
 if(!side){
  vec2 uv=vec2(.136+.73*clamp(across,.01,.99),.19+.23*(1.-vertical));
  vec3 inside=texture(rearplate,uv).rgb;
  color=mix(color,inside*(.75+.16*fres),local.y>0.?.12:.58);
  color*=.9+.1*smoothstep(.0,.145,fract(vertical*15.));
 }
 color=color*vec3(.91,.855,.806);
 float start=side?(local.x>0.?1.0333:.60):1.475;
 float broke=smoothstep(start,start+.063,time);
 vec3 glass=texture(fracture,pane).rgb;
 float debris=textureLod(fracture,pane,0.).b;
 float lateral=smoothstep(.04,.31,vertical)*smoothstep(.03,.17,across)*(1.-smoothstep(.82,1.,across));
 if(side){
  float opening=smoothstep(.20,.72,lateral+.15*debris)*broke;
  if(opening>.6 && debris<.81) discard;
  color=mix(color,vec3(.053,.061,.065)+glare*.33*glass.b+glass.g*.19,broke);
 } else {
  float field=clamp(1.45*glass.r+.31*glass.g+.09*glass.b,.0,.93);
  color=mix(color,vec3(.063,.081,.084)+field*vec3(.38,.4,.42)+glare*.11,broke*.73);
 }
 return color;
}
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
  vec3 ln=transpose(ori)*N;
  vec3 refl=coat(r,1.3);
  float bottom=smoothstep(-.87,.15,local.z);
  float cavity=mix(.46,1.,bottom);
  if(mat==1)paint=vec3(.732,.736,.725);
  if(mat==2)paint=type==0?vec3(.889,.515,.041):vec3(.025,.158,.431);
  if(extra>0&&mat==2)paint=extra==1?vec3(.71,.742,.71):(extra==2?vec3(.12,.175,.202):vec3(.89,.535,.086));
  if(mat<3){
   float shoulder=smoothstep(.08,.49,local.z);
   float clearcoating=mat==0?.35:mat==1?.156:.235;
   float dust=.47+.47*smoothstep(-.64,-.1,local.z);
   c=paint*light*(.91+.14*dirt)+refl*(clearcoating+.62*fres+.12*shoulder)*(.98-.60*broken);
   c+=pow(max(0.,dot(r,normalize(vec3(-.3,.46,.73)))),42.)*vec3(.15,.159,.16)*dust;
   if(mat==0)c*=.67+.59*smoothstep(.02,.74,refl.r);
   if(type==2&&mat==0&&local.y< -2.05&&local.z<.36){
     vec2 t=vec2(.50+local.x*.37,.666-local.z*.415);
     float gap=smoothstep(.53,.66,abs(local.x))+smoothstep(.055,.17,local.z);
     c=mix(c,texture(rearplate,t).rgb*.78,clamp(gap*.23,0.,.23)*smoothstep(.38,.89,abs(ln.y)));
   }
   if(type<2&&mat==2&&extra==0){
     // Dirt and wet clearcoat fixed in truck coordinates. Restrict trim to the tailgate face.
     float filth=texture(roadmap,vec2(local.y+local.x,local.z*3.01+local.x*.28)).r;
     float band=(1.-smoothstep(-.37,.51,local.z));
     c*=.73+.25*smoothstep(.03,.96,local.z)+.23*(filth-.27)*band;
     c+=.066*refl*(.6+fres);
     if(local.y< -2.675 && abs(ln.y)>.56){
       float x=abs(local.x);
       if(x<.817 && local.z<.34){
         c*=.78+.21*smoothstep(.022,.17,abs(local.z+.21));
         if(local.z>.273)c*=.28;
         if(x<.168&&abs(local.z-.146)<.041)c=vec3(.052)+.088*refl;
         if(x<.255&&abs(local.z+.146)<.079)c=plate(vec2(.5+local.x/.52,(.079-local.z-.146)/.158))*.84+.04*refl;
         if(x>.683&&local.z>.10&&local.z<.21)c=mix(c,vec3(.083,.076,.071),.79);
       }
     }
     if(abs(ln.x)>.74&&local.y< -1.04&&local.z>.27)c*=.36;
   }
   if(type==2&&abs(ln.x)>.67){
    vec2 xy=vec2(.397+local.y*.035,.58-local.z*.36);
    vec3 paper=texture(bodytex,xy).rgb;
    float detail=textureLod(bodytex,xy,1.).r-textureLod(bodytex,xy,4.).r;
    c*=1.+.25*detail;
    c+=.085*min(.32,paper.g)*smoothstep(.3,.54,dirt);
   }
   c*=.91+.041*sin(local.z*14.)+.11*dirt;
   c=mix(c,c*vec3(.66,.69,.68),smoothstep(.16,.61,-local.z)*(.62+.35*dirt));
   c+=vec3(.04)*broken*hash(floor(local.yz*390.));
   float scar=texture(roadmap,vec2(local.y*.234,local.z*2.05+local.y*.092)).r;
   c=mix(c,vec3(.155,.169,.174)+sky(r,4.)*.22,broken*smoothstep(.395,.59,scar+.045*sin(local.z*270.+local.y*3.)));
   c*=1.-.51*broken*smoothstep(.32,.68,scar);
  }else if(mat==3){
   if(type==2)c=.79*policeglass(N,V,r,ln,fres)+vec3(.026,.03,.031)+.059*sky(r,2.);
   else c=mix(vec3(.049,.062,.071),refl,.33+.51*fres);
   float cloud=smoothstep(.08,.38,r.z);
   c+=vec3(.074,.082,.088)*cloud*(1.-.62*broken);
   c*=.89+.12*smoothstep(.26,.49,local.z);
  }else if(mat==4){
   c=vec3(.088,.088,.091)*(.54+light*.72)+refl*(.027+.093*fres);
  }else if(mat==5||mat==6||mat==14){
   c=vec3(mat==6?.19:.12)*light+sky(r,mat==5?1.2:3.)*(mat==5?.64:mat==6?.39:.24);
  }else if(mat==7||mat==8){
   c=vec3(mat==8?.104:.137)*(.53+.62*light)+sky(r,3.)*(.055+.16*fres);
   c*=.83+.68*dirt;
   if(type==2&&local.z<-.39){
    vec2 under=vec2(.5+local.y/5.12,.5+local.x/2.03);
    vec3 metal=texture(belly,vec2(.069,.112)+under*vec2(.851,.764)).rgb;
    c=mix(c,metal*(.29+.65*light)+refl*.06,.69*smoothstep(.30,.60,-local.z));
   }
  }else if(mat==9){
   c=vec3(.57,.023,.014)*(.6+light)*(.7+.26*step(.39,fract(local.z*79.)))*max(.18,1.-broken*1.5)+refl*.117;
  }else if(mat==10)c=vec3(.85,.86,.84)*(.59+.32*abs(ln.y)+.045*sin(155.*local.x))+refl*.145;
  else if(mat==11||mat==12){
   vec3 tint=mat==11?vec3(1.,.026,.018):vec3(.04,.22,1.);
   c=tint*(.46+1.9*flash(mat==11?.0:.5))*max(.03,1.-broken*1.35)+refl*.174+vec3(.42)*flash(mat==11?.0:.5)*max(.0,1.-broken*2.);
  }else if(mat==13)c=vec3(.82,.33,.035)*light;
  else if(mat==15)c=plate(vec2(.5+local.x/.563,(-local.z-.037)/.205))*(.84+.31*light);
  else c=vec3(.08,.09,.1)*light+refl*.042;
  if(mat==1&&type==2&&local.z<-.38)c*=mix(.17,1.,smoothstep(-.58,-.42,local.z));
  if(mat==9){
   vec2 tailuv=vec2(.5+local.x*.29,.54-.28*local.z);
   float fluting=texture(tailtex,tailuv).r;
   c*=.73+.29*fluting;
   vec2 rt=vec2(.02+.036*(1.-smoothstep(.55,.92,abs(local.x))),.666-.42*local.z);
   c=mix(c,texture(rearplate,clamp(rt,vec2(.022,.595),vec2(.086,.809))).rgb,.56);
   c+=vec3(.26,.094,.04)*pow(max(.0,dot(N,V)),18.)*smoothstep(-.23,.025,local.z);
   c*=.55+.41*smoothstep(.03,.24,local.z);
   c*=1.-broken*.62;
   if(type==2)c*=1.-.44*smoothstep(1.1,1.8,time);
   c+=.095*refl;
  }
  if(type==2&&abs(local.y)>1.12&&abs(local.y)<1.94&&local.z<-.15)c*=.3+.7*smoothstep(-.4,-.15,local.z);
  c*=cavity;
  // Project axle-local photographic hub detail. UVs belong to the original
  // vertex before angular integration, so the detail turns with the rim.
  if(uv.x>.1){
   float rad=type==2?.3514:.4114;
   vec2 axle=vec2(local.y-base.y,base.z-local.z)/rad;
   float radius=length(axle);
   vec2 hubCoord=vec2(.2478,.6845)+axle*vec2(.0596,.104);
   vec3 hub=texture(bodytex,hubCoord).rgb;
   float radial=abs(ln.x);
   float face=smoothstep(.025,.101,abs(local.x-base.x));
   if(mat==4){
    float tread=fract(atan(axle.x,axle.y)*12.10+abs(local.x-base.x)*5.5);
    float rib=smoothstep(.24,.3,fract((local.x-base.x)*22.4));
    c=vec3(.092,.098,.103)*(.94+.36*light)*(.72+.26*rib+.16*smoothstep(.22,.33,tread))+refl*.029;
   }
   c=mix(c,hub*(.61+.61*light)+.08*refl,face*radial*(1.-smoothstep(.76,.98,radius))*.88);
   c+=vec3(.012,.014,.017);
  }else if(type==2){
   if(local.z<-.34&&abs(local.x)<.73){
    vec2 under=vec2(.516+local.y*.174,.5+local.x*.371);
    vec3 chassis=texture(belly,clamp(under,vec2(.045,.125),vec2(.96,.875))).rgb;
    float patch=.12*smoothstep(.34,.55,-local.z)*(.30+.68*abs(ln.z));
    c=mix(c,chassis*(.33+.49*light)+.04*refl,patch);
   }
   if(abs(local.x)>.68&&abs(local.y)>.96&&abs(local.y)<1.94&&local.z<-.09){
    c=min(c,vec3(.059+.21*smoothstep(-.35,.01,local.z)));
   }
  }
  if(taurus&&type==2){
   if(mat==9)c*=.71+.12*smoothstep(.51,.86,abs(local.x));
   if(mat==3)c*=.76+.16*abs(ln.x);
   if(mat==1&&abs(ln.x)>.71&&local.z<.24){
    float d=abs(local.z+.182);
    c=mix(c,vec3(.057,.077,.11)+refl*.15,1.-smoothstep(.026,.029,d));
    c*=1.-.64*(1.-smoothstep(.003,.006,abs(d-.069)));
   }
  }
  if(type==2&&uv.y<-.5&&mat!=3){
   // Chassis parts have a distinct contact shadow, oxide and ridged sheen.
   vec3 grime=texture(roadmap,local.xy*1.29+local.z*.51).rgb;
   float rust=smoothstep(.31,.64,grime.r);
   float exposure=.52+.48*smoothstep(.25,.69,-local.z);
   vec3 tint=mat==6?vec3(.275,.27,.251):vec3(.119,.127,.136);
   vec3 worn=mix(tint,vec3(.24,.15,.105),rust*.34);
   c=(worn*(.52+.57*light)*(.53+grime.g)+refl*(.052+fres*.165))*exposure;
  }
  if(type==2){
   // Reflected sky from above the overturned floor. Dust and tool marks use body coordinates.
   float up=smoothstep(.14,.86,-ori[2].z);
   if(uv.x<.1&&local.z<-.288&&abs(local.x)<.852){
    vec2 u=vec2(.516+local.y*.174,.5+local.x*.371);
    vec3 patina=texture(belly,clamp(u,vec2(.045,.125),vec2(.96,.875))).rgb;
    float lift=up*smoothstep(.288,.52,-local.z);
    c+=lift*((.077+.18*max(.0,N.z))*patina+.035*sky(r,3.));
    if(uv.y<-.5)c+=lift*(.064+.074*max(.0,N.z))*vec3(1.,.9,.765);
   }
   if(mat==9||mat==0){
    vec2 u=vec2(local.x+.72*local.y,local.z*1.7+local.x*.15);
    float grime=texture(roadmap,u).g;
    c+=vec3(.095,.085,.076)*grime*(.52+.67*up);
    c+=up*vec3(.033,.037,.04)*smoothstep(.06,.42,w.z);
   }
   c*=.81+.19*smoothstep(.04,.59,w.z);
  }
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
  if(mat==35)c+=vec3(.065,.06,.05)*smoothstep(.1,.9,abs(dot(N,V)));
  c*=.48+.52*smoothstep(.01,.18,w.z);
 } else if(mat==39){c=base;
 } else if(mat>=40){
  vec3 loc=vec3(w.x,abs(n.x)>.51?w.y:w.x+w.y,w.z);
  float deriv=max(length(dFdx(loc)),length(dFdy(loc)));
  float lod=clamp(log2(deriv*30.),.24,6.);
  vec3 wall=walls(loc,lod);
  c=wall*(.77+.35*light)*base;
  if(mat==46){
   c=textureLod(citytex,vec2(.376+w.x*.0087,.83-.0094*w.z),1.1).rgb;
   c=mix(vec3(.796,.817,.849),c,.13+.50*smoothstep(0.,31.,w.z));
  }
  if(mat==44){
   float photowidth=clamp(float(textureSize(bridge,0).x)*.021,28.,107.);
   vec2 view=vec2(w.y/photowidth+.283,.774-.0302*w.z);
   vec3 bank=texture(bridge,view).rgb;
   c=mix(c,bank*(.76+.17*light),.68)*(.61+.39*smoothstep(.0,4.,w.z));
  }
  c*=.78+.22*smoothstep(.1,13.,w.z);
  if(mat>=40&&mat<44) {
    float variation=.81+.20*sin(floor(w.y/32.)*2.71828);
    c*=variation;
    c=mix(c,vec3(dot(c,vec3(.24,.67,.09))),.22);
  }
  if(measured && eye.z>0.){
   vec2 plane=gl_FragCoord.xy/drawsize;
   plane.y=.294+.323*plane.y;
   vec4 surveyed=texture(bankView,plane);
   vec3 facade=surveyed.rgb*vec3(.85,.879,.914)+vec3(.043,.051,.054);
   c=mix(c,facade,.57*smoothstep(.09,.92,surveyed.a));
  }
 } else {
  vec3 grunge=block(6,fract(vec2((abs(n.x)>.5?w.y:w.x)*.24,-w.z*.127)));
  float grain=texture(roadmap,(w.xy+w.z)*.4).r;
  c=base*light;
  if(mat==26||mat==27){
   vec2 st=vec2(abs(n.x)>.45?w.y:w.x,-w.z)/4.;
   c=mix(c,texture(cement,st).rgb*(.53+.47*light),.52);
  }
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
 float fog=1.-exp(-max(0.,d-6.)*.0059);
 if(type==4)fog=max(fog,smoothstep(135.,235.,d));
 c=mix(c,vec3(.852,.883,.911),fog);
 if(trace && mat==35)c=mix(vec3(.195,.071,.021),vec3(.998,.567,.046),smoothstep(.12,.9,abs(dot(V,N))));
 float zone=1.-smoothstep(-5200.,-2800.,w.y);
 float shaft=(1.-smoothstep(-.7,.32,sin(.063*w.y+.022*w.x)))*.13*(1.-smoothstep(-530.,-150.,w.y));
 c*=vec3(1.036,.992,.973)+zone*vec3(.053,.013,-.039)-shaft;
 col=vec4(c,1.);
}
