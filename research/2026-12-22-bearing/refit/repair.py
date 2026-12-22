"""Apply the tested 20 mm local response limit from f218 until the paths rejoin at f234."""
from pathlib import Path
import numpy as np,json,hashlib,sys
here=Path(__file__).resolve().parent
base=here.parent;root=base.parents[1]
src=root/'.runtime/bearing-seat';dest=root/'.runtime/bearing-refit';dest.mkdir(exist_ok=True)
sys.path.insert(0,str(base/'dynamics'))
import solve
solve.RUNTIME=dest
shell=solve.Shell();world=solve.base_world()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return dict(np.load(p,allow_pickle=False))
cache=read(src/'buckle-feedback.npz')
x=cache['offset']
pack=read(src/'structure-feedback.npz');state=pack['state']
motion=read(base/'seat/motion.npz');pos=motion['position_m'];rot=motion['rotation']
z,y=np.meshgrid(-.75+.1*np.arange(18),-2.55+.1*np.arange(52),indexing='ij')
upper=np.broadcast_to(((z>=.25)&(y>=-1.95)&(y<=1.2))[:,:,None],x.shape[1:4])
a=np.loadtxt(base/'seat/contact-final.tsv',skiprows=1)
rate=np.loadtxt(base/'evidence/rate.tsv',skiprows=1)
alpha=rate[rate[:,0]==.02]
u=x[217,upper].astype('f');s=state[217].copy()
old=x[234].copy();oldstate=state[234].copy()
for _,tick,free,blend,_,support,_ in alpha:
    f=int(tick)
    if f>234:break
    assert (free<=.0015) or (blend==0)
    u+=blend*(x[f,upper].astype('f')-u)
    s+=blend*(state[f]-s)
    x[f,upper]=u;state[f]=s
    mesh=shell.evaluate(f,x[f].astype('f'),state[f],world)
    height=mesh@rot[f,2]+pos[f,2]-a[f,4]
    adjustment=max(0.,.0015-float(height[shell.solid].min()))
    delta=adjustment-a[f,4]
    pos[f,2]+=delta;motion['delta_position_m'][f,2]+=delta
    a[f,2:]=[height[shell.top_paint].min()+adjustment,height[shell.solid].min()+adjustment,adjustment,np.max(np.abs(x[f,upper].astype('f')-x[f-1,upper]))]
assert np.allclose(x[234],old,atol=1e-6) and np.allclose(state[234],oldstate,atol=1e-6)
shell.context.release()
np.savez_compressed(dest/'buckle-feedback.npz',**cache)
np.savez_compressed(dest/'structure-feedback.npz',**pack)
np.savez_compressed(here/'motion.npz',**motion)
for filename,first in [('contact-final',0),('response-feedback',176)]:
    np.savetxt(here/(filename+'.tsv'),a[first:],delimiter='\t',fmt=['%d']+['%.9f']*5,header='physics_frame\tparent_response_index\tfinal_top_paint_min_z_m\tfinal_solid_min_z_m\trigid_support_delta_z_m\tmax_upper_field_step_m',comments='')
report={'schema':'bearing-rate-refit-v1','frames':480,'fps':120,'first_plastic_response_frame':199,'secondary_glass_event_frame_for_render':199,'limit_from_tick_218_m':.02,'last_changed_tick':233,'rejoins_at':234,'maximum_additional_support_m':float(a[176:,4].max()),'cache_sha256':sha(dest/'buckle-feedback.npz'),'structure_sha256':sha(dest/'structure-feedback.npz'),'motion_sha256':sha(here/'motion.npz'),'source':'seat, rate.tsv, post-generation surface repair; response index identifies original target only'}
(here/'solve.json').write_text(json.dumps(report,indent=2)+'\n')
