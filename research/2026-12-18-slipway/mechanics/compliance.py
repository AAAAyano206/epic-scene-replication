"""Sweep the time constant of tyre/edge contact. Reject loss of either rollover."""
from pathlib import Path
import json,sys,numpy as np
D=Path(__file__).resolve().parents[1]
T=D.parents[1]/'.runtime/slipway'
H=D.parent/'2026-12-18-harbor/contact'
sys.path.insert(0,str(H)); import run as model
def main():
    _,world=model.contact_solver.install_model_patch()
    cfg=json.loads((H/'config.json').read_text())
    results=[]
    for tau in [.008,.012,.016,.024,.032,.048,.064]:
        sim=world.World(T/'mechanics/weak03/cable.so',{'exit':cfg['exit_assist']})
        sim.reset()
        sim.set_pair(cfg['interceptors'])
        model.pickup_solver.add_final_bend_separation(sim,float(cfg['final_bend_extra_separation_m']))
        for i in range(sim.m.ngeom):
            if '_crush_wheel_' in (sim.m.geom(i).name or ''):sim.m.geom_solref[i,0]=tau
        summary=sim.advance(64,True)
        events=sim.events()
        row=dict(time_constant_s=tau,first_contacts=summary[:2].tolist(),impulse_ns=summary[2:4].tolist(),max_roll_degrees=np.degrees(summary[4:6]).tolist(),
           max_height=summary[6:8].tolist(),rig_hits=float(summary[8]),cable_overlap_s=float(summary[9]),exit_speed=float(summary[11]),
           events=[e for e in events if e.get('t',0)>=56 and 'vault' in (e['a'],e['b'])])
        print(tau,np.round(summary[:8],3),flush=True)
        results.append(row)
    (D/'evidence/tyre-contact-trials.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
