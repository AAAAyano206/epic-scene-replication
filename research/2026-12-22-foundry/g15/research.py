"""Search public work using technical queries only. Neither papers nor snippets are executable."""
import json,sys,hashlib,re,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,quote
import xml.etree.ElementTree as ET
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'g7'))
from literature import search
def fetch(key,cache):
    url='https://export.arxiv.org/api/query?'+urlencode({'id_list':key},quote_via=quote)
    path=cache/(key+'.xml')
    if not path.exists():
        r=subprocess.run(['curl','-fsSL','--max-time','18','--max-filesize','300000',url],capture_output=True)
        time.sleep(3.2)
        if r.returncode:return None
        path.write_bytes(r.stdout)
    root=ET.fromstring(path.read_bytes()).find('{*}entry')
    if root is None or key not in root.findtext('{*}id',''):return None
    terms=' '.join(root.findtext('{*}summary','').lower().split())
    return dict(title=' '.join(root.findtext('{*}title','').split()),url='https://arxiv.org/abs/'+key,
      sha=hashlib.sha256(path.read_bytes()).hexdigest(),terms=[k for k in VOCAB if k in terms])
VOCAB=['correspondence','structure','temporal','attention','injection','motion','consistency','memory','feature','locality','sparse','editing','identity']
def investigate(feedback,cache):
    cache.mkdir(exist_ok=True,parents=True)
    work=search(feedback,cache)
    docs={}
    for p in work['ranked'][:6]:
        key=re.sub(r'v\d+$','',p['url'].split('/')[-1]);docs[key]=p
    for key in ('2609.04190','2504.10317','2403.14468'):
        q=fetch(key,cache)
        if q:docs[key]=q
    work['screened']=list(docs.values())
    return work
if __name__=='__main__':
    a=investigate(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2]))
    print(a['trigger'],len(a['ranked']),[(v['url'],v['terms']) for v in a['screened']])
