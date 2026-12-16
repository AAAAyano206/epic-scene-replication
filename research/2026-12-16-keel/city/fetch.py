"""Read an indexed subset of the City of Helsinki's CC BY 4.0 survey archive."""
from pathlib import Path
import io,os,sys,zipfile,subprocess as sp,hashlib,json
url='https://3d.hel.ninja/data/mesh/Helsinki3D-MESH_2017_OBJ_2km-250m_ZIP/'
lengths=dict(zip(('672496','672498','674498','670496'),(1937055920,673163182,1311846343,1085480241)))
class Parts(io.RawIOBase):
    def __init__(self,key):
        self.size=lengths[key];self.address=url+'Helsinki3D_2017_OBJ_'+key+'x2.zip'
        self.at=0;self.cache=b'';self.offset=0
    def seekable(self):return True
    def seek(self,i,how=0):
        self.at=[0,self.at,self.size][how]+i
        return self.at
    def tell(self):return self.at
    def read(self,n=-1):
        n=self.size-self.at if n<0 else min(n,self.size-self.at)
        if n<=0:return b''
        if not self.offset<=self.at<=self.offset+len(self.cache)-n:
            self.offset=self.at if self.at<self.size-1024*1024 else self.size-1024*1024
            end=min(self.size,self.at+max(n,65536))
            self.cache=sp.check_output(['curl','-fsSL','--max-time','240','--retry','3','--max-filesize',str(end-self.offset),'-r',str(self.offset)+'-'+str(end-1),self.address])
            assert len(self.cache)==end-self.offset
        off=self.at-self.offset;self.at+=n
        return self.cache[off:off+n]
def fetch(key,directory,pattern):
    z=zipfile.ZipFile(Parts(key))
    if not pattern:
        for f in z.infolist():print(f.filename,f.compress_size)
        return
    out=Path(directory);out.mkdir(exist_ok=True,parents=True)
    for f in z.infolist():
        if f.is_dir() or not any(k in f.filename for k in pattern):continue
        p=out/Path(f.filename).name
        if not p.exists():
            data=z.read(f);p.write_bytes(data)
        print(key,p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
if __name__=='__main__':fetch(sys.argv[1],sys.argv[2],sys.argv[3:])
