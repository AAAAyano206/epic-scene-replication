#!/usr/bin/env python3
"""Render G51 real 3D support-reference videos on the Mac headless GL runtime.

Usage: .runtime/gl/bin/python research/2026-12-24-g51/tools/render_reference.py {rebound,norebound} [camera main|low]
Writes inputs/support-<arm>/support.mp4 (main, native Ref2VA input) and, for
camera=low, inputs/witness-low-<arm>/witness-low.mp4 (same ticks, diagnostic
only; never an H3 input or generated-film evidence).
"""
from __future__ import annotations
import importlib.util, json, sys, time, hashlib
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
G51 = Path(__file__).resolve().parents[1]
PROGRAMS = ROOT / 'research/2026-12-23-rebar/programs'
sys.path.insert(0, str(PROGRAMS)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import contact_mechanics as cm

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    arm = sys.argv[1]; cam = sys.argv[2] if len(sys.argv) > 2 else 'main'
    assert arm in ('rebound', 'norebound', 'nospark') and cam in ('main','low')
    # nospark is the single-variable verifiable counterfactual: identical
    # rebound/door-frame geometry, only the contacts.csv friction-spark layer off.
    sol = cm.solve(arm='rebound' if arm=='nospark' else arm)
    import render, body, props, lens, lining, cv2
    # G51 always uses the G50-correct forward physical states (no reversed arm).
    states = cm.load_states()
    render.a = states
    orig_deform = body.deform_tick
    structure_names = {"body","door_FL_glass_side_L","door_FR_glass_side_R","door_RL_glass_side_L","door_RR_glass_side_R","glass_rear","glass_side_L","glass_side_R","glass_windshield","headliner","pillar_lining","roof_fin","window_trim_L","window_trim_R"}
    audit=[]
    def deform_g51(b, st, tick, *, damage=True, coupled=False):
        m = orig_deform(b, st, tick, damage=damage, coupled=coupled)
        if not damage: return m
        D = np.maximum(np.array((st[tick].d0,st[tick].d1,st[tick].d2,st[tick].d3),dtype='f4'),0.)
        gvec = sol['g'][tick]
        p0 = b.position
        gfield = lining._roof_crush(p0, gvec.astype('f4')).astype('f4') if gvec.max()>0 else np.zeros(len(p0),'f4')
        df = lining._roof_crush(p0, D).astype('f4')
        names=b.part_names
        structure = np.isin(b.part,[i for i,n in enumerate(names) if n in structure_names])
        rightdoor = np.isin(b.part,[names.index('door_FR_body'),names.index('door_RR_body')])
        m['position_local'][structure,2] += gfield[structure]
        # Right-hand door frames follow roof-rail crush (permanent + elastic),
        # but are NOT the frozen left-door old-damage set.
        m['position_local'][rightdoor,2] += (-df[rightdoor] + gfield[rightdoor])
        m['g51_rebound_m']=float(gvec.max()); m['g51_rightdoor_m']=float(df[rightdoor].max())
        audit.append([int(tick),float(gvec.max()),float(df[rightdoor].max()), float(gfield[structure].max())])
        return m
    body.deform_tick = deform_g51
    import moderngl as gl
    # Replace axial spark emission wholesale with support-ground tangential work particles.
    spark_rows = cm.sparks(sol) if arm != 'nospark' else np.empty((0,11),'f8')
    props.trails = cm.trails
    d=G51/'inputs'/ (f'support-{arm}' if cam=='main' else f'witness-low-{arm}'); d.mkdir(parents=True,exist_ok=True)
    # Optional low diagnostic rig: same physical solver, separate camera only.
    if cam=='low':
        import dolly
        dolly.setup()
        eye,aim,r0,tr0,k0=lens._rig()
        rigs=[]
        for tick in range(480):
            x=float(states[tick].x); y=float(states[tick].y)
            eye_l=np.float32([x+3.44,y-6.70,.52+.25*np.exp(-((tick-145)/62.)**2)])
            aim_l=np.float32([x-.63,y-.64,.77+.40*np.exp(-((tick-145)/62.)**2)])
            f=1140.
            K=np.array([[f,0,672.],[0,f,312.],[0,0,1.]],dtype='f4')
            fw=aim_l-eye_l; fw/=np.linalg.norm(fw); rt=np.cross(fw,[0,0,1.]); rt/=np.linalg.norm(rt); up=np.cross(rt,fw)
            R=np.stack([rt,-up,fw],axis=0).astype('f4') # world->camera rows right, up, forward
            rigs.append((K,R,-(R@eye_l.astype('f8')),eye_l))
        lens.sample=lambda tick: tuple(a.copy() for a in rigs[int(tick)])
    t0=time.time()
    g=render.Scene('support',np.load(ROOT/'.runtime/rebar/light.npy'))
    g.particles=spark_rows
    enc=render.encoder(d/'support.mp4' if cam=='main' else d/'witness-low.mp4',24)
    key_ticks=[0,60,120,100,200,210,220,240,245,250,270,300,375,400,475]
    for t in range(480):
        if cam=='main' and t%5==0 or cam=='low':
            pic,seg=g.frame(t); enc.stdin.write(pic.tobytes())
            if t in key_ticks:
                cv2.imwrite(str(d/(('support' if cam=='main' else 'witness-low')+f'-{t:03}.jpg')),pic)
            if t%60==0: print(arm,cam,'tick',t,round(time.time()-t0,1),flush=True)
        else: g.assemble(t)
    enc.stdin.close(); assert enc.wait()==0
    meta=dict(schema='g51-contact-reference-v0.1',arm=arm,camera=cam,video=str((d/('support.mp4' if cam=='main' else 'witness-low.mp4')).relative_to(G51)),
              sha256=sha(d/'support.mp4' if cam=='main' else d/'witness-low.mp4'),fps=24,frames=480//5 if cam=='main' else 480,width=1344,height=624,
              duration_s=4.0 if cam=='main' else 20.0,ticks_physics=480,render_seconds=round(time.time()-t0,1),mechanics=cm.summary(sol),
              sparks_rows=len(spark_rows),sparks_by_tick={str(int(t)):int((spark_rows[:,0]==t).sum()) for t in np.unique(spark_rows[:,0])},right_door_max_audit=float(max(x[2] for x in audit)),spark_ablation=(arm=='nospark'),geometry_arm='rebound',contact_validation=cm.contact_checks(sol))
    (d/'meta.json').write_text(json.dumps(meta,indent=2)+'\n')
    np.savetxt(d/'deform_audit.csv',audit,fmt='%.8g',delimiter=',',comments='',header='tick,g51_rebound_max_m,rightdoor_inward_m,roof_outward_max_m')
    np.savetxt(d/'sparks.csv',spark_rows,fmt='%.8g',delimiter=',',comments='',header='tick,corner,normal_force_N,x,y,z,vx,vy,vz,life,power')
    print('DONE',arm,cam,meta['sha256'],meta['render_seconds'],flush=True)

if __name__=='__main__': main()
