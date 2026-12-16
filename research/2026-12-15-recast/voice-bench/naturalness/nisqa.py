"""Test MIT NISQA-TTS architecture and CC BY-NC-SA 4.0 weights for internal evaluation only."""
import inspect,ast,sys,math,copy
from check import b,u,torch,np,sha,stats,paired,sp,json,time,itertools
from scipy.signal import get_window
from scipy.io.wavfile import read
from scipy.fft import rfft
from functools import lru_cache
import torch.nn as nn
import torch.nn.functional as F
from torch.nn.utils.rnn import pad_packed_sequence,pack_padded_sequence
from torch.utils.data import Dataset
def prepare():
    f=u/'nisqa/NISQA_lib.py'
    model=u/'nisqa/nisqa_tts.tar'
    assert sha(f)=='f3ace1c00e21ae06e5d0fed9710f4e988c13685b2316a3b3ded46607fb25b71e'
    assert sha(model)=='c556a954cd9536360b4fe6f524ad432816509cd22f436f345b281a7851360656'
    mod=ast.parse(f.read_text())
    mod.body=[i for i in mod.body if isinstance(i,ast.ClassDef) or (isinstance(i,ast.FunctionDef) and i.name=='segment_specs')]
    scope=globals().copy();exec(compile(mod,str(f),'exec'),scope)
    d=torch.load(model,map_location='cpu',weights_only=True)
    keys=inspect.signature(scope['NISQA']).parameters
    net=scope['NISQA'](**{k:d['args'][k] for k in keys})
    net.load_state_dict(d['model_state_dict'],strict=True)
    return net.eval(),scope['segment_specs']
@lru_cache
def mel(sr):
    slope=np.log(6.4)/27
    m=np.linspace(0,15+np.log(8)/slope,50)
    edges=np.where(m<15,m*(200/3),1000*np.exp((m-15)*slope))
    d=np.diff(edges)
    ramp=edges[:,None]-np.fft.rfftfreq(4096,1/sr)
    tri=np.maximum(0,np.minimum(-ramp[:-2]/d[:-1,None],ramp[2:]/d[1:,None]))
    return (tri*2/(edges[2:]-edges[:-2])[:,None]).astype('f')
def spec(x,sr):
    win=int(.02*sr);hop=int(.01*sr)
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,2048,mode='reflect'),4096)[::hop]
    start=(4096-win)//2
    w=np.zeros(4096,dtype='f');w[start:start+win]=get_window('hann',win)
    S=mel(sr)@np.abs(rfft(frames*w,axis=1,workers=1)).T
    db=20*np.log10(np.maximum(1e-4,S))
    return np.maximum(db,db.max()-80)
def run(net,seg,x,sr):
    tile,n=seg('clip',spec(x,sr),15)
    with torch.inference_mode():return float(net(tile[None],torch.tensor([int(n)])).item())
def decode(f):
    rate,x=read(f)
    if x.ndim>1:x=x.mean(1)
    if x.dtype.kind=='i':x=x.astype('f')/float(2**(x.itemsize*8-1))
    return x.astype('f'),rate
if __name__=='__main__':
    t=time.monotonic();net,seg=prepare()
    rec=json.loads((b/'results.json').read_text())
    selected=rec['rows']
    for x in selected:
        p=u/(x['group']+'-'+x['file']);assert sha(p)==x['sha256']
        x['model']=run(net,seg,*decode(p))
    by={c:[x for x in selected if x['group']==c] for c in ('gt','wg','impl','expl')}
    pairs={a+'-'+z:paired(by[a],by[z]) for a,z in itertools.combinations(by,2)}
    met={c:stats(rows) for c,rows in by.items()}
    met['all']=stats(selected);met['generated']=stats(by['impl']+by['expl'])
    q=pairs['impl-expl']
    accept=met['all']['spearman']>=.5 and met['generated']['spearman']>=.4 and q['n']>0 and q['agree']/q['n']>=.65
    rec.update(model='NISQA-TTS 1.0 with NumPy/SciPy Slaney frontend',weights_sha256=sha(u/'nisqa/nisqa_tts.tar'),extra_protocol_sha256=sha(b/'nisqa-protocol.md'),accept=accept,metrics=met,pairs=pairs)
    (b/'nisqa-results.json').write_text(json.dumps(rec,indent=2,allow_nan=False)+'\n')
    print('ratings',rec['total_ratings'],'elapsed',time.monotonic()-t,'accepted',accept)
    print(met['all'],met['generated'],q)
