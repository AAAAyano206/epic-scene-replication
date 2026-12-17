#version 330
uniform vec3 eye;
uniform vec2 resolution;
uniform int mode,car;
uniform bool mirror;
uniform sampler2D diff,disp,rough,reflection,panA,panB,panC;
uniform vec3 centre[3],axle[12];
uniform vec4 ramp,lanes,loose;
uniform sampler2D harborLight,district,rangeZ,trace;
uniform mat4 vp,prev;
uniform vec2 trim;
uniform float slope,clockTime,inspection;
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
    a=mix(a,vec3(dot(a,vec3(.28,.61,.11))),.33);
    a=mix(a,vec3(.763,.814,.845),.42*smoothstep(.057,.225,a.b-a.r));
    return mix(a,vec3(.572,.681,.728),smoothstep(.32,.73,dir.z));
}
vec3 environment(vec3 p,vec3 d,float gloss){
    vec3 c=sky(d,gloss);
    // Local parallax in an image-based light probe, broken up by the viaduct itself.
    vec3 hitDir=normalize(d+vec3(p.x,p.y-130.,p.z)*vec3(.012,.00215,.007));
    vec2 oct=vec2(.54+atan(hitDir.y,hitDir.x)/6.283185,.50-asin(hitDir.z)/PI);
    vec3 env=textureLod(harborLight,oct,gloss+1.43).rgb;
    c=mix(c,env,.48-.24*smoothstep(.08,.49,d.z));
    c=clamp((c-.45)*1.30+.42,.034,1.);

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
    float v=abs(d.x);
    if(d.z>.01){
        vec3 high=p+d*((9.1-p.z)/d.z);
        float post=abs(mod(high.y+8.,32.)-16.);
        float dep=min(abs(high.x-lanes.x-1.16),abs(high.x-lanes.y+1.16));
        c+=vec3(1.,.78,.47)*exp(-post*post*1.7-dep*dep*.68);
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
    vec2 uv=at.xy;
    float swell=noise(uv*vec2(.23,.37)+.37*noise(.084*uv));
    vec2 tide=uv+vec2(swell,noise(.65*uv))*.37;
    float chop=.42*noise(tide*vec2(.74,2.2))+.28*noise(tide*vec2(1.92,5.31))+.24*noise(uv*vec2(2.7,13.8))+.06*noise(uv*vec2(7.,32.));
    float s=mix(chop,swell,.26);
    vec3 horizon=sky(normalize(vec3(-d.xy,.08+chop*.18)),4.);
    vec3 bed=mix(vec3(.054,.128,.147),vec3(.282,.404,.415),s);
    float strand=smoothstep(.64,.88,chop);
    vec3 water=mix(bed,horizon,.08+.37*pow(1.-sat(d.z),3.)+.13*chop);
    return water+strand*.115-.105*exp(-pow(abs(uv.x)*.09,2.));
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
    float sheen=.255+film*.31+.398*pow(1.-sat(d.z),3.);
    float form=ao(at);
    col=mix(col,ref*vec3(.866,.983,1.036),min(.91,sheen)*(1.-stripe*.49))*pow(form,1.38);
    vec2 witness=(p-vec2(-10.,173.))/vec2(23.,192.);
    float elapsed=clockTime/(.318*120.);
    if(all(greaterThan(witness,vec2(0)))&&all(lessThan(witness,vec2(1)))){
        float trail=texture(trace,witness).r;
        if(trail<=elapsed)col*=.68+.29*noise(p*vec2(64.,4.));
    }
    float fringe=min(p.x-lanes.x,lanes.y+z-p.x);
    col*=mix(.35,1.,smoothstep(0.,1.24,fringe));
    // Distant lamp ribbons in broken water. Reflect the lamp position across the deck.
    for(int side=0;side<2;side++){
        float pole=side==0?lanes.x+1.36:lanes.y-1.36;
        if(d.z>.01){
            vec2 u=at.xy-d.xy*9.1/d.z;
            float dx=abs(pole-u.x),dy=abs(mod(u.y+8.,32.)-16.);
            float smear=exp(-dx*dx*.99-dy*dy*.021);
            if((side==0?(u.y<115.||u.y>314.):u.y<lanes.z))
                col+=vec3(.82,.392,.107)*smear*(.46+.61*film)*form;
        }
    }
    return col;
}
vec3 carbody(vec3 n,vec3 d){
    if(car==0&&mode==1){
        if(trim.y>.5&&local.x>.98&&local.z>1.17&&local.z<1.43&&abs(local.y-.56)<.237)discard;
        if(trim.x>.5&&local.x<-.74&&local.z>1.866&&local.y<1.01)discard;
        if(loose.w>.5&&role==12&&local.x<0.)discard;
        if(loose.z>.5&&local.x<-.42&&local.y>2.162&&local.z<.539-.061*sin(local.x*50.))discard;
        if(role==6&&((local.x>0.&&loose.x>.5)||(local.x<0.&&loose.y>.5)))return vec3(.07,.079,.085)+.031*noise(local.xz*120.);
    }
    if(mode==1&&(role==0||role==10||role==1)){
        // Preserve surface creases under a long, moving softbox reflection.
        vec3 bodyNormal=transpose(mat3(model))*n;
        float side=pow(abs(bodyNormal.x),3.);
        float ridge=sin((local.z-.67)*5.3)*.030+.031*exp(-sq((local.z-.93)*16.));
        float bend=.007*sin(2.15*local.y)+.006*cos(2.1*local.x);
        float buckling=smoothstep(.025,.40,strain);
        vec3 dent=vec3(0.,noise(local.yz*vec2(7.,17.))-.5,noise(local.yz*vec2(9.,4.))-.5)*.56*buckling;
        n=normalize(n+mat3(model)*(vec3(.026*sin(local.x*4.),bend,.023+ridge*side)+dent));
    }
    vec3 r=reflect(-d,n);
    float up=sat(.51+.48*n.z),nl=sat(dot(n,sun));
    float nv=sat(dot(n,d));
    float spec=pow(sat(dot(r,sun)),122.);
    float sheen=pow(1.-nv,4.);
    vec3 ref=environment(at,r,.67);
    if(role==0||role==1){
        float crease=1.-smoothstep(.007,.033,length(fwidth(n)));
        ref*=.87+.13*crease;
    }
    float ambient=.42+.46*up+.19*nl;
    float lower=1.-smoothstep(.06,.88,at.z);
    vec3 c=vec3(.1);
    if(role==0||role==1){
        vec3 color=car==0?vec3(.012,.017,.022):car==1?vec3(.99,.606,.013):vec3(.571,.811,.921);
        if(role==1)color=vec3(.777,.808,.805);
        float edge=smoothstep(.04,.63,nv);
        float coat=clamp(.59+.41*ambient,.0,1.);
        c=color*(car==1?ambient*.94:ambient);
        c*=.88+.12*edge;
        c+=ref*ref*(.029+.127*float(car==0&&role==0))*(.45+.55*up);
        c+=ref*mix(.047+float(car==0&&role!=1)*.172,.91,sheen)*(.86+up*.23);
        c+=spec*vec3(.39,.373,.341);
        if(car==0&&role==0){
            float crease=band(local.z-.925,.005);
            float salt=noise(local.yz*vec2(26.,53.));
            c+=.061*crease+.061*salt*(1.-smoothstep(.20,.64,local.z));
            c*=.91+.113*noise(local.xy*1.21+local.z*2.);
        }
        // Road salt collects on the rocker below door height.
        float fleck=noise(local.yz*vec2(72.,310.));
        if(mode==1)c+=vec3(.115,.098,.084)*smoothstep(.10,.84,fleck)*(1.-smoothstep(.28,.71,local.z));
    }else if(role==2){
        c=vec3(.018,.037,.058)*ambient+ref*(.33+.593*sheen)+spec;
        c+=vec3(.095,.125,.147)*smoothstep(1.21,1.83,local.z);
        c*=.94+.06*noise(local.xy*vec2(92.,35.)+local.z*76.);
    }else if(role==3){
        float radial=length(local.yz);
        float rr=car==0?.369:.329;
        float groove=abs(sin(atan(local.z,local.y)*101.+local.x*73.));
        float tread=smoothstep(.87,.96,radial/rr);
        c=(vec3(.070,.077,.082)*(.71+.41*up)+ref*.048+sheen*.054)*(.87+.13*smoothstep(.14,.28,groove)*tread);
        c+=.035*band(radial-rr*.785,.003);
    }else if(role==4||role==11){
        float arc=length(local.yz);
        float darkRotor=(mode==2&&role==4)?1.-smoothstep(.177,.216,arc):0.;
        c=vec3(.073,.083,.091)*ambient+ref*(role==4?.32:.51)+.64*spec;
        if(mode==2){
            c*=1.-.45*darkRotor;
            c+=.13*band(arc-.234,.0031);
            c*=.9+.091*sin(arc*1480.);
        }
    }else if(role==12)c=vec3(.047,.057,.061)+ref*(.19+.23*sheen);
    else if(role==5)c=vec3(.57,.081,.029)*ambient+ref*.081;
    else if(role==6){
        float x=length(vec2(abs(local.x)-.61,local.z-.87));
        float halo=1.-smoothstep(.009,.024,abs(x-.147));
        c=.18*ref+vec3(.119,.136,.15)*(.7+.4*cos(local.z*113.));
        c+=vec3(1.32,1.18,.88)*(halo+.7*exp(-x*x*510.)+.15*band(local.z-.87,.008));
        if(car>0)c=vec3(.91,.969,.985);
    }else if(role==7){
        if(car==0&&local.z<.53)return vec3(.112,.028,.019);
        float st=smoothstep(-.12,.14,sin(98.*local.z));
        float line=band(abs(local.z-.77)-.084,.014);
        c=vec3(.37,.007,.011)*(.58+.41*st)+ref*.091;
        c+=vec3(.93,.051,.021)*(.22*st+.62*line+.32*float(car>0));
    }
    else if(role==8)c=vec3(.096,.098,.102)*(.34+up*.76+nl*.28)+ref*.077;
    else c=vec3(.048,.055,.066)*ambient+ref*.071;
    if(car==0&&mode==1&&strain>.028&&(role==0||role==1||role==10||role==11)){
        vec2 uv=abs(n.z)>.68?local.xy:vec2(local.x+local.y,local.z);
        float g=noise(uv*vec2(11.,86.))+noise(uv*vec2(1.84,207.))*.7;
        float bare=smoothstep(.085,.49,strain)*smoothstep(.61,1.21,g);
        float dragMark=smoothstep(.975,1.71,local.z)*smoothstep(.053,.415,strain);
        bare=max(bare,.7*dragMark*smoothstep(.25,.7,noise(uv*vec2(4.,91.))));
        float brush=abs(sin(uv.y*306.+noise(uv*12.)*1.77));
        vec3 steel=mix(vec3(.164,.17,.172),vec3(.493,.472,.412),brush)*(.7+.26*up);
        c=mix(c,steel,bare*.83);
        // Salt and paint scuff form fine lines along the buckled header.
        if(local.z>1.071 && abs(local.x)>.732){
            float ridge=smoothstep(.135,.54,strain);
            float line=noise(local.yz*vec2(9.,177.)+vec2(.34,noise(local.yz*8.4)*4.7));
            c=mix(c,steel,ridge*smoothstep(.53,.80,line)*.87);
        }
    }
    if(car==1)c*=mix(vec3(1.),base,.62);
    if(car==0&&mode==2)c*=mix(vec3(1.),base,.57);
    // Short macro lens has a soft strip aimed at the outboard face.
    // Work in rotating wheel coordinates, never in the image plane.
    if(mode==2&&role==4&&car==0){
        float face=smoothstep(.127,.144,abs(local.x));
        float arc=length(local.yz);
        float a=atan(local.z,local.y);
        float stud=length(vec2(arc-.050,.05*abs(mod(a+.6283185,1.256637)-.6283185)));
        vec3 fill=vec3(.268,.28,.296)*(.49+.51*abs(dot(n,d)))*(.8+.2*up);
        float edge=abs(arc*sin(mod(a+.3141593,.6283185)-.3141593));
        float spoke=smoothstep(.072,.082,arc)*(1.-smoothstep(.243,.257,arc))*face;
        float raised=smoothstep(.009,.0165,edge);
        float drilled=abs(mod((a+arc*2.3)*6.,1.04719755)-.5235988);
        float rows=abs(mod(arc-.127,.016)-.008);
        float hole=(1.-smoothstep(.002,.004,length(vec2(drilled*.029,rows))))*smoothstep(.122,.13,arc)*(1.-smoothstep(.174,.184,arc));
        float brushed=.93+.07*sin(arc*3641.);
        float metallic=sin(a*2.+2.*atan(n.z,n.y))*.11;
        c+=fill*(.307+face*.693)*brushed*(.53+.47*inspection);
        c*=1.-.58*hole*(1.-face);
        c*=1.-spoke*.56*(1.-raised);
        c+=spoke*(.12+metallic)*raised;
        c+=band(arc-.245,.0027)*.11+band(arc-.064,.0017)*.093;
        c*=1.-.31*band(arc-.071,.0021);
        c*=1.-.64*(1.-smoothstep(.009,.011,stud));
        c+=vec3(.292)*(1.-smoothstep(.005,.007,stud));
        c*=.7+.3*smoothstep(.027,.031,arc);
        c+=vec3(.35,.25,.11)*(1.-smoothstep(.003,.008,length(local.yz-vec2(.254,.038))));
    }
    if(inspection>.5&&mode==2&&role==3&&car==0){
        float arc=length(local.yz);
        c+=.029*band(arc-.324,.0013)+.018*band(arc-.328,.0014);
        c+=vec3(.017,.018,.019)*smoothstep(.312,.329,arc)*(.4+.6*up);
    }
    return c*(1.-.53*lower);
}
void main(){
    if(mirror&&mode!=3&&at.z<.002)discard;
    vec3 d=normalize(vec3(eye.xy,mirror?-eye.z:eye.z)-at);
    vec3 n=normalize(nn);
    if(dot(n,d)<0.)n=-n;
    gl_FragDepth=gl_FragCoord.z;
    vec3 col=base;
    float dist=distance(eye,at);
    flow=clamp((before.xy/max(before.w,.05)-now.xy/max(now.w,.05))*resolution*vec2(.5,-.5),-1400.,1400.);
    if(mode==3){
        col=sky(-d,.0);
        if(!mirror){
            vec2 pos=gl_FragCoord.xy/resolution;
            vec4 city=texture(district,pos);
            float rz=texture(rangeZ,pos).r;
            if(city.a>.025&&rz>1.){
                float haze=exp(-.0059*rz);
                vec3 farLight=mix(fog,vec3(.494,.594,.641),.61);
                col=col*(1.-city.a)+mix(farLight*city.a,city.rgb*vec3(.844,.878,.892),haze);
                vec3 world=eye-d*(rz/max(.001,dot(-d,vec3(vp[0].w,vp[1].w,vp[2].w))));
                vec4 then=prev*vec4(world,1.);
                vec4 projected=vp*vec4(world,1.);
                flow=(then.xy/max(.1,then.w)-projected.xy/max(.1,projected.w))*resolution*vec2(.5,-.5);
                if(city.a>.17)gl_FragDepth=(1.-.068/rz)/(1.-.068/4400.);
            }
        }
    }else if(role==21||role==22){
        if(mirror)discard;
        col=role==21?surface(d):sea(d);
    }else if(role==47){
        col=base*(.42+.31*n.z+.12*sat(dot(n,sun)))+.031*environment(at,reflect(-d,n),2.);
    }else if(role==46){
        vec3 incident=environment(at,reflect(-d,n),1.);
        col=incident*.147+vec3(.018,.024,.029)+.077*pow(1.-abs(dot(n,d)),3.);
    }else if(role==45){
        vec3 r=reflect(-d,n);
        float wear=noise((local.xy+local.z*.6)*vec2(39.,5.));
        float dry=noise(local.xy*167.+local.z*71.);
        float key=.46+.272*n.z+.18*sat(dot(n,sun));
        float edge=pow(1.-sat(dot(n,d)),3.);
        float cavity=.48+.52*(1.-smoothstep(.17,.423,local.z));
        col=(base*key*(.81+.18*dry+.14*wear)+environment(at,r,2.)*(.053+.147*edge))*cavity;
        col+=vec3(.068,.041,.018)*smoothstep(.45,.81,wear)*dry;
    }else if(role>=40 && role<=44){
        float key=sat(dot(n,normalize(vec3(-.61,.51,.89))));
        float edge=pow(1.-abs(dot(n,d)),3.);
        vec3 light=vec3(.87,.944,1.);
        float skyL=.4+.27*n.z+.44*key;
        vec3 glint=environment(at,reflect(-d,n),2.);
        float shaft=.34+.66*smoothstep(.64,1.53,local.z);
        if(role==41){
            float skin=smoothstep(.04,.20,base.r-base.b);
            vec3 skinBounce=vec3(.15,.064,.036)*skin;
            col=(base*(.49+.33*key+.18*n.z)+skinBounce*(.12+.19*key))*light;
            col+=edge*vec3(.056,.066,.071)+.022*key;
            float stubble=smoothstep(.006,.024,1.353-local.z)*smoothstep(1.265,1.305,local.z);
            float front=smoothstep(-.152,-.086,local.y);
            float pore=noise(local.xz*376.);
            col*=1.-.32*skin*stubble*front*(.61+.65*pore);
            col+=.034*(pore-.5);
            col*=(.83+.17*key)*mix(1.,.62,smoothstep(1.8,4.1,dist));
        }else if(role==44){
            float stress=smoothstep(.08,.45,strain);
            col=base*light*(.32+.19*skyL)+glint*(.085+.11*edge);
            col+=stress*vec3(.091,.082,.07)*smoothstep(.45,.84,noise(local.yz*vec2(52.,130.)));
        }else if(role==43)col=base*.86;
        else if(role==42)col=(base*(.21+.19*skyL)+glint*(.12+.23*edge))*shaft;
        else col=(base*light*(.50+.65*skyL)+.062*edge+.026*key)*shaft;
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
        }else if(role==35&&mode!=4){
            float waterline=1.-smoothstep(-8.21,-6.79,at.z);
            float damp=.25+.75*noise(at.xy*vec2(.28,.86));
            col*=.9+.21*noise(at.xy*.21)+.16*noise(uv*5.)-.51*waterline*damp;
            col+=vec3(.052,.063,.039)*noise(uv*1.6);
        }else if(role>=31&&role<=35){
            vec3 ray=reflect(-d,n);
            float edge=pow(1.-abs(dot(d,n)),3.);
            vec3 ink=environment(at,ray,.73);
            if(role==31)col=vec3(.22,.245,.251)+ink*(.318+.24*edge);
            if(role==32)col=vec3(.006,.019,.024)+ink*(.305+.676*edge)+base*.027;
            if(role==33)col=vec3(.061,.079,.082)+ink*(.286+.72*edge)+.73*pow(sat(dot(ray,sun)),22.);
            if(role==34)col=vec3(.023,.032,.048)+.21*ink;
        }
    }
    if(mode!=3){
        vec3 air=mix(fog,sky(normalize(vec3(-d.xy,.189)),5.),.53);
        col=mix(col,air,1.-exp(-max(0.,dist-13.)*.0032));
    }
    if(!mirror){
        vec2 st=gl_FragCoord.xy/resolution-.5;
        col=(col-.223)*1.12+.218;
        col*=vec3(1.008,1.009,1.012)*(1.016-.32*dot(st,st));
        col+=.014*(hash(gl_FragCoord.xy+clockTime)-.5);
    }
    result=vec4(clamp(col,0.,1.),1.);
}
