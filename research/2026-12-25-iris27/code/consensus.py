"""Only regions improved on the development cameras for all three runs may change."""
import finish,learn,physical
from finish import *
names=['delta','delta278','delta279']
learn.rows=json.load(open('data/corrected.json'))
def choose():
 ok=np.ones(5,dtype=bool);res=[]
 for name in names:
  d=json.load(open('work/'+name+'.json'))
  a,b=[np.nanmean(np.array([r[k]for r in d['dev']],float),0)[1:] for k in ('sh','delta')]
  ok&=b<a
  res.append(T(np.load('work/'+name+'.npy')))
 return np.r_[ok,False],t.stack(res).median(dim=0).values
def main():
 s=Scan();ok,delta=choose()
 delta*=T(ok)[s.parts,None]
 stats=dict(allow=ok.tolist())
 for g in ['dev','check']:
  metrics=learn.eval_group(s,g,dict(sh=s.color,blend=lambda C:s.color(C)+delta))
  stats[g]=metrics
  print(g,[learn.summary(metrics,k) for k in ['sh','blend']])
 Path('work/consensus.json').write_text(json.dumps(stats,indent=1))
 def fit(s):
  s.dc+=delta
  return assembly(s)
 physical.complete=fit;physical.lot=stage;finish.lighting='mall'
 physical.shoot('consensus','mall',YAW)
 print(ok)
if __name__=='__main__':main()
