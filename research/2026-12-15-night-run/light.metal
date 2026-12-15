#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace raytracing;
struct Params { uint w,h,sample,spp,lights,seed; float exposure,spread; };
struct Material { float4 base, glow, meta; };
struct Vertex { float4 p, n; };
struct Light {float4 pos, rgb;};
struct Transform {float4 x,y,z,p;};
struct Camera {float4 eye, right, up, front; float4 car[6]; Light near[10]; float4 impact[2]; Transform tra[1];};
constexpr sampler smp(filter::linear,mip_filter::linear,address::repeat);
float sq(float a){return a*a;}
float p5(float a){return a*a*a*a*a;}
float rand1(float2 x){float3 q=fract(x.xyx*.1031f);q+=dot(q,q.yzx+33.33f);return fract((q.x+q.y)*q.z);}
float3 env(float3 dir,texture2d_array<float> tex){
 float2 uv=float2(atan2(dir.y,dir.x)*.15915494+.5,.5-asin(clamp(dir.z,-1.f,1.f))*.31831);
 float3 far=tex.sample(smp,uv,5,level(1.3)).rgb;
 float a=smoothstep(-.025f,.19f,dir.z);
 return mix(float3(.019,.036,.079)+far*far*float3(.14,.18,.27),float3(.004,.014,.034)+far*far*float3(.032,.05,.10),a);
}
float3 fog(float3 c,float dist,float3 dir){
 float air=1-exp(-.0098f*max(dist-2.f,0.f));
 return mix(c,float3(.031,.061,.088)*(.72+.28*saturate(dir.z+.48)),air);
}
float3 brdf(float3 n,float3 eye,float3 l,float3 cd,float3 f0,float rough,float coat){
 float3 h=normalize(l+eye);float ndl=saturate(dot(n,l)),nv=max(.05f,dot(n,eye)),nh=saturate(dot(n,h)),vh=saturate(dot(eye,h));
 float ax=sq(max(.2f,rough)),a2=ax*ax;
 float d=a2/max(.000002f,sq((nh*a2-nh)*nh+1.f));
 float v=.5/max(.05f,ndl*(nv*(1-ax)+ax)+nv*(ndl*(1-ax)+ax));
 float3 spec=mix(f0,float3(1),p5(1-vh))*min(85.f,d*v);
 float glaze=coat*(.038+.65*p5(1-vh))*min(65.f,.0028f*v/sq(1.f-.9972f*nh*nh));
 return (cd+spec+glaze)*ndl;
}
kernel void scene(instance_acceleration_structure acc [[buffer(0)]],device const Vertex *verts [[buffer(1)]],device const uint2 *groups [[buffer(2)]],device const Material *mats [[buffer(3)]],device const Light *lights [[buffer(4)]],device const Camera &cam [[buffer(5)]],device float4 *out [[buffer(6)]],constant Params &p [[buffer(7)]],texture2d_array<float> tex [[texture(0)]],uint2 q [[thread_position_in_grid]]){
 uint idx=q.y*p.w+q.x;
 float2 xy=float2(q)+.5f;
 float2 jitter=fract(float2(.75487766,.56984029)*float(p.sample+1)+float2(rand1(xy),rand1(xy.yx+73)))-.5f;
 float2 uv=(xy+jitter-.5f*float2(p.w,p.h))*(2.f/p.w);
 float3 ori=cam.eye.xyz;float3 dir=normalize(cam.front.xyz+cam.eye.w*(uv.x*cam.right.xyz-uv.y*cam.up.xyz));
 float focusDist=cam.right.w;
 float focusAngle=fract(.618033988f*p.sample+rand1(xy+12))*6.2831853;
 float iris=.0165f*sqrt(fract(rand1(xy.yx)+.4153*p.sample));
 float3 lens=iris*(cam.right.xyz*cos(focusAngle)+cam.up.xyz*sin(focusAngle));
 float3 focal=ori+dir*(focusDist/dot(cam.front.xyz,dir));
 ori+=lens;dir=normalize(focal-ori);
 float3 view=dir;float3 total=0,through=1;
 intersector<triangle_data,instancing> tracer;tracer.assume_geometry_type(geometry_type::triangle);tracer.force_opacity(forced_opacity::opaque);
 intersector<triangle_data,instancing> shadow;shadow.assume_geometry_type(geometry_type::triangle);shadow.force_opacity(forced_opacity::opaque);shadow.accept_any_intersection(true);
 float frontD=250;int bounce=0;
 for(int pass=0;pass<5;pass++){
  ray beam(ori,dir,.0025,440);
  auto hit=tracer.intersect(beam,acc,0xff);
  if(hit.type==intersection_type::none){total+=through*env(dir,tex);break;}
  float dist=hit.distance;float3 pt=ori+dir*dist;
  Transform tr=cam.tra[hit.instance_id]; uint tri=groups[uint(tr.p.w)].x+hit.primitive_id;
  Vertex a=verts[3*tri],b=verts[3*tri+1],c=verts[3*tri+2];
  float2 bary=hit.triangle_barycentric_coord;
  Material m=mats[uint(a.p.w)];
  int kind=int(m.meta.x);int car=int(m.meta.y);
  float3 n0=a.n.xyz*(1-bary.x-bary.y)+b.n.xyz*bary.x+c.n.xyz*bary.y;
  if(dot(n0,n0)<.001)n0=cross(b.p.xyz-a.p.xyz,c.p.xyz-a.p.xyz);
  float3 n=normalize(tr.x.xyz*n0.x+tr.y.xyz*n0.y+tr.z.xyz*n0.z);
  if(dot(n,dir)>0)n=-n;
  float3 base=m.base.xyz,em=m.glow.xyz;
  float metal=m.glow.w,rough=m.base.w;
  if(kind==13||kind==14){
   float f=.028+.68*p5(1.f-saturate(-dot(n,dir)));
   if(kind==14)total+=through*env(reflect(dir,n),tex)*f;
   through*=kind==14?float3(.85,.9,.92)*(1-f):float3(.955,.971,.99);
   ori=pt+dir*.003;continue;
  }
  if(!bounce)frontD=distance(pt,cam.eye.xyz);
  float3 dn=n;
  float wet=0, coat=kind==8?1.f:0.f;
  float lod=clamp(log2(max(.13f,dist)*850.f/p.w*cam.eye.w),0.f,6.f);
  if(kind==1||kind==2){
   float2 st=pt.xy*.247;
   float4 ag=tex.sample(smp,st,0,level(lod));
   float4 gr=tex.sample(smp,st*1.871f+.28f,1,level(lod));
   float pool=tex.sample(smp,st*.47+.28,1,level(4.f)).r;
   wet=smoothstep(.235f,.64f,pool+.225f*(ag.w-.5f));
   if(kind==1)base=(.018+.041*(ag.r+gr.z-.59))*float3(.91,.98,1.055);
   else {base*=mix(.46f,.98f,gr.z);metal=0;}
   base*=1-.43*wet;
   float2 ripples=(gr.xy-.5f)*(.37f-.23f*wet);
   n=normalize(n+float3(ripples,0));
   rough=(kind==1?.365f:.31f)-.155f*wet+.046*(gr.w-.5);
   coat=.14+.65*wet;
   float2 mark=(pt.xy-float2(-42,97))/38+.5;
   if(all(mark>0)&&all(mark<1)){
     float3 track=tex.sample(smp,mark,6,level(0)).rgb;
     float amount=track.x*smoothstep(-.025f,.02f,cam.front.w-49-4*track.y);
     base*=1-.72*amount;wet*=1-.87*amount;rough+=.11*amount;
   }
  } else if(kind>=3&&kind<=5){
   float2 wall=abs(n.z)>.6?pt.xy:float2(dot(pt.xy,float2(-n.y,n.x)),pt.z);
   float3 texel=tex.sample(smp,wall*float2(.37,-.37),uint(kind-1),level(lod)).rgb;
   base*=.04+texel*texel*3.45;
  } else if(car>=0&&kind==9){
   float val=tex.sample(smp,(pt.xy+pt.z)*1.8,1,level(lod+1)).z;
   base*=.56+val*.94;
  }
  if(kind==20){
   float2 wall=float2(dot(pt.xy,float2(-n.y,n.x)),pt.z);
   // Individual fluorescent strips, Venetian blinds, mullions and light pools.
   float2 inside=wall+float2(-dot(dir.xy,float2(-n.y,n.x)),dir.z)*.59f;
   float2 cell=floor(inside*float2(.47,.318));
   float2 uv0=fract(inside*float2(.47,.318));
   float open=rand1(cell+.43);
   float strips=step(.945f,fract(inside.x*1.87f));
   float venetian=step(.63f,fract(wall.y*11.87f+open));
   float levelLight=.12f+.61*open;
   float empty=step(.27f,open);
   float lines=1-.65*strips-.21*venetian;
   float furnishing=step(.27f+.19*sin(13.f*inside.x+1.7*open),uv0.y);
   em*=levelLight*lines*(.15+.85*furnishing)*(.14+.86*empty);
   em+=em*2.f*smoothstep(.92f,.96f,uv0.y);
   base=base*.04f+.008f;rough=.19;metal=.52;
  }
  if(kind==21||kind==24){
   float2 w0=abs(n.z)>.6?pt.xy:float2(dot(pt.xy,float2(-n.y,n.x)),pt.z);
   float3 concrete=tex.sample(smp,w0*float2(.18,-.24),3,level(lod)).rgb;
   float streak=tex.sample(smp,w0*float2(.68,-.029),1,level(lod+1)).b;
   float dirt=.27+.5*concrete.y+.42*streak;
   base*=kind==21?dirt*.68f:dirt;
   rough+=.14*(.62-streak);metal*=.94;
   float2 joints=fract(w0/float2(3.02,1.47));
   if(kind==21){
     base*=1.f-.4*max(step(.993f,joints.x),step(.991f,joints.y));
     base*=.52+.48*smoothstep(.24f,1.78f,pt.z);
   }
  }
  if(kind==22){
   float2 w=float2(dot(pt.xy,float2(-n.y,n.x)),pt.z);
   float line=step(.74f,fract(w.y*17.f));float col=.85f+.15f*step(.45f,fract(w.x*21.f));
   em*=col*(.7-.22*line);base*=.55;
  }
  if(kind==8){
   // Low amplitude clearcoat variation in local panel space.
   float3 q0=a.p.xyz*(1-bary.x-bary.y)+b.p.xyz*bary.x+c.p.xyz*bary.y;
   float2 skin=q0.xy+float2(.2122,.8523)*q0.z;
   float4 detail=tex.sample(smp,skin*1.28,1,level(lod+.2));
   n=normalize(n+float3(detail.xy-.5,detail.z-.5)*.011f);
   base*=.91+.104*detail.b; rough+=.019;
  }
  if(kind==12){
   float st=cam.car[car*2].w;
   float2 face=float2(pt.x+pt.y,pt.z);
   em*=.43f+st*3.65f;
   em*=.6f+.4f*step(.45f,fract(face.y*66));
  }
  if(kind==11)em*=3.5f;
  if(car<0&&kind!=15)em*=.67;
  float3 eye=-dir;
  float nv=saturate(dot(n,eye));float3 r=reflect(dir,n);
  float3 cd=base*(1-.74*metal);float3 f0=mix(float3(.038),base,metal);
  float3 amb=mix(float3(.039,.052,.065),float3(.17,.245,.37),saturate(.46+.54*n.z));
  float3 lighting=cd*amb+em;
  if(car>=0 && !bounce && frontD<19 && kind!=11 && kind!=12){
   float2 seq=fract(jitter+.5+float2(.1087,.4017));
   float phi=seq.x*6.2831853f;
   float3 tng=normalize(cross(n,abs(n.z)<.95f?float3(0,0,1):float3(1,0,0)));
   float3 radial=tng*cos(phi)+cross(n,tng)*sin(phi);
   float3 aoDir=normalize(n*sqrt(seq.y)+radial*sqrt(1.f-seq.y));
   ray ao(pt+dn*.0026f,aoDir,.003,.48f);
   auto block=tracer.intersect(ao,acc,255);
   if(block.type!=intersection_type::none)lighting*=.34f+.66f*smoothstep(0.f,.44f,block.distance);
  }
  float3 direct=0; float shadowW=0;float3 sv=0; float maxD=0;
  for(int i=0;i<10;++i){
   Light l=cam.near[i]; float3 del=l.pos.xyz-pt;
   float d2=dot(del,del)+.01f;if(d2>1650)continue;
   float il=rsqrt(d2);float3 L=del*il;
   if(dot(n,L)<=0)continue;
   float V=l.pos.w*.039f/(d2+2.1f);
   float3 irradiance=l.rgb.xyz*V;
   float3 val=brdf(n,eye,L,cd,f0,rough,coat)*irradiance;
   if(V>shadowW){shadowW=V;sv=L;maxD=1/il;}
   direct+=val;
  }
  float shadowing=1;
  if(!bounce&&shadowW>.055f&&dist<60&&maxD>.5){
   ray sb(pt+dn*.003f,sv,.003f,maxD-.36f);
   if(shadow.intersect(sb,acc,255).type!=intersection_type::none)shadowing=.32f;
  }
  lighting+=direct*shadowing;
  float groundOccl=1;
  for(int v=0;v<3;v++){
   float4 loc=cam.car[2*v],fd=cam.car[2*v+1];float3 fwd=fd.xyz,side=float3(-fwd.y,fwd.x,0);
   float3 gap=pt-loc.xyz;
   if(dot(gap,gap)>1024)continue;
   float x=dot(gap,fwd),y=dot(gap,side);
   if(car<0&&pt.z<.051&&abs(x)<3.65&&abs(y)<2.1){
    float edge=length(float2(max(0.f,abs(x)-1.68),max(0.f,abs(y)-.61)));
    groundOccl*=.1f+.9f*smoothstep(.015f,.86f,edge);
    float tyre=distance(float2(abs(x),abs(y)),float2(v==1?1.43:1.335,.828));
    groundOccl*=.08+.92*smoothstep(.095f,.39f,tyre);
   }
   if(car==v)continue;
   float sx=x>=0?1.f:-1.f;
   float reach=x*sx;
   if(reach<1.55)continue;
   float start=(v==0?(sx>0?2.26:2.02):2.33);
   float cutoff=smoothstep(start-.15f,start+.5f,reach);
   if(sx<0&&reach>9)continue;
   for(int w=-1;w<=1;w+=2){
    float3 src=loc.xyz+sx*fwd*start+side*(.73f*w)+float3(0,0,(v==1?.84:.605));
    float3 to=src-pt;float d2=dot(to,to);
    float3 L=normalize(to);
    float along=reach-start;
    float3 lamp=sx>0?float3(.72,.865,1)*30.f:float3(1,.006,.002)*(1.4+7.6*loc.w);
    float beamW=sx>0?(.76f+.225f*along):(.83f+.52f*along);
    float spot=exp(-.71*sq((y-w*.73)/beamW));
    if(sx>0)spot*=1-.978*smoothstep(.42f,1.2f,pt.z+.008f*along);
    float3 val=brdf(n,eye,L,cd,f0,rough,coat)*lamp*(spot*cutoff/(1.f+d2));
    lighting+=val*(car>=0?.22f:1.f);
   }
  }
  if(car>=0&&kind!=11&&kind!=12){
   float3 fd=cam.car[car*2+1].xyz;
   float3 K=normalize(float3(.35f,-.59f,.77f));
   lighting+=brdf(n,eye,K,cd,f0,rough,coat)*float3(.265,.39,.56);
   lighting*=smoothstep(-.24f,.47f,pt.z)*.64f+.36f;
  }
  for(int i=0;i<2;i++){
   float4 flash=cam.impact[i];if(flash.w>0){
    float3 d=flash.xyz-pt;
    lighting+=float3(1,.30,.047)*flash.w*brdf(n,eye,normalize(d),cd,f0,rough,coat)/(.28f+dot(d,d));}
  }
  float3 fres=mix(f0,float3(.91),p5(1-nv));
  if(kind==8)fres+=.046+.29*p5(1-nv);
  if(kind==1||kind==2){fres=float3(.039+.59*p5(1-nv))*(.33+.72*wet);}
  fres*=1.f-.93f*rough;
  lighting*=groundOccl;
  float3 ref=fres*groundOccl;
  bool reflectMore=!bounce&&(rough<.39f||metal>.47||kind==8)&&dist<98.f&&dot(ref,ref)>.0007f;
  if(!reflectMore)lighting+=env(r,tex)*ref;
  total+=through*fog(lighting,dist,dir);
  if(!reflectMore)break;
  bounce++;
  through*=ref*exp(-.0095f*dist);
  ori=pt+dn*.0029;dir=r;
 }
 // Participating road mist in wheel-local coordinates, visible only in front of a surface.
 float time=cam.front.w;
 float3 eye0=cam.eye.xyz;
 for(int i=0;i<3;i++){
   float4 loc=cam.car[2*i],fd=cam.car[2*i+1];
   float3 f=fd.xyz,side=float3(-f.y,f.x,0);
   float vel=fd.w;float brake=loc.w;
   float slip=brake*smoothstep(4.f,9.5f,vel);
   float intense=.047*smoothstep(5.f,16.f,vel)+slip*.145;
   if(intense<.004)continue;
   for(int j=-1;j<=1;j+=2){
    float3 centre=loc.xyz-(2.54f+.59*slip)*f+.83f*j*side+float3(0,0,.185f+.12*slip);
    float3 d=centre-eye0;
    float3 dim=float3(1.27+.89*slip,.28+.46*slip,.138+.25*slip);
    float3 rr=float3(dot(view,f),dot(view,side),view.z)/dim;
    float3 o=float3(dot(d,f),dot(d,side),d.z)/dim;
    float tm=clamp(dot(o,rr)/dot(rr,rr),0.f,frontD);
    float3 b=o-tm*rr;float r2=dot(b,b);
    if(r2<6.5f&&tm>.01){
     float3 at=eye0+view*tm;
     float along=dot(at-loc.xyz,f);
     float2 w=float2(at.x+at.y*.45+at.z*.71,at.y*.77+at.z*1.24);
     float texel=tex.sample(smp,w*.093+time*float2(-.16,.21),1,level(2.3)).b;
     float air=exp(-r2*.71)*intense*(.04+2.9*texel*texel)*smoothstep(.076f,.52f,-along-1.20f);
     float3 hue=float3(.18,.205,.254)+float3(.133,.006,.004)*brake;
     total=mix(total,hue,saturate(air));
    }
   }
 }
 // Halation from real lamp positions. Depth test avoids seeing through a building.
 float3 glare=0;
 for(int i=0;i<10;i++){
   float3 d=cam.near[i].pos.xyz-eye0;
   float z=dot(d,view);
   if(z<0||z>frontD+.88f)continue;
   float3 g=d-z*view;
   float dd=dot(g,g);
   float w2=.46f+.00068f*z*z;
   glare+=cam.near[i].rgb.xyz*.093f*exp(-dd/w2)*(cam.near[i].pos.w/1100.f);
 }
 float3 col=max(float3(0),total+glare)*cam.up.w;
 out[idx]=(p.sample==0?float4(0):out[idx])+float4(min(col,32.f),1.f);
}
kernel void expose(device const float4 *acc [[buffer(0)]],device uchar *dst [[buffer(1)]],constant Params &p [[buffer(2)]],uint2 q [[thread_position_in_grid]]){
 uint i=q.y*p.w+q.x;
 float3 col=max(float3(0),acc[i].rgb*(.88f*p.exposure/p.spp));
 // Sensor diffusion from actual radiance, before clipping. Sources remain attached to their lenses.
 float3 soft=0,streak=0;
 float px=p.w/1650.f;
 float spin=rand1(float2(q))*6.2831853;
 for(int j=0;j<40;j++){
    float k=(j+.5f)/40.f;float ang=2.39996323f*j+spin;
    float2 delta=float2(cos(ang),sin(ang))*(.6+38.f*k*k)*px;
    int2 at=clamp(int2(round(float2(q)+delta)),int2(0),int2(p.w-1,p.h-1));
    float3 v=acc[at.y*p.w+at.x].rgb*(p.exposure/p.spp);
    float brightness=max(v.r,max(v.g,v.b));
    soft+=min(v,15.f)*smoothstep(.78f,3.26f,brightness);
 }
 for(int j=-18;j<=18;j++){
    float d=float(j)/18.f;
    int ax=clamp(int(q.x)+int(d*abs(d)*px*111.f),0,int(p.w-1));
    float3 v=acc[q.y*p.w+ax].rgb*(p.exposure/p.spp);
    streak+=saturate((v.g-1.45f)/3.5f)*min(v,14.f)*(1.f-abs(d));
 }
 col+=soft*(.092f/40.f)+streak*float3(.00057,.00088,.00135);
 col*=float3(.984f,1.029f,1.f);
 float3 shoulder=(col*(2.51f*col+.03f))/(col*(2.43f*col+.59f)+.14f);
 float sat=dot(shoulder,float3(.23,.68,.09));
 float3 c=pow(saturate(mix(float3(sat),shoulder,.928f)),float3(.454545f));
 c=c*.976+.009;
 dst[i*3]=uchar(saturate(c.x)*255+.5);dst[i*3+1]=uchar(saturate(c.y)*255+.5);dst[i*3+2]=uchar(saturate(c.z)*255+.5);
}
