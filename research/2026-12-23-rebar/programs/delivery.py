"""Cross-check every deliverable, including the two padded H3 decoder outputs."""
import subprocess as sp,json,hashlib
from pathlib import Path
from review import E,O,sha,D
def main():
    index={}
    def visit(x):
        if isinstance(x,dict):
            if 'file'in x and 'decoded'in x:index[x['file']]=x
            else:
                for z in x.values():visit(z)
        if isinstance(x,list):
            for z in x:visit(z)
    for f in E.glob('*-audit.json'):visit(json.loads(f.read_text()))
    records=[]
    for path in sorted([*O.glob('*.mp4'),*(D/'takes').glob('*.mp4')]):
        info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,duration,r_frame_rate','-of','json',str(path)]))['streams'][0]
        digest=sha(path)
        if path.parent==O:
            assert float(info['duration'])==(16 if '-slow' in path.name else 4),path
            x=index.get(path.name)
            if x:
                assert x['sha256']==digest and not x['repeats'],path
                if path.name.endswith('-slow.mp4') and path.name!='loads-slow.mp4':
                    assert index[path.name.replace('-slow','')]['decoded']==x['decoded']
            else:raise ValueError(path)
        else:
            assert int(info['nb_frames'])==107 and digest in (E/(path.stem+'-stream.txt')).read_text()
        records.append(dict(name=str(path.relative_to(D)),sha256=digest,**info))
    (E/'videos.json').write_text(json.dumps(records,indent=1)+'\n')
    print(len(records),'films checked')
if __name__=='__main__':main()
