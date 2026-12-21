#version 330
uniform mat4 vp;
uniform sampler3D cellField;
uniform bool deflect;
uniform mat3 ori;
uniform vec3 centre;
uniform vec2 crush;
uniform vec4 vaultbox;
uniform vec4 structureLeft,structureRight;
uniform float spin,damage,sidewear;
uniform int type;
in vec3 pos,norm;
in vec2 tex;
in float indexM;
in vec3 pigment;
in vec4 structure;
out vec3 w,n,local,base;
out vec2 uv;
flat out int mat;
out float broken;

float band(float x,float a,float b,float c,float d){
 return smoothstep(a,b,x)*(1.-smoothstep(c,d,x));
}

void main(){
 vec3 p=pos;
 vec3 v=norm;
 mat=int(indexM+.1);
 uv=tex;
 local=pos;
 base=pigment;
 broken=0.;

 if(type<3){
  if(tex.x>.1){
   float a=spin;
   mat2 wheelRotation=mat2(cos(a),-sin(a),sin(a),cos(a));
   p.yz=pigment.yz+wheelRotation*(p.yz-pigment.yz);
   v.yz=wheelRotation*v.yz;

   // Spread only the world-facing lower shoulder of a loaded tyre. The
   // zero-height vertex stays fixed, so the contact patch does not hover.
   vec3 localUp=transpose(ori)*vec3(0.,0.,1.);
   float worldHeight=(ori*p+centre).z;
   float footprint=smoothstep(.002,.055,worldHeight)
                  *(1.-smoothstep(.095,.15,worldHeight));
   float flatten=min(max(worldHeight,0.),.017*footprint);
   p-=localUp*flatten;
   v=normalize(v-localUp*.075*footprint*max(0.,dot(v,localUp)));
  }

  if(type==2&&tex.x<.1){
   bool addedStructure=tex.y<-.5;
   float side=mix(-1.,1.,smoothstep(-.08,.08,pos.x));
   float sideBlend=smoothstep(-.72,.72,pos.x);
   float depth=mix(crush.x,crush.y,sideBlend);
   vec4 response=mix(structureLeft,structureRight,sideBlend);
   float yielded=clamp(depth*7.5,0.,1.);

   // The safety-cell channels come from the reduced-order member solve.  The
   // same response drives adjacent roof skin, rails, pillars and inner steel,
   // so an outer panel cannot open a dark gap from the door card behind it.
   float cabin=band(pos.y,-1.86,-1.48,.70,1.08);
   float upper=smoothstep(.32,.69,pos.z);
   float roofSkin=smoothstep(.585,.745,pos.z)*cabin;
   float railMask=smoothstep(.49,.75,abs(pos.x))*upper*cabin;
   float pillarMask=band(abs(pos.x),.53,.66,.86,.96)
                    *band(pos.z,.25,.39,.69,.78)*cabin;
   float railFold=.94+.06*cos(pos.y*7.4+pos.x*2.7);
   float roofField=max(structure.x,max(.84*structure.y,.46*roofSkin));
   float innerFollow=mix(1.,.86,structure.w);
   float railDrop=response.x*structure.x*railFold*innerFollow;
   float pillarShort=response.y*structure.y
                     *(.62+.38*smoothstep(.08,.72,pos.z))*innerFollow;
   float sillShift=response.z*structure.z*innerFollow;
   p.z-=railDrop+pillarShort+.16*sillShift;
   p.x-=side*(.18*railDrop+.13*pillarShort+.42*sillShift);
   // A plastic hinge changes the roof-rail tangent while its endpoints remain
   // tied to the A/C pillar bands.  Its amplitude is stored in radians.
   float hingeSpan=band(pos.y,-1.64,-1.31,.65,.96);
   p.y+=side*response.w*hingeSpan*(pos.z-.29)*(.12+.88*roofField);

   // The roof beacon is not a structural support. Once the roof yields, move
   // its lenses and housing below the crushed roof envelope so they cannot
   // hold the inverted car above the road or clip through the pavement.
   float maximumCrush=max(crush.x,crush.y);
   bool beacon=(mat==11||mat==12
                ||(mat==8&&pos.z>.74&&band(pos.y,-.42,-.36,-.12,-.07)>.0));
   if(beacon){
    float beaconFailure=smoothstep(.012,.058,maximumCrush);
    p.z-=(.14+maximumCrush)*beaconFailure;
   }

   // pigment.x is a persistent side-shell dent baked from every collision
   // frame. The other channels distinguish direct contact from its neighbor
   // diffusion and give the material shader a stable crease mask.
   float bakedDent=damage*pigment.x;
   float directDent=damage*pigment.y;
   float bakedCrease=damage*pigment.z;
   p.x+=bakedDent;
   p.y+=bakedDent*.045*sin(pos.y*7.9-pos.z*5.3);
   p.z+=bakedDent*.058*sin(pos.y*4.1-pos.z*13.7);

   // The broader analytic field keeps panel response coherent where the base
   // mesh has no shared vertices between adjacent triangles.
   float impactSide=1.-smoothstep(-.72,-.42,pos.x);
   float impactY=band(pos.y,-1.54,-1.18,.78,1.16);
   float impactZ=band(pos.z,-.43,-.22,.40,.65);
   float impactCore=damage*impactSide*impactY*impactZ;
   float impactCrease=.58+.42*cos(pos.y*8.7-pos.z*13.2);
   p.x+=impactCore*(.026+.022*impactCrease);
   p.y+=impactCore*.010*sin(pos.y*10.4+pos.z*5.1);
   p.z+=impactCore*.013*sin(pos.y*4.3-pos.z*14.7);

   // Road abrasion affects the opposite doors and rocker without detaching
   // the window opening or sill from the surrounding shell.
   float roadSide=smoothstep(.28,.72,pos.x);
   float doorY=band(pos.y,-1.72,-1.34,1.04,1.38);
   float doorZ=band(pos.z,-.49,-.29,.47,.64);
   float rockerZ=band(pos.z,-.66,-.57,-.20,-.09);
   float broadDent=sidewear*roadSide*doorY*doorZ;
   float rockerDent=sidewear*roadSide*doorY*rockerZ;
   float doorFold=.62+.38*cos(pos.y*8.1+pos.z*13.7);
   // Keep the opaque outer skin in front of the cabin and inner door card.
   // This cap removes the inverted-view hole without freezing the fold normal.
   float doorInset=min(mat<4?.016:.008,broadDent*(.021+.017*doorFold));
   float rockerInset=min(mat<4?.026:.012,
                         rockerDent*(.029+.015*cos(pos.y*12.3)));
   p.x-=doorInset+rockerInset;
   p.y+=broadDent*.007*sin(pos.y*6.2-pos.z*9.4);
   p.z-=rockerDent*(.010+.007*cos(pos.y*9.));

   // Marked mechanical additions occupy the opened service bay.  Give them a
   // small permanent buckle without moving their endpoints or touching the
   // rigid-body trajectory.  The scale stays below the tube and rail gauges.
   if(addedStructure&&pos.z<-.31){
    float underHit=damage*band(pos.y,-1.72,-1.28,.76,1.28);
    p.z+=underHit*(.008+.006*cos(pos.y*11.3+pos.x*7.1));
    p.x+=underHit*.004*sin(pos.y*9.7);
    v=normalize(v+underHit*vec3(.08*sin(pos.y*9.7),.03,-.06));
    broken=max(broken,underHit*.38);
   }

   vec3 foldNormal=vec3(
    .42*directDent-.10*broadDent-.07*rockerDent,
    .14*sin(pos.y*8.7-pos.z*13.2)*(impactCore+bakedCrease)
      +.11*sin(pos.y*8.1+pos.z*13.7)*broadDent,
    .18*cos(pos.y*4.3-pos.z*14.7)*(impactCore+bakedCrease)
      +.15*cos(pos.y*8.1+pos.z*13.7)*broadDent
      +.10*sin(pos.y*7.4)*roofField*yielded
   );
   foldNormal+=vec3(.14*side*(railDrop+pillarShort),
                    response.w*hingeSpan*.18,
                    -.24*(railDrop+pillarShort));
   v=normalize(v+foldNormal);
   broken=max(max(impactCore,bakedCrease),
              max(max(broadDent,rockerDent),roofField*yielded));
   // Cell centres coincide with positions sampled at 10 cm in rest coordinates.
   vec3 grid=(pos+vec3(1.15,2.55,.75)+.05)/vec3(2.4,5.2,1.8);
   if(deflect&&all(greaterThanEqual(grid,vec3(0.)))&&all(lessThanEqual(grid,vec3(1.)))){
    vec3 buckle=textureLod(cellField,grid,0.).xyz;
    p+=buckle;
    v=normalize(v+buckle*2.2);
    broken=max(broken,clamp(length(buckle)*9.,.0,.86));
   }
  }
 }

 w=ori*p+centre;
 // Curved contact band on the positive X face of the vault. This take
 // only hits that face. Use a single normal across neighbouring triangles.
 // Include the wheel groups and trim, with a soft onset outside the box.
 if(type==2){
  vec2 axis=vec2(vaultbox.z,-vaultbox.w);
  vec2 offset=w.xy-vaultbox.xy;
  float u=dot(axis,offset);
  float lateral=abs(dot(vec2(-axis.y,axis.x),offset));
  float gate=(1.-smoothstep(1.71,1.88,lateral))*smoothstep(.0,1.,u);
  float gap=u-1.703;
  float compression=.5*(sqrt(gap*gap+.000064)-gap)*gate;
  w.xy+=axis*compression;
  // The pavement is the limiting plane for compressed trim and tyres.
  // Smooth max avoids a discontinuity crossing from elastic to hard contact.
  float z=w.z-.001;
  w.z+=.5*(sqrt(z*z+.000036)-z);
 }
 n=normalize(ori*v);
 gl_Position=vp*vec4(w,1.);
}
