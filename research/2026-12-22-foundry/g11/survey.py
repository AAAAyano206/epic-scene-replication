"""Fetch public research only. Keep bodies private, persist terms and hashes. Never run downloaded code."""
import json,hashlib,subprocess as sp,sys,re,time
from pathlib import Path
from html.parser import HTMLParser
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'g7'))
from literature import search
class Article(HTMLParser):
    def __init__(self):super().__init__();self.body=[];self.keep=False;self.skip=0
    def handle_starttag(self,t,attrs):
        if t=='article':self.keep=True
        if t in ('script','style'):self.skip+=1
    def handle_endtag(self,t):
        if t=='article':self.keep=False
        if t in ('script','style'):self.skip-=1
    def handle_data(self,x):
        if self.keep and not self.skip:self.body.append(x)
def articles(cache):
    evidence=[]
    for doc in ['2509.17818v1','2403.12962v1','2403.12002v2']:
        path=cache/(doc+'.html')
        url='https://arxiv.org/html/'+doc
        if not path.exists():
            resp=sp.run(['curl','-fsSL','--max-time','22','--max-filesize','8000000',url],capture_output=True)
            if resp.returncode:
                evidence.append(dict(url=url,available=False));continue
            path.write_bytes(resp.stdout);time.sleep(3.2)
        a=Article();a.feed(path.read_text(errors='ignore'))
        terms=' '.join(' '.join(a.body).lower().split())
        q=['self-attention','self-similarity','spatial','consistency','feature','layer','temporal','correspondence','motion','occlusion']
        evidence.append(dict(url=url,available=len(terms)>5000,letters=len(terms),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),counts={s:terms.count(s) for s in q}))
    return evidence
def scan(diagnosis,cache):
    works=search(diagnosis,cache)
    works['technical_reading']=articles(cache)
    return works
if __name__=='__main__':
    cache=Path(sys.argv[1]);cache.mkdir(exist_ok=True)
    data=scan(json.loads(Path(sys.argv[2]).read_text()),cache)
    print(len(data['ranked']),[(r['url'],r.get('letters',0)) for r in data['technical_reading']])
