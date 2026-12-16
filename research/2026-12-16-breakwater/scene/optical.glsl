// Extra inspection lens. Refract the same camera's image of the body behind the free glass.
// A parallel slab has a lateral offset at exit, not the deflection of a solid prism.
if(role==33 && !mirror){
    float mu=clamp(dot(d,n),.035,1.);
    vec3 inside=refract(-d,n,1./1.52);
    vec3 exitPoint=at+inside*(.0045/max(.1,-dot(inside,n)));
    vec4 xy=vp*vec4(exitPoint,1.);
    vec2 uv=xy.xy/xy.w*.5+.5;
    vec3 through=texture(substrate,clamp(uv,vec2(.001),vec2(.999))).rgb;
    through=(through-.218)/1.12+.223;
    float fresnel=.043+.957*pow(1.-mu,5.);
    float rim=smoothstep(.08,.72,length(fwidth(n)));
    vec3 attenuation=exp(-vec3(.142,.089,.082)/max(.29,mu));
    vec3 reflected=ink*1.12+vec3(.88,.90,.94)*pow(sat(dot(ray,sun)),44.);
    col=mix(through*attenuation,reflected,clamp(.077+fresnel*1.37+rim*.19,0.,1.));
}
