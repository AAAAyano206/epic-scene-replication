"""Rebuild the production stem, with an escape instead of a phantom side impact or spin."""
from pathlib import Path
import sys,os
b=Path(__file__).resolve().parent;u=b.parents[1]/'.runtime/recast'
sys.path.insert(0,str(b.parent/'2026-12-15-blackbox/sound'))
import render as fx
import numpy as np
class Stage(fx.Stage):
 def add(self,mono,start,level_db,pan=0.,pan_end=None):
    if start in (171.78,172.01,172.08,246.0,249.0,250.45) and not getattr(self,'permit',False):return
    super().add(mono,start,level_db,pan,pan_end)
if __name__=='__main__':
 fx.verify_inputs()
 times,speeds=fx.load_speed()
 rng=np.random.default_rng(fx.SEED)
 stage=Stage(u/'bus.f32')
 rev=fx.decode_audio(fx.REV,1,'highpass=f=45,lowpass=f=14500')
 crash=fx.decode_audio(fx.CRASH,1,'highpass=f=32,lowpass=f=15000')
 fx.add_locations(stage,rng)
 fx.add_vehicles(stage,rng,times,speeds)
 stage.permit=False
 fx.add_story_events(stage,rng,rev,crash)
 stage.permit=True
 fx.add_real_doppler(stage,rev,171.76,.97,-.75,1.07,-14.2,1.05)
 stage.add(fx.tire_squeal(rng,.98,.58),171.92,-19,.84,.05)
 fx.add_real_doppler(stage,rev,246.45,-.77,.87,.95,-17.4,1.82)
 # Keep the location sound from four H3 plates. Guard against the foreign voice on the father plate.
 def bed(path,at,seconds,level,pan0,pan1,lo=70,hi=8500,offset=0.):
    raw=fx.decode_audio(path,1,'highpass=f='+str(lo)+',lowpass=f='+str(hi))
    x=raw[round(offset*48000):round((offset+seconds)*48000)].copy()
    x*=.86/max(np.max(np.abs(x)),.001)
    stage.add(fx.fade(x,.19,.20),at,level,pan0,pan1)
 old=b.parent/'2026-12-15-blackbox/outputs/takes'
 new=b/'outputs/takes'
 bed(new/'night.mp4',0,3.62,-21,-.2,.09,60,1650)
 bed(old/'rail.mp4',3.14,6.33,-16.9,-.17,.22,46,4400)
 bed(new/'night.mp4',65.75,4.21,-16.3,-.7,.47,58,5500,1.78)
 bed(new/'chase.mp4',225.86,5.86,-17.9,-.6,.67)
 bed(new/'brakes.mp4',262.0,5.74,-13.5,.57,-.25)
 bed(new/'wreck.mp4',205.30,4.55,-18,.25,.03)
 stage.add(fx.synth_impact(rng,1.25,.74),203.06,-9,.21)
 stage.add(fx.synth_impact(rng,.74,.60),205.19,-9.5,.26)
 # Gavel followed by early reflections in the hangar.
 for d,g in ((0,-15),(.063,-24),(.148,-30)):
    stage.add(fx.resample_pitch(fx.gear_clack(rng),.78),19.91+d,g,-.05)
 stage.add(fx.radio_click(rng),277.91,-22,.04)
 stage.add(fx.radio_click(rng),281.18,-22,.04)
 stage.add(fx.gear_clack(rng),137.91,-24,-.1)
 # Leave room for the call and answer after the rollover.
 x=stage.audio
 for t in [203.4,205.4]:
    k=round(t*48000)
    if t==203.4:x[k:k+24000]*=np.linspace(1,.42,24000)[:,None]
    else:x[k:k+24000]*=np.linspace(.42,1,24000)[:,None]
 x[round(203.9*48000):round(205.4*48000)]*=.42
 print(fx.write_stage(stage,u/'production.wav'))
 stage.close();(u/'bus.f32').unlink()
