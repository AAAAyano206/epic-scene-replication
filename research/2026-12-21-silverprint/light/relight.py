"""Additional 3D lighting test. All changes are confined to fragment shading."""
from pathlib import Path
import sys, importlib.util,json
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('coupling',HERE.parent/'suspension/render.py')
coupling=importlib.util.module_from_spec(spec)
spec.loader.exec_module(coupling)
coupling.RUNTIME=coupling.ROOT/'.runtime/silverprint/light'
coupling.RUNTIME.mkdir(parents=True,exist_ok=True)
r=coupling.base_render
r.PUBLIC=HERE
r.OUT_120=HERE/'light-120.mp4'
r.OUT_24=HERE/'light.mp4'
def modify():
    root=coupling.prepare_project_view()
    def add(name,key,src):
        f=root/'stage'/name
        assert f.parent.resolve()==coupling.RUNTIME/"project-root/stage" and (not f.is_symlink() or f.resolve()==r.SOURCE_STAGE/name)
        original=(f if key.startswith("   float cloud") else r.SOURCE_STAGE/name).read_text()
        assert original.count(key)==1
        f.unlink()
        f.write_text(original.replace(key,src+'\n'+key))
    add('surface.frag',' col=vec4(c,1.);','''
 // World-space streaks on an uneven wet road. One warm grazing source across all passes.
 vec3 evening=normalize(vec3(-.24,1.,.21));
 vec2 bump=texture(rough,p*vec2(.94,.26)).rg-.50;
 vec3 roadN=normalize(vec3((bump-.12)*vec2(.34,.12),1.));
 vec3 reflectedSun=reflect(-v,roadN);
 float cd=max(0.,dot(reflectedSun,evening));
 float specSun=(.23*pow(cd,15.)+.69*pow(cd,155.));
 float skyReach=smoothstep(-10.,4.,lateral);
 float damp=clamp(.55+2.0*(broad-.43)+.95*(fine-.45),.07,1.);
 c*=mix(vec3(.66,.64,.63),vec3(.83,.81,.79),skyReach);
 c+=vec3(1.,.77,.51)*specSun*grounded*grounded*damp*skyReach;
 c+=.17*grounded*damp*reflection*pow(1.-max(0.,v.z),2.);
''')
    add('print.frag','   if(mat==0)c*=.67+.59*smoothstep(.02,.74,refl.r);','''
   vec3 sun=normalize(vec3(-.24,1.,.21));
   float sc=max(dot(r,sun),0.);
   float rim=clamp(dot(N,sun),0.,1.);
   c*=vec3(.88,.86,.84);
   c+=vec3(1.,.80,.56)*(.19*rim*paint+.30*pow(sc,32.)+1.45*pow(sc,350.))*dust;
''')
    add('print.frag','   float cloud=smoothstep(.08,.38,r.z);','''
   float sk=max(0.,dot(r,normalize(vec3(-.24,1.,.21))));
   c=c*vec3(.83,.88,.89)+vec3(1.,.85,.68)*(.26*pow(sk,29.)+.88*pow(sk,270.))*(1.-broken);
''')
    return root
if __name__=="__main__":
 r.prepare_project_view=modify
 result=r.render()
 result['sha256']={k.replace('locked','light'):v for k,v in result['sha256'].items()}
 result['schema']='silverprint-light-1'
 (HERE/'render.json').write_text(json.dumps(result,indent=2)+'\n')
