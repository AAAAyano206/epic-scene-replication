"""Convert CCSA 2012 Camry v5a *surface* mesh from LS-DYNA input, privately.
Preserve the part ID, keep exterior faces of solid elements and all shells.
"""
import sys,re,time,hashlib,json,zipfile
from pathlib import Path
import numpy as np
HASH='ab781414ef68e424b2ccf1560a2ed9d43f558ae98fe0d10c3ea849ff6f4fdedae9716912005b45375bbc2e8bcf0dfc38'
def read(block,widths):
    lines=block.splitlines()
    start=next(i for i,s in enumerate(lines) if s and s[0]!=36)
    sample=lines[start:]
    if not all(len(s)>=sum(widths) and s[:1]!=b'$' for s in sample):
        sample=[s for s in sample if s.strip() and not s.startswith(b'$')]
    # LS-DYNA compact cards have no delimiter between adjacent full-width fields.
    a=np.array(sample,dtype='S%d'%sum(widths)).view('u1').reshape(-1,sum(widths))
    return np.column_stack([np.ascontiguousarray(a[:,o:o+l]).view('S%d'%l).astype('d' if l==16 else 'i4') for o,l in zip(np.cumsum([0]+widths),widths)])
def extract(src,out):
    t=time.time();sha=hashlib.sha384(src.read_bytes()).hexdigest()
    if sha!=HASH:raise ValueError('wrong archive')
    out.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(src)as z:
        assert z.testzip() is None
        key=z.read(next(p for p in z.namelist()if p.endswith('/camry-detailed-v5a.key'))).replace(b'\r',b'')
    names={}
    for m in re.finditer(br'(?m)^\*PART\n((?:[^*\n][^\n]*\n)+)',key):
        entries=[s.strip()for s in m[1].splitlines() if s and s[0]!=36]
        names[int(entries[1][:8])]=entries[0].decode('latin1')
    def card(k):
        a=key.index(b'\n*'+k+b'\n')+len(k)+3
        return key[a:key.index(b'\n*',a)]
    print('parts',len(names),flush=True)
    node=read(card(b'NODE'),[8,16,16,16]);xyz=node[:,1:].copy().astype('f')*.001
    ind=node[:,0].astype('i');index=np.full(ind.max()+1,-1,'i');index[ind]=np.arange(len(ind))
    print('nodes',len(node),xyz.min(0),xyz.max(0),flush=True)
    shells=read(card(b'ELEMENT_SHELL'),[8]*6)
    solids=read(card(b'ELEMENT_SOLID'),[8]*10)
    print('shells',len(shells),'solids',len(solids),flush=True)
    pat=np.array([[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]])
    faces=solids[:,2:][:,pat].reshape(-1,4);ids=np.repeat(solids[:,1],6)
    sort=np.sort(faces,1)
    v,b,c=np.unique(sort.view('V16').ravel(),return_index=True,return_counts=True)
    outer=b[c==1]
    quad=np.vstack((shells[:,2:6],faces[outer]))
    label=np.concatenate((shells[:,1],ids[outer]))
    quad[quad[:,3]==0,3]=quad[quad[:,3]==0,2]
    tri=index[quad[:,[[0,1,2],[0,2,3]]].reshape(-1,3)];label=np.repeat(label,2)
    assert tri.min()>=0
    tri1=np.sort(tri,1);ok=(tri1[:,0]!=tri1[:,1])&(tri1[:,1]!=tri1[:,2])
    tri=tri[ok];label=label[ok];s=np.argsort(label,kind='stable');tri=tri[s];label=label[s]
    pid,ix,counts=np.unique(label,return_index=True,return_counts=True)
    info=[]
    for pid0,i,n in zip(pid,ix,counts):
        p=xyz[tri[i:i+n].ravel()]
        info.append(dict(id=int(pid0),name=names[int(pid0)],start=int(i),faces=int(n),lo=p.min(0).round(5).tolist(),hi=p.max(0).round(5).tolist()))
    np.savez_compressed(out/'shell.npz',x=xyz,f=tri,p=label)
    log=dict(source=src.name,sha384=sha,parts=len(names),nodes=len(node),shells=len(shells),solids=len(solids),faces=len(tri),
             areas=info,seconds=time.time()-t)
    (out/'stats.json').write_text(json.dumps(log,indent=1)+'\n')
    print(len(tri),len(info),time.time()-t)
if __name__=='__main__':extract(*map(Path,sys.argv[1:]))
