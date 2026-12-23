"""Read numerical ablations, then search a public paper feed. Only metadata enters the search."""
import hashlib,json,re,sys,time,subprocess as sp
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
D=Path(__file__).resolve().parents[1]
cache=Path(sys.argv[1]);cache.mkdir(parents=True,exist_ok=True)
fit=json.loads((D/'evidence/fit.json').read_text())
crit=min(('no-memory','no-events'),key=lambda k:abs(fit[k]-fit['full']))
terms=['force','physics','motion','control','trajectory','video'] if crit=='no-events' else ['temporal','identity','consistency','attention','correspondence','video']
query=' AND '.join('all:'+k for k in terms[:2]+['video'])
urls=['https://export.arxiv.org/api/query?'+urlencode(dict(search_query=query,max_results=16,sortBy='relevance'))]
# Known reading list guards against empty feeds. Do not execute anything downloaded.
urls+=['https://arxiv.org/abs/'+k for k in ('2505.19386','2312.03641','2409.18964','2302.05543')]
records=[];downloads=[]
for url in urls:
 path=cache/(hashlib.sha256(url.encode()).hexdigest()+'.txt')
 if not path.is_file():
    r=sp.run(['curl','-fsSL','--connect-timeout','6','--max-time','18','--max-filesize','800000',url],capture_output=True)
    if r.returncode:downloads.append([url,'unavailable']);continue
    path.write_bytes(r.stdout)
    time.sleep(3.2)
 body=path.read_text();downloads.append([url,hashlib.sha256(path.read_bytes()).hexdigest()])
 if 'api/query' in url:
    rows=[(e.findtext('{*}id','').replace('http:','https:'),e.findtext('{*}title',''),e.findtext('{*}summary',''))for e in ET.fromstring(body).findall('{*}entry')]
 else:
    t=re.search(r'<meta name="citation_title" content="([^"]+)',body)
    a=re.search(r'<blockquote class="abstract[^>]*>(.*?)</blockquote>',body,re.S)
    rows=[(url,t[1],a[1])] if t and a else []
 for link,title,abstract in rows:
    if not re.fullmatch('https://arxiv.org/abs/[.0-9v]+',link):continue
    hits=[k for k in terms if k in abstract.lower()]
    if 'video' not in hits:continue
    records.append(dict(title=' '.join(title.split()),url=link,hits=hits,score=len(hits)+2*int(terms[0] in hits)))
records.sort(key=lambda r:-r['score'])
res=dict(weak_input=crit,effect=float(fit[crit]-fit['full']),query=query,downloads=downloads,ranked=records)
(D/'evidence/literature.json').write_text(json.dumps(res,indent=2)+'\n')
print(crit,len(records),records[:1])
