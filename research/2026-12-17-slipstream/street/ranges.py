"""Download selected public PandaSet camera entries by original ZIP range and verify CRCs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time,hashlib,zipfile,subprocess as sp,sys,json,os
base=Path(sys.argv[1]);base.mkdir(exist_ok=True,parents=True)
url='https://huggingface.co/datasets/georghess/pandaset/resolve/main/pandaset.zip'
size=44520528731
def fetch(a,b):
    file=base/f'{a}-{b}.part'
    if not file.exists() or file.stat().st_size!=b-a:
        for attempt in range(5):
            pr=sp.run(['curl','-fsSL','--max-time','230','--retry','4','--retry-delay','2','--max-filesize',str(b-a),'-r',f'{a}-{b-1}',url+f'?download=true&span={a}-{b}-{attempt}','-o',file])
            if pr.returncode==0 and file.stat().st_size==b-a:break
            time.sleep(1)
    assert file.stat().st_size==b-a
    return a,file
def prepare():
    if not (base/'index.zip').exists():
        a,file=fetch(44511437290,size)
        with (base/'index.zip').open('wb')as f:f.seek(a);f.write(file.read_bytes())
    return zipfile.ZipFile(base/'index.zip')
z=prepare()
def job(group):
    a=min(i.header_offset for i in group);b=max(i.header_offset+i.compress_size+512 for i in group)
    _,part=fetch(a,b)
    from io import BytesIO
    import zlib,struct
    buf=part.read_bytes()
    for i in group:
        off=i.header_offset-a
        pos=off+30+sum(struct.unpack_from('<HH',buf,off+26))
        binary=buf[pos:pos+i.compress_size]
        data=zlib.decompress(binary,-15)if i.compress_type==8 else binary
        assert len(data)==i.file_size and zlib.crc32(data)==i.CRC
        path=base/Path(i.filename).relative_to('pandaset')
        assert '..' not in path.parts
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data)
    print('ok',a,b-a,len(group),flush=True)
if __name__=='__main__':
    groups=[]
    for arg in sys.argv[2:]:
        scene,eye=arg.split('/')
        if eye=='license':groups.append([z.getinfo('pandaset/'+scene+'/LICENSE.txt')]);continue
        prefix='pandaset/'+scene+'/camera/'+eye+'_camera/'
        if eye.endswith('-test'):groups.append([z.getinfo(prefix.replace('-test_camera','_camera')+'40.jpg')]);continue
        chunk=[]
        for i in z.infolist():
            if not i.filename.startswith(prefix) or i.is_dir():continue
            if chunk and i.header_offset>chunk[0].header_offset+4400000:groups.append(chunk);chunk=[]
            chunk.append(i)
        if chunk:groups.append(chunk)
    with ThreadPoolExecutor(max_workers=5)as jobs:list(jobs.map(job,groups))
