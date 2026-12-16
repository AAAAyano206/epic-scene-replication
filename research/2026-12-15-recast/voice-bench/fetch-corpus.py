"""Download a small, speaker-stratified AISHELL-3 test subset, one WAV each request."""
import csv, hashlib, json, random, subprocess, collections, concurrent.futures, time, wave
from pathlib import Path
base=Path(__file__).resolve().parent
cache=base.parents[2]/'.runtime/recast-voice-bench'
cache.mkdir(exist_ok=True,parents=True)
ver='e1af0fa23933585f1844b3c07b71006f86589bab'
data='https://huggingface.co/datasets/shenyunhang/AISHELL-3/resolve/'+ver+'/'
def fetch(url,local):
    if not local.is_file():
        temp=local.with_suffix(local.suffix+'.part')
        subprocess.run(['curl','-fsSL','--retry','3','--retry-all-errors','--connect-timeout','15','--max-time','50','-o',str(temp),url],check=True)
        temp.replace(local)
    return local
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def get(row):
    split,spk,gender,source=row
    path=fetch(data+source,cache/Path(source).name)
    with wave.open(str(path),'rb') as f:
        assert f.getnchannels()==1 and f.getframerate()==44100 and f.getsampwidth()==2
        return (*row,round(f.getnframes()/f.getframerate(),6),sha(path))
if __name__=='__main__':
    started=time.monotonic()
    manifest=base/'sample.csv'
    if manifest.exists():
        with manifest.open() as f:
            entries=list(csv.DictReader(f))
        assert len(entries)==128
        def verify(item):
            src=item['source']
            assert src.startswith('test/wav/SSB') and src.endswith('.wav')
            file=fetch(data+src,cache/Path(src).name)
            if sha(file)!=item['sha256']:raise ValueError(src)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(verify,entries))
        print('Verified all 128 fixed AISHELL-3 files.')
        raise SystemExit(0)
    meta=json.loads(fetch('https://huggingface.co/api/datasets/shenyunhang/AISHELL-3/revision/'+ver,cache/'corpus-meta.json').read_text())
    assert meta['sha']==ver
    labels=fetch(data+'spk-info.txt',cache/'spk-info.txt')
    gender={s.split()[0]:s.split()[2] for s in labels.read_text().splitlines() if s.startswith('SSB') and s.split()[1] in ['B','C','D']}
    files=collections.defaultdict(list)
    for rec in meta['siblings']:
        p=rec['rfilename']
        if p.startswith('test/wav/') and p.endswith('.wav'):files[p.split('/')[2]].append(p)
    rng=random.Random(261215)
    rows=[]
    for group in ['female','male']:
        names=sorted(k for k in files if gender.get(k)==group and len(files[k])>=8)
        for rank,k in enumerate(rng.sample(names,8)):
            for src in sorted(rng.sample(sorted(files[k]),8)):
                rows.append(('cal' if rank<4 else 'test',k,group,src))
    print(len(rows), 'files planned',sorted(set(e[1] for e in rows)),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        ret=[]
        for i,val in enumerate(pool.map(get,rows),1):
            ret.append(val)
            if i%16==0:print(i,round(time.monotonic()-started,2),flush=True)
    with (base/'sample.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['group','speaker','gender','source','seconds','sha256'])
        w.writerows(ret)
    print('labels',sha(labels))
