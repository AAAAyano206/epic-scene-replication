"""Export only the authored action plates, with frame-accurate shot boundaries."""
from pathlib import Path
import sys,json,subprocess as sp
D=Path(__file__).resolve().parents[1];G=D.parents[1]/'.runtime/grit'
P=D.parent/'2026-12-18-harbor'
source=D.parent/'2026-12-18-slipway/outputs/slipway.mp4'
def shots():
    return json.loads((P/'evidence/harbor-print-edl.json').read_text())['cut']
if __name__=='__main__':
    dest=G/'scans';dest.mkdir(exist_ok=True)
    for x in shots():
        if x['name'] not in sys.argv[1:]:continue
        a,b=x['start'],x['end']
        assert x['src'].startswith('plate-')
        f=dest/(x['name']+'.mp4')
        sp.run(['ffmpeg','-v','error','-y','-threads','2','-ss',str(a/24),'-i',str(source),'-frames:v',str(b-a),'-an','-vf','format=yuv420p','-c:v','libx264','-preset','fast','-crf','13','-threads','3',str(f)],check=True)
        print(x['name'],a,b,flush=True)
