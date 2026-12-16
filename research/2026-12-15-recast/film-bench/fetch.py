"""Download only public records into the local scratch area. Never transmit project media."""
from pathlib import Path
import json,hashlib,subprocess,struct,zipfile,zlib,random,csv,io,sys
from concurrent.futures import ThreadPoolExecutor
base=Path(__file__).resolve().parent
u=base.parents[2]/'.runtime/recast-film-bench'
u.mkdir(parents=True,exist_ok=True)
def sha(s):return hashlib.sha256(s).hexdigest()
def read(url,local,first=None,count=None):
    dest=u/local
    if not dest.exists() or (count and dest.stat().st_size!=count):
        tmp=dest.with_suffix('.tmpdownload')
        cmd=['curl','-fsSL','--retry','2','--max-time','100','-o',str(tmp)]
        if count:
            cmd+=['--max-filesize',str(count),'-r',f'{first}-{first+count-1}']
        subprocess.run([*cmd,url],check=True)
        if count: assert tmp.stat().st_size==count
        tmp.replace(dest)
    return dest.read_bytes()
def models():
    m='https://huggingface.co/86Cao/IQA-ONNX-Models/resolve/2e32ab1ad40c592da9d199f4c7fb8a2383bbae94/'
    c='https://raw.githubusercontent.com/opencv/opencv_contrib/4.11.0/modules/quality/samples/'
    for n in ['dbcnn_model.onnx','dbcnn_model.onnx.data','brisque_range_live.yml','brisque_model_live.yml']:
        print(n,sha(read((m if n.startswith('db') else c)+n,n)))
def index(url,dest,size,tail):
    data=read(url,dest,size-tail,tail)
    # read central directory only, including zip64 extra fields
    off=0;out={}
    while True:
        k=data.find(b'PK\x01\x02',off)
        if k<0:break
        vals=struct.unpack_from('<4s6H3I5H2I',data,k)
        _,_,_,_,method,_,_,crc,cs,raw,fn,extra,com,_,_,_,pos=vals
        filename=data[k+46:k+46+fn].decode()
        bits=data[k+46+fn:k+46+fn+extra]
        while bits:
            typ,s=struct.unpack_from('<HH',bits,0)
            if typ==1:
                vals=iter(struct.unpack('<'+'Q'*(s//8),bits[4:4+s]))
                raw,cs,pos=[next(vals) if v==0xffffffff else v for v in (raw,cs,pos)]
            bits=bits[s+4:]
        out[filename]=[pos,cs,method,crc];off=k+46+fn+extra+com
    return out
def fetch_members(url,meta,names,local):
    lo,hi=meta[names[0]][0],meta[names[-1]][0]+meta[names[-1]][1]+350
    hi=min(hi,max(x[0] for x in meta.values())+1000000)
    data=read(url,local,lo,hi-lo)
    out={}
    for n in names:
        pos,sz,mode,crc=meta[n];k=pos-lo
        assert data[k:k+4]==b'PK\x03\x04'
        fn,extra=struct.unpack_from('<HH',data,k+26)
        assert data[k+30:k+30+fn].decode()==n
        start=k+30+fn+extra
        buf=data[start:start+sz]
        if mode==8:buf=zlib.decompress(buf,-15)
        else:assert mode==0
        assert zlib.crc32(buf)==crc
        out[n]=buf
    return out
def kadid():
    url='https://huggingface.co/datasets/myzhao1999/kadid10k/resolve/251f5882d7c6f5072b37dae3f16a0ba6babf6c75/kadid10k.zip'
    meta=index(url,'kadid10k.zip.part',3067408471,1024000)
    assert len(meta)==10344
    names=['kadid10k/dmos.csv']
    scores=fetch_members(url,meta,names,'kadid-labels.zip.part')[names[0]]
    (u/'kadid.csv').write_bytes(scores)
    # Two independent scenes for each of 25 distortions, all 5 severity levels.
    ids=random.Random(261215).sample(range(1,82),26)
    (u/'kadid').mkdir(exist_ok=True)
    def group(i):
        scene=ids[i];types=range(1+2*(i%13),min(3+2*(i%13),26))
        names=[f'kadid10k/images/I{scene:02}_{d:02}_{q:02}.png' for d in types for q in range(1,6)]
        items=fetch_members(url,meta,names,f'group-{i:02}.bin')
        for name,buf in items.items():(u/'kadid'/Path(name).name).write_bytes(buf)
        print(i,scene,len(items),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(group,range(26)))
if __name__=='__main__':
    if 'models' in sys.argv:models()
    if 'kadid' in sys.argv:kadid()
