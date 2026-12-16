"""Check repeated father dialogue separately from the frozen deduplicated identity benchmark."""
import csv,sys
import numpy as np
from pathlib import Path
import score as s
v=sys.argv[1];p=s.read(v+'.json')
for key in ('tsv','stem','mix'):
    assert s.sha(s.root/p[key]['path'])==p[key]['sha256']
rows=[r for r in csv.DictReader((s.root/p['tsv']['path']).open(),delimiter='\t') if r['role']=='父']
assert len(rows)==6 and rows[0]['text']==rows[5]['text'] and rows[2]['text']==rows[4]['text']
dry=s.unpack(s.root/p['stem']['path']);mix=s.unpack(s.root/p['mix']['path'])
emb={'dry':[],'mix':[]};audit=[];corr=[]
with s.Network() as net:
    for r in rows:
        l=int(float(r['start'])*16000);z=int(float(r['end'])*16000)
        a,h=s.window(dry[l:z]); start=l+a;end=l+h
        for tag,x in [('dry',dry),('mix',mix)]:emb[tag].append(net.embed(x[start:end]))
        audit.append(dict(start=float(r['start']),**s.pitch(dry[start:end])))
for i,j in [(0,5),(2,4)]:
    cut=[dry[round(float(rows[k]['start'])*16000):round(float(rows[k]['end'])*16000)] for k in [i,j]]
    n=min(len(x) for x in cut)
    corr.append(dict(times=[audit[i]['start'],audit[j]['start']],seconds=n/16000,corr=float(np.corrcoef(cut[0][:n],cut[1][:n])[0,1])))
res=dict(windows=audit,pcm_start_aligned=corr,**{k:(np.stack(a)@np.stack(a).T).round(4).tolist() for k,a in emb.items()})
s.save(v+'-father.json',res)
print(audit,corr)
