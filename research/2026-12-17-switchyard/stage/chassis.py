"""Underside assemblies and collision-dependent roof light failure for the rollovers.
The G-Class tow vehicles never use these sedan parts. Dimensions in metres.
"""
import math
import json
import numpy as np
from pathlib import Path
from stage import load
from mathutils import Euler,Vector
import bpy

def install(cars):
    black=load.steel('Underseal',(.042,.039,.036),.69,.23,True)
    anod=load.steel('Pressed steel',(.139,.129,.112),.52,.76,True)
    alu=load.steel('Scuffed aluminium',(.315,.303,.284),.39,.74,True)
    hot=load.steel('Oxide',(.217,.11,.044),.53,.73,True)
    rubber=load.steel('CV boot',(.012,.013,.014),.68,.05)
    # Build detailed undersides only for cars that actually receive a large
    # impulse.  This keeps the city render light while ensuring every rollover
    # can expose a proper floor, subframes, exhaust and suspension members.
    events_path=Path(__file__).resolve().parents[1]/'physics'/'events.json'
    events=[]
    if events_path.exists():
        payload=json.loads(events_path.read_text())
        events=payload.get('events',[]) if isinstance(payload,dict) else payload
    failure={}
    for event in events:
        impulse=float(event.get('impulse',event.get('peak_step_impulse',0)))
        if impulse<2600:continue
        for key in ('a','b'):
            name=str(event.get(key,''))
            if not name.startswith('police'):continue
            j=3+int(name[6:]);frame=round(float(event['t'])*120)
            failure[j]=min(failure.get(j,frame),frame)
    selected=sorted(j for j in failure if j in cars)
    if not selected:
        selected=sorted(j for j in cars if j>=3)[-2:]
    lamps={'_failure':failure,'_wheel_rest':{}}
    for j in selected:
        root=cars[j].root
        def panel(p,d,mat=anod,b=.014,r=0):
            return load.shape('Subframe',p,d,mat,root,b,rot=(0,0,r))
        def bar(a,b,r,mat=anod):return load.rod('Member',a,b,r,mat,root)
        panel((0,0,.193),(1.44,3.74,.062),black,.026)
        for side in (-1,1):
            panel((side*.603,.01,.163),(.091,3.77,.093),anod,.018)
            panel((side*.595,.03,.110),(.068,2.35,.016),black,.006)
            for x in (.236,.342,.448):
                panel((side*x,.07,.158),(.042,1.89,.046),anod,.012)
            for y in (-1.44,1.45):
                bar((side*.19,y,.205),(side*.79,y,.259),.044,anod)
                for v in [-1,1]:bar((side*.405,y+v*.228,.159),(side*.774,y,.218),.031,black)
                for k in range(5):
                    bar((side*(.587+.03*k),y,.222),(side*(.605+.03*k),y,.224),.073,rubber)
            for y in (-1.14,-.41,.34,.98,1.54):
                panel((side*.603,y,.103),(.063,.102,.032),alu,.005)
                load.shape('Fastener',(side*.603,y,.082),(.016,0,.026),black,root,.002,6)
        for y in [-1.46,1.45]:
            panel((0,y,.145),(1.179,.194,.082),black,.023)
            panel((0,y,.123),(.436,.386,.128),anod,.054)
            for i in range(7):panel((.041*(i-3),y,.06),(.019,.239,.017),alu,.004)
        bar((0,-1.31,.141),(0,1.21,.141),.049,anod)
        for y in [-.994,.351,.88]:panel((0,y,.099),(.26,.062,.036),black,.009)
        for sign in [-1,1]:
            x=.185*sign
            load.tube('Exhaust',[(x,1.49,.136),(x,1.04,.118),(x*.795,.88,.097),
               (x*.795,-1.22,.109),(sign*.331,-1.54,.099),(sign*.465,-1.809,.129),
               (sign*.535,-2.13,.134),(sign*.535,-2.351,.15)],.034,hot,root)
            bar((x*.795,.72,.103),(x*.795,.411,.103),.058,alu)
            panel((sign*.451,-1.94,.15),(.291,.419,.146),anod,.062,sign*.13)
            for y in [-1.80,-2.057]:panel((sign*.45,y,.079),(.26,.027,.012),alu,.005)
            bar((sign*.535,-2.22,.147),(sign*.535,-2.365,.151),.049,alu)
        panel((0,.988,.158),(.81,.52,.091),black,.025)
        for k in range(6):panel((0,.826+.064*k,.115),(.56,.032,.017),anod,.006)
        lamps[j]=[(obj,obj.scale.copy()) for obj in root.children_recursive if 'lightbar-' in obj.name]
        wheel=[]
        for obj in cars[j].wheels:
            wheel.append((obj,obj.location.copy(),obj.rotation_euler.copy()))
        lamps['_wheel_rest'][j]=wheel
    return lamps

def apply(cars,lights,state_row,index):
    failure=lights.get('_failure',{})
    for j,f in failure.items():
        if j not in cars or j not in lights:continue
        if index>=f:
            for m in cars[j].light_materials:
                m.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=0
            # The upper shell is displaced by the structure solver. Collapse the lamp housing locally.
            q=np.clip((index-f)/8.,0,1)
            for obj,rest in lights[j]:obj.scale.z=rest.z*(1-.84*q)
            # A violent shell impulse also bends one wheel station.  Keep the
            # hub attached at first, then let the suspension sag and toe out.
            # The wheel remains on the same body clock, so it cannot pop to a
            # different position between camera angles.
            u=float(np.clip((index-f)/22.,0,1))
            wheel_slot=(j+1)%4
            for slot,(obj,location,rotation) in enumerate(lights['_wheel_rest'].get(j,())):
                obj.location=location
                # fleet.pose owns the rolling X angle; retain it here.
                obj.rotation_euler.y=rotation.y
                obj.rotation_euler.z=rotation.z
                if slot==wheel_slot:
                    side=-1.0 if slot in (0,2) else 1.0
                    obj.location.z-=.19*u
                    obj.location.x+=side*.14*u
                    obj.rotation_euler.y+=side*.47*u
