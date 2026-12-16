#version 330
uniform vec3 eye;
uniform vec2 resolution;
uniform int mode,car;
uniform bool mirror;
uniform sampler2D diff,disp,rough,reflection,panA,panB,panC;
uniform vec3 centre[3],axle[12];
uniform vec4 broken,ramp,lanes,loose;
uniform vec2 trim;
uniform float slope,clockTime;
uniform mat4 model;
in vec3 at,nn,base,local;
in float strain;
in vec4 now,before;
flat in int role;
layout(location=0)out vec4 result;
layout(location=1)out vec2 flow;
const float PI=3.14159265;
const vec3 fog=vec3(.714,.785,.811);
const vec3 sun=vec3(-.384,.317,.867);
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float hash(vec2 a){
    vec3 p=fract(a.xyx*vec3(.1031,.1030,.0973));
    p+=dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
}
float noise(vec2 a){
    vec2 p=floor(a),f=fract(a);f=f*f*(3.-2.*f);
    return mix(mix(hash(p),hash(p+vec2(1,0)),f.x),
        mix(hash(p+vec2(0,1)),hash(p+vec2(1,1)),f.x),f.y);
}
vec3 sky(vec3 dir,float blur){
    float u=atan(dir.y,dir.x)*.477465+.45;
    float v=.68-asin(clamp(dir.z,-1.,1.))*.957;
    vec2 st=vec2(fract(u)*.84+.08,clamp(v,.03,.98));
    int face=int(mod(floor(u),3.));
    vec2 other=st+vec2(-.84,0.);
    float soft=smoothstep(.85,1.,fract(u));
    vec3 a;
    if(face==0)a=mix(texture(panA,st,blur).rgb,texture(panB,other+vec2(0,.071),blur).rgb,soft);
    else if(face==1)a=mix(texture(panB,st+vec2(0,.071),blur).rgb,texture(panC,other-vec2(0,.106),blur).rgb,soft);
    else a=mix(texture(panC,st-vec2(0,.106),blur).rgb,texture(panA,other,blur).rgb,soft);
    return mix(a,vec3(.437,.565,.636),smoothstep(.4,.77,dir.z));
}
vec3 environment(vec3 p,vec3 d,float gloss){
    vec3 c=sky(d,gloss);
    float band=.22*smoothstep(.09,-.035,d.z);
    c=mix(c,vec3(.163,.192,.215)+vec3(.072,.092,.11)*noise(p.xy*.4+d.xy*2.),smoothstep(.07,-.07,d.z));
    if(abs(d.x)>.01){
        float s=(d.x>0.?lanes.y:lanes.x)-p.x;
        vec3 hit=p+d*(s/d.x);
        float lamp=abs(mod(hit.y+8.,32.)-16.);
        if(hit.z<.88&&hit.z>.10){
            float edge=smoothstep(.094,.04,abs(hit.z-.72));
            c=mix(c,vec3(.09,.115,.123)+edge*.51,.71);
        }
        if(hit.z>.1&&hit.z<9.2&&lamp<.119)c*=.34;
    }
    return c;
}
float ao(vec3 p){
    float occ=1.;
    for(int j=0;j<3;j++){
        vec3 d=p-centre[j];
        float body=sq(d.x*.704)+sq(d.y*.38);
        float dark=.84*exp(-body*1.18)*exp(-.65*max(d.z*-1.-.93,0.));
        occ*=1.-dark;
        if(body<4.){
            for(int k=0;k<4;k++){
                vec3 e=p-axle[j*4+k];
                occ*=1.-.91*exp(-sq(e.x*5.)-sq(e.y*4.1)-sq(max(-e.z-.345,0.)*5.));
            }
        }
    }
    return occ;
}
float band(float dist,float radius){
    float t=clamp(fwidth(dist)*.63,.003,.38);
    return 1.-smoothstep(radius-t,radius+t,abs(dist));
}
vec3 sea(vec3 d){
    float s=noise(at.xy*vec2(.78,2.7))+noise(at.xy*vec2(1.94,7.6))*.41;
    return mix(vec3(.061,.132,.152),vec3(.464,.595,.63),sat(.48*s+.2*noise(at.xy*.14)));
}
vec3 surface(vec3 d){
    vec2 p=at.xy;
    float t=max(p.y-lanes.z,0.);
    float z=slope*(t<lanes.w?t*t*.5/lanes.w:t-.5*lanes.w);
    float bend=max(t-75.,0.);
    z-=slope*(bend<lanes.w?bend*bend*.5/lanes.w:bend-.5*lanes.w);
    if(p.x<lanes.x-.15||p.x>lanes.y+.15+z||(p.x>3.63&&p.x<z-2.61))discard;
    vec2 uv=p/3.81;
    float h=texture(disp,uv).r;
    float wet=texture(rough,uv).r;
    vec3 tint=texture(diff,uv).rgb;
    float joint=mod(p.y+2.3,22.)-11.;
    float dist=length(at-eye);
    float patch=noise(p*vec2(.56,.183))*.6+noise(p*vec2(1.73,.976))*.28+noise(p*5.)*.12;
    float film=smoothstep(.25,.76,patch-.19*(wet-.5));
    float stripe=max(band(p.x-lanes.x-.38,.068),band(p.x-z-lanes.y+.38,.068));
    float dash=smoothstep(.0,.086,mod(p.y,6.6)-3.5);
    stripe=max(stripe,band(p.x+1.48,.066)*dash);
    stripe=max(stripe,band(p.x-1.65,.057)*dash*(1.-smoothstep(.2,2.7,z)));
    if(z>.65){
        stripe=max(stripe,max(band(p.x-3.21,.072),band(p.x-z+2.22,.072))*smoothstep(.65,3.8,z));
    }
    vec3 col=(tint*vec3(.52,.60,.652)+vec3(.039,.05,.064))*(.895+.18*patch);
    col*=.88+.12*smoothstep(.03,.13,abs(mod(p.x+3.86,3.6)-1.8));
    col=mix(col,vec3(.73,.765,.74)*(.6+.49*h),stripe*smoothstep(.12,.4,patch+h*.34));
    col*=1.-.63*band(joint,.044);
    col+=band(abs(joint)-.081,.017)*.145;
    float fade=1.-smoothstep(35.,105.,dist);
    vec2 du=vec2(texture(disp,uv+vec2(.005,0)).x-h,texture(disp,uv+vec2(0,.005)).x-h);
    vec2 pos=now.xy/now.w*.5+.5;
    vec2 delta=(du*vec2(.024,.053)+(patch-.5)*vec2(.006,.023))*(1.23-film*.85)*fade;
    vec2 st=clamp(pos+delta,.002,.998);
    vec3 ref=texture(reflection,st).rgb*.46;
    vec2 rad=vec2(.0018,.0084)*(1.39-.84*film);
    ref+=.19*(texture(reflection,st+rad).rgb+texture(reflection,st-rad).rgb);
    ref+=.08*(texture(reflection,st+rad*2.69).rgb+texture(reflection,st-rad*2.69).rgb);
    float sheen=.135+film*.32+.38*pow(1.-sat(d.z),3.);
    float form=ao(at);
    col=mix(col,ref,sheen*(1.-stripe*.49))*form;
    float fringe=min(p.x-lanes.x,lanes.y+z-p.x);
    col*=mix(.35,1.,smoothstep(0.,1.24,fringe));
    return col;
}
// Nearest and second-nearest shard centre give irregular radial glazing fractures.
vec2 facets(vec2 p){
    vec2 cell=floor(p),u=fract(p);
    vec2 dst=vec2(30.);
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
        vec2 k=vec2(i,j);
        float z=length(k-u+vec2(hash(cell+k),hash(cell+k+1.92)));
        dst=vec2(min(dst.x,z),min(dst.y,max(dst.x,z)));
    }
    return dst;
}
vec3 carbody(vec3 n,vec3 d){
    if(car==0&&mode==1){
        if(trim.y>.5&&local.x>.98&&local.z>1.17&&local.z<1.43&&abs(local.y-.56)<.237)discard;
        if(trim.x>.5&&local.x<-.74&&local.z>1.866&&local.y<1.01)discard;
        if(loose.w>.5&&local.x<-.96&&local.z<.494&&abs(local.y)<1.165)discard;
        if(loose.z>.5&&local.x<-.42&&local.y>2.162&&local.z<.539-.061*sin(local.x*50.))discard;
        if(role==6&&((local.x>0.&&loose.x>.5)||(local.x<0.&&loose.y>.5)))return vec3(.07,.079,.085)+.031*noise(local.xz*120.);
    }
    vec3 r=reflect(-d,n);
    float up=sat(.51+.48*n.z),nl=sat(dot(n,sun));
    float nv=sat(dot(n,d));
    float spec=pow(sat(dot(r,sun)),122.);
    float sheen=pow(1.-nv,4.);
    vec3 ref=environment(at,r,1.18);
    float ambient=.42+.46*up+.19*nl;
    float lower=1.-smoothstep(.06,.88,at.z);
    vec3 c=vec3(.1);
    if(role==0||role==1){
        vec3 color=car==0?vec3(.037,.044,.054):car==1?vec3(1.01,.755,.026):vec3(.571,.811,.921);
        if(role==1)color=vec3(.827,.871,.872);
        c=color*ambient;
        c+=ref*mix(.081+float(car==0&&role!=1)*.151,.87,sheen)*(.86+up*.23);
        c+=spec*vec3(.92,.853,.80);
        // Road salt collects on the rocker below door height.
        float fleck=noise(local.yz*vec2(72.,310.));
        if(mode==1)c+=vec3(.115,.098,.084)*smoothstep(.10,.84,fleck)*(1.-smoothstep(.28,.71,local.z));
    }else if(role==2){
        c=vec3(.018,.037,.058)*ambient+ref*(.33+.593*sheen)+spec;
        c+=vec3(.095,.125,.147)*smoothstep(1.21,1.83,local.z);
        c*=.94+.06*noise(local.xy*vec2(92.,35.)+local.z*76.);
        if(car==0){
            vec3 m=abs(transpose(mat3(model))*n);
            float hit=m.y>m.x?(local.y>0.?broken.x:broken.y):(local.x<0.?broken.z:broken.w);
            if(m.y<=m.x&&local.y<-.16)hit*=.41+.35*smoothstep(1293.,1350.,clockTime/.318);
            if(hit>.03){
                vec2 pt=vec2(m.y>m.x?local.x:local.y,local.z);
                vec2 f=facets(pt*21.);
                float cracks=(1.-smoothstep(.006,.052,f.y-f.x))*hit;
                c=mix(c,vec3(.82,.857,.876),cracks*.8);
                float chipped=smoothstep(.0,.18,(hit-.384)*1.22-noise(pt*7.14)-.29*noise(pt*29.7));
                c*=1.-.69*chipped;
                c*=1.-.18*hit;
            }
        }
    }else if(role==3){
        float radial=length(local.yz);
        float rr=car==0?.369:.329;
        float groove=abs(sin(atan(local.z,local.y)*101.+local.x*73.));
        float tread=smoothstep(.87,.96,radial/rr);
        c=(vec3(.070,.077,.082)*(.71+.41*up)+ref*.048+sheen*.054)*(.87+.13*smoothstep(.14,.28,groove)*tread);
        c+=.035*band(radial-rr*.785,.003);
    }else if(role==4||role==11){
        c=vec3(.093,.104,.111)*ambient+ref*(role==4?.38:.64)+spec;
    }else if(role==5)c=vec3(.57,.081,.029)*ambient+ref*.081;
    else if(role==6){
        float x=length(vec2(abs(local.x)-.57,local.z-.87));
        float halo=1.-smoothstep(.009,.024,abs(x-.147));
        c=.18*ref+vec3(.119,.136,.15)*(.7+.4*cos(local.z*113.));
        c+=vec3(1.32,1.18,.88)*(halo+.7*exp(-x*x*510.)+.15*band(local.z-.87,.008));
        if(car>0)c=vec3(.91,.969,.985);
    }else if(role==7){
        if(car==0&&local.z<.53)return vec3(.112,.028,.019);
        float st=smoothstep(-.12,.14,sin(98.*local.z));
        float line=band(abs(local.z-.77)-.084,.014);
        c=vec3(.37,.007,.011)*(.58+.41*st)+ref*.091;
        c+=vec3(1.,.055,.024)*(.27*st+line+.36*float(car>0));
    }
    else if(role==8)c=vec3(.096,.098,.102)*(.34+up*.76+nl*.28)+ref*.077;
    else c=vec3(.048,.055,.066)*ambient+ref*.071;
    if(car==0&&mode==1&&strain>.028&&(role==0||role==1||role==10||role==11)){
        vec2 uv=abs(n.z)>.68?local.xy:vec2(local.x+local.y,local.z);
        float g=noise(uv*vec2(11.,86.))+noise(uv*vec2(1.84,207.))*.7;
        float bare=smoothstep(.15,.69,strain)*smoothstep(.77,1.25,g);
        float brush=abs(sin(uv.y*306.+noise(uv*12.)*1.77));
        vec3 steel=mix(vec3(.164,.17,.172),vec3(.493,.472,.412),brush)*(.7+.26*up);
        c=mix(c,steel,bare*.81);
    }
    return c*(1.-.53*lower);
}
void main(){
    if(mirror&&mode!=3&&at.z<.002)discard;
    vec3 d=normalize(vec3(eye.xy,mirror?-eye.z:eye.z)-at);
    vec3 n=normalize(nn);
    if(dot(n,d)<0.)n=-n;
    vec3 col=base;
    float dist=distance(eye,at);
    flow=clamp((before.xy/max(before.w,.05)-now.xy/max(now.w,.05))*resolution*vec2(.5,-.5),-1400.,1400.);
    if(mode==3){
        col=sky(-d,.0);
    }else if(role==21||role==22){
        if(mirror)discard;
        col=role==21?surface(d):sea(d);
    }else if(mode==1||mode==2)col=carbody(n,d);
    else {
        float sunlit=sat(dot(n,sun));
        float light=.67+.199*sunlit+n.z*.167+n.x*.041;
        vec2 uv=abs(n.z)>.7?at.xy:vec2(abs(n.x)>.6?at.y:at.x,at.z);
        col*=light;
        if(role==29||role==28){
            float oxide=.64+.21*noise(uv*vec2(1.3,.12))+.13*noise(uv*.12)+.12*noise(uv*3.);
            col*=oxide;
        }
        if(role==20){
            col+=.083*environment(at,reflect(-d,n),4.);
            col*=.88+.2*noise(uv*vec2(4.,2.));
        }else if(role==23||role==24||role==26){
            float grain=texture(disp,uv*.44).r;
            float grunge=noise(uv*vec2(1.91,.39));
            float flake=grain+noise(21.*uv)*.24;
            if(role==23&&abs(n.x)>.6){
                float warning=mod(uv.x+.711*uv.y,1.2);
                if(warning<.38&&at.y<ramp.w+6.4)col=vec3(.076,.089,.103);
            }
            if(role==24)col=mix(vec3(.104,.108,.12),vec3(.862,.601,.087),smoothstep(.18,.24,mod(at.y+.38*at.x,.98)));
            col*=.67+.35*grunge+.35*grain;
            col=mix(col,vec3(.225,.23,.229),.65*(1.-smoothstep(.27,.38,flake)));
            col*=.55+.45*smoothstep(.0,.56,at.z);
            if(role==24)col*=ao(at);
        }else if(role==25)col=base*1.091;
        else if(role==27)col=base*1.59;
        else if(role==28)col*=.78+.22*sat(sin(uv.x*22.));
        else if(role==29){
            vec2 a=uv/vec2(2.7,3.55),ff=fract(a);
            float h=hash(floor(a));
            if(ff.x<.80&&ff.y<.63&&abs(n.z)<.2)col=mix(vec3(.113,.161,.195),vec3(.39,.466,.521),h);
            if(h<.041&&ff.x<.70&&ff.y<.6)col=vec3(.68,.587,.477);
        }else if(role==31)col=vec3(.095,.129,.16)+environment(at,reflect(-d,n),.05)*(.36+.49*pow(1.-abs(dot(d,n)),2.));
        else if(role==32)col=vec3(.044,.053,.067)+.31*environment(at,reflect(-d,n),.55);
    }
    if(mode!=3){
        vec3 air=mix(fog,sky(normalize(vec3(-d.xy,.189)),5.),.53);
        col=mix(col,air,1.-exp(-max(0.,dist-7.)*.0038));
    }
    if(!mirror){
        vec2 st=gl_FragCoord.xy/resolution-.5;
        col=(col-.223)*1.12+.218;
        col*=vec3(.975,1.007,1.03)*(1.016-.32*dot(st,st));
        col+=.014*(hash(gl_FragCoord.xy+clockTime)-.5);
    }
    result=vec4(clamp(col,0.,1.),1.);
}
