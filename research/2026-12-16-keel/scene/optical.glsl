// For the upper panes and loose glass, read the current exposure before it receives glass.
// Use the lateral offset at the exit of a parallel air / glass / air plate.
if((role==32||role==33||role==35)&&!mirror){
    float mu=clamp(dot(d,n),.035,1.);
    vec3 inside=refract(-d,n,1./1.52);
    vec3 exitPoint=at+inside*(.0045/max(.1,-dot(inside,n)));
    vec4 xy=vp*vec4(exitPoint,1.);
    vec2 uv=xy.xy/xy.w*.5+.5;
    vec3 through=texture(substrate,clamp(uv,vec2(.001),vec2(.999))).rgb;
    through=max(vec3(.0),(through-.218)/1.12+.223);
    float fresnel=.043+.957*pow(1.-mu,5.);
    float rim=smoothstep(.08,.72,length(fwidth(n)));
    vec3 attenuation=exp(-vec3(.142,.089,.082)/max(.29,mu));
    vec3 reflected=ink*1.12+vec3(.88,.90,.94)*pow(sat(dot(ray,sun)),44.);
    if(role==32){
        vec3 dye=vec3(.672,.732,.738);
        col=mix(through*dye,reflected,clamp(.119+fresnel*1.14,0.,.91))+.008;
    }else{
        col=mix(through*attenuation,reflected,clamp(.13+fresnel*1.33+rim*.22,0.,1.));
        if(role==35)col+=vec3(.58,.626,.635)*pow(sat(dot(ray,normalize(vec3(-.20,.63,.76)))),9.);
    }
}
if(role==35&&mirror)col=.32*ink+vec3(.068,.091,.101);
