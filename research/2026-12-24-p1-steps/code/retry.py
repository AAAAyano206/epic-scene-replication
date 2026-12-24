"""Deterministic closed-loop controller for caliper exposure, not a self-writing model."""
from pathlib import Path
import sys,json,hashlib
from PIL import Image
import numpy as np
from engine import experiment

def score(file,j):
    a=np.array(Image.open(file).resize((1024,576),Image.Resampling.BOX)).astype('int16')
    ids=np.array(Image.open(f'maps/id{j}.png')).astype('int16')
    cal=(ids[:,:,0]>207)&(ids[:,:,1]<10)&(ids[:,:,2]<10)
    tire=(ids[:,:,0]>210)&(ids[:,:,1]>126)&(ids[:,:,1]<198)&(ids[:,:,2]<92)
    red=(a[:,:,0]>90)&(a[:,:,0]-a[:,:,1]>60)&(a[:,:,0]-a[:,:,2]>60)
    hot=(a@np.array([.2126,.7152,.0722]))>202
    v=dict(red=float(red[cal].mean()),burn=float(hot[cal].mean()),spill=int(red[tire].sum()))
    v['accept_numeric']=.2<=v['red']<=.87 and v['burn']<.015 and v['spill']<=12
    v['input']=hashlib.sha256(file.read_bytes()).hexdigest()
    return v
def main(job,views,cue,scale):
    history={}
    for j in map(int,views):
        initial=Path('out')/('feedback' if scale==1 else ('east' if j<=3 else 'west'))/'sample'/f'0{j}.png'
        prev=score(initial,j)
        lo=.95;hi=2.3
        rec=[dict(round=0,gain=lo,**prev)]
        for step in range(1,3):
            if prev['accept_numeric']:break
            if prev['burn']>=.015 or prev['spill']>12 or prev['red']>.87:
                hi=rec[-1]['gain']
                if hi<=lo:lo=.38
            else:lo=rec[-1]['gain']
            gain=(lo+hi)/2
            slug=f'{job}-{j}-{step}'
            experiment(slug,'fbrake' if scale==1 else 'fboth',cue,[j],1287,scale,gain)
            prev=score(Path('out')/slug/'sample'/f'0{j}.png',j)
            rec.append(dict(round=step,gain=gain,**prev))
            print('MEASURED',slug,prev,flush=True)
        history[j]=rec
        Path('out',job+'.json').write_text(json.dumps(history,indent=1)+'\n')
if __name__=='__main__':main(sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]))
