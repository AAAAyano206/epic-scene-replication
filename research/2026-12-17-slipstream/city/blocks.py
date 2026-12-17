"""Fetch only selected Helsinki waterfront blocks and central map index. Validate source CRC and record archive ranges."""
import concurrent.futures as ft,subprocess as sp,zipfile,sys,os,re,hashlib,json
from pathlib import Path
from fetch import Parts
base=Path(__file__).resolve().parent
def collect(key,tiles,folder):
    folder.mkdir(parents=True,exist_ok=True)
    r=Parts(key)
    z=zipfile.ZipFile(r)
    files=z.infolist()
    offsets={name:min(f.header_offset for f in files if f.filename.startswith(name+'/')) for name in tiles}
    def one(name):
        a=offsets[name]
        b=min(f.header_offset for f in files if f.header_offset>a and not f.filename.startswith(name+'/'))
        path=folder/(name+'.block')
        if not path.exists() or path.stat().st_size!=b-a:
            sp.run(['curl','--max-time','225','-fsSL','--retry','4','--retry-delay','2','--range',str(a)+'-'+str(b-1),r.address,'-o',path],check=True)
        assert path.stat().st_size==b-a
        print(name,b-a,flush=True)
        return dict(tile=name,offset=a,bytes=b-a,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    with ft.ThreadPoolExecutor(5) as t:
        records=list(t.map(one,tiles))
    # Read directory from the archive; no raw imagery or geometry is committed.
    (base/'blocks.json').write_text(json.dumps(dict(source=r.address,archive_bytes=r.size,tiles=records),indent=2)+'\n')
    local=folder/'survey.zip'
    with local.open('wb')as handle:
        for row in records:
            handle.seek(row['offset']);handle.write((folder/(row['tile']+'.block')).read_bytes())
        handle.seek(z.start_dir);r.seek(z.start_dir);handle.write(r.read())
    with zipfile.ZipFile(local)as src:
        for f in src.infolist():
            if f.filename.split('/')[0] not in tiles or f.is_dir():continue
            assert len(src.read(f))==f.file_size
    print('CRC checks passed')
if __name__=='__main__':collect('672496',['672496'+i+str(j) for i in 'abcd' for j in range(1,5)],Path(sys.argv[1]))
