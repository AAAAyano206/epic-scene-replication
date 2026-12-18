"""Report velocity changes and frame-to-frame loads, including uncomfortable results."""
from pathlib import Path
import json,numpy as np
D=Path(__file__).resolve().parents[1]; c=np.load(D/'solve/mechanics-cache.npz')
x=c['body_state'].astype('d');r=c['body_rotation_world']
s=c['structure_displacement_local'];t=c['cable_tension_n'];v=np.gradient(x[:,:,:3],axis=0)*120
def pack(a):return np.around(a.astype(float),4).tolist()
times=[]
for slot,j in enumerate([11,12]):
    q=float(c['impact_time_s'][slot]); k=round(q*120)-6120
    series=[]
    for offset in (-12,-3,0,3,6,12,24,30,60,120,180,240,360):
        i=k+offset
        point=dict(offset_ms=round(offset*1000/120,2),source_frame=i+6120,
          velocity_mps_gold_blue_vault_police=pack(v[i,[0,1,2,j]]),
          police_tilt_deg=round(float(np.degrees(np.arccos(np.clip(r[i,j,2,2],-1,1)))),2),
          tyre_compression_mm=pack(1e3*c['tyre_compression_m'][i,slot+2]),
          steel_displacement_max_m=round(float(np.linalg.norm(s[i,slot],axis=1).max()),4),
          tow_forces_kn=pack(t[i]/1000))
        series.append(point)
    dv=v[k+3]-v[k-3]
    times.append(dict(id=str(c['impact_vehicle_names'][slot]),hit_seconds=q,
        vault_delta_v_over_50ms_mps=pack(dv[2]),police_delta_v_over_50ms_mps=pack(dv[j]),
        speed_change_vault_mps=round(float(np.linalg.norm(v[k+3,2])-np.linalg.norm(v[k-3,2])),4),samples=series))
    print(times[-1]['id'],times[-1]['speed_change_vault_mps'],pack(dv[2]),pack(dv[j]),series[7]['police_tilt_deg'],series[3]['tow_forces_kn'])
(D/'evidence/reaction.json').write_text(json.dumps(times,ensure_ascii=False,indent=2)+'\n')
