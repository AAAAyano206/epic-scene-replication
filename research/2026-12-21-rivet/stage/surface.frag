#version 330
in vec3 w;
uniform sampler2D roadmap,rough,mirror,shadow,scrape,pavement;
uniform vec3 eye,caster;
uniform vec4 bodies[3],extras[8];
float occlusion(vec2 p,vec4 body,vec2 extent){
 vec2 local=mat2(body.z,-body.w,body.w,body.z)*(p-body.xy);
 vec2 reach=max(vec2(0.),abs(local)-extent+.14);
 float r=length(reach);
 return .55*exp(-r*2.45)+.31*exp(-r*9.2);
}
uniform vec2 size;
uniform float span;
out vec4 col;
float occ(vec2 p,float lod){return textureLod(shadow,p,lod).r;}
float stripe(float d,float width){
 float feather=clamp(fwidth(d),.005,.12);
 return 1.-smoothstep(width-.5*feather,width+feather,abs(d));
}
void main(){
 vec2 p=w.xy;
 vec2 uv=p/8.4;
 vec3 v=normalize(eye-w);
 vec3 t=texture(roadmap,uv).rgb;
 vec2 patchCoord=p*vec2(.071,.108)+.095*texture(rough,p*.012).rg;
 vec2 fold=1.-abs(fract(patchCoord*.5)*2.-1.);
 vec3 aggregate=texture(pavement,fold).rgb;
 vec3 asphalt=texture(pavement,1.-abs(fract((p.yx*.042+p.xy*.057)*.5)*2.-1.)).rgb;
 t=mix(t,aggregate*.43+asphalt*.57,.29);
 float m=texture(rough,uv).r;
 float broad=texture(rough,p*.029).g;
 float wet=smoothstep(.32,.59,broad);
 float tint=.19+wet*.08;
 vec3 base=vec3(.063,.071,.068)+t*(.63+.27*broad);
 float t1=clamp((p.y+4600.)/500.,0.,1.);float t2=clamp((-p.y-2450.)/500.,0.,1.);
 float centre=(15.*sin(p.y/97.)+8.*cos(p.y/73.)+23.*sin(p.y/199.)+28.*sin(p.y/85.)*smoothstep(0.,1.,t1)*smoothstep(0.,1.,t2))*smoothstep(175.,595.,-p.y);
 float lateral=p.x-centre;
 float track=abs(fract((lateral+1.85)/3.7)-.5)*3.7;
 float crack=stripe(fract((p.y+1.5)/8.2)-.5,.002);
 base*=1.-.13*crack;
 float d=abs(abs(lateral+1.82)-.127);
 float dash=stripe(track,.083)*(1.-smoothstep(2.9,2.98,mod(p.y,8.)));
 float line=max(stripe(d,.064),stripe(abs(lateral)-12.7,.087));
 vec3 paint=mix(vec3(.88,.895,.863),vec3(.974,.709,.214),line);
 base=mix(base,paint,max(line,dash)*smoothstep(.07,.46,t.r+.092));
 base*=.83+.17*smoothstep(-12.,-3.,p.x);
 float island=abs(p.x-5.803);
 float limits=smoothstep(-.4,.2,p.y)*(1.-smoothstep(15.,17.,p.y));
 float chevron=stripe(mod(p.y+island*1.1,1.03)-.515,.115);
 float divider=max(stripe(island-.52,.069),chevron*(1.-smoothstep(.41,.49,island)));
 base=mix(base,vec3(.95,.67,.16),.85*divider*limits);
 float depth=length(w-eye);
 float perturb=(m-.58)+.52*(t.g-.4);
 vec2 scr=gl_FragCoord.xy/size;
 vec2 delta=vec2(perturb*.015,perturb*.049+(broad-.51)*.017);
 vec3 reflection=textureLod(mirror,clamp(scr+delta,.001,.999),.9+1.8*m).rgb;
 reflection+=textureLod(mirror,clamp(scr+delta*.47,.001,.999),2.+1.2*m).rgb;
 reflection*=.5;
 vec2 clip=.5+(p-caster.xy)/span;
 float coverage=step(.007,min(clip.x,clip.y))*step(max(clip.x,clip.y),.993);
 float contact=occ(clip,1.45);
 float soft=occ(clip,4.15);
 float aa=occ(clip,5.45);
 float grounded=clamp(1.-coverage*(.48*contact+.4*soft+.24*aa),.056,1.);
 // The high resolution map follows the rolling car. Distant tow vehicles
 // and the vault retain their own footprint after leaving its frustum.
 float ao=max(max(occlusion(p,bodies[0],vec2(.98,2.34)),occlusion(p,bodies[1],vec2(.98,2.34))),occlusion(p,bodies[2],vec2(1.68)));
 for(int j=0;j<8;j++)ao=max(ao,occlusion(p,extras[j],vec2(.96,2.1)));
 grounded=min(grounded,1.-ao);
 float fine=texture(rough,p*.98).r;
 float spec=clamp(.33+.257*wet+.46*pow(1.-max(0.,v.z),3.)-.32*m+.47*(.52-fine),.04,.76);
 vec2 contactUV=(p-caster.xy)/span+.5;
 float contactMap=occ(contactUV,3.);
 base*=.86+.44*(.67-fine);
 base*=.88+.12*smoothstep(-12.,-7.,p.x);
 base*=1.-.24*exp(-pow(abs(track-1.05)/.32,2.));

 float shade=.74+.26*smoothstep(-10.,3.,lateral);
 if(p.y<-160.)shade*=.81+.19*smoothstep(-.6,.18,sin(.063*p.y+.022*lateral));
 float edge=smoothstep(12.86,13.16,abs(lateral));
 vec3 water=vec3(.18,.24,.258)+vec3(.053)*texture(rough,p*vec2(.12,1.17)).x;
 if(p.y>128.)base=mix(base,water,edge);
 vec3 c=mix(base*grounded*shade,reflection*(.11+.89*grounded),spec);
 float pool=smoothstep(.2,.44,broad+.27*(fine-.47)+.18*(t.b-.4));
 c+=vec3(.126,.141,.151)*pow(1.-v.z,3.)*pool*grounded*shade;
 c=mix(c,vec3(.89,.89,.88),.081*grounded*smoothstep(.49,.69,fine));
 c*=.82+.21*smoothstep(.18,.61,t.g);
 c*=.91+.122*smoothstep(.16,.66,aggregate.g);
 c*=.88+.12*smoothstep(-11.0,1.,p.x);
 c=mix(c,vec3(.697,.733,.77),1.-exp(-.005*max(depth-10.,0.)));
 vec2 mark=(p+vec2(12.,32.))/vec2(24.,96.);
 if(min(mark.x,mark.y)>0.&&max(mark.x,mark.y)<1.) c*=1.-texture(scrape,mark).r*(.4+.4*fine);
 c*=1.-.71*exp(-max(0.,island-.17)*10.)*smoothstep(5.78,6.,p.y)*(1.-smoothstep(13.5,13.68,p.y));
 col=vec4(c,1.);
}
