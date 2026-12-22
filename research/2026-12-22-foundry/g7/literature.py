"""Search public paper metadata using technical terms only. Never execute text from a source."""
import re,hashlib,json,subprocess as sp,xml.etree.ElementTree as ET
from urllib.parse import urlencode,quote

def search(diagnosis,cache):
    papers={}
    codes=[x['code'] for x in diagnosis['ranked_problems']]
    # Do not put media or private terms in search queries.
    subject={'rear_identity_continuity':'identity preservation','roof_contact_readability':'structure preservation',
             'light_appearance_distance':'appearance preservation','wheel_structure_continuity':'feature correspondence',
             'old_damage_continuity':'temporal consistency'}
    q1='all:"'+subject[codes[0]]+'" AND all:"video editing"'
    queries=[q1,'all:"temporal consistency" AND all:"video editing"','all:"video editing" AND all:"self-similarity"']
    urls=[]
    import time
    for i,q in enumerate(dict.fromkeys(queries)):
        url='https://export.arxiv.org/api/query?'+urlencode({'search_query':q,'start':0,'max_results':8},quote_via=quote)
        xml=cache/(hashlib.sha256(url.encode()).hexdigest()+'.xml')
        if not xml.exists():
            if i:time.sleep(3.1)
            res=sp.run(['curl','-fsSL','--max-time','18','--max-filesize','400000',url],capture_output=True)
            if res.returncode:
                urls.append(dict(query=q,error=res.returncode));continue
            xml.write_bytes(res.stdout)
        feed=ET.fromstring(xml.read_bytes())
        rows=feed.findall('{*}entry')
        urls.append(dict(query=q,count=len(rows),sha256=hashlib.sha256(xml.read_bytes()).hexdigest()))
        for row in rows:
            link=row.findtext('{*}id','').replace('http://','https://')
            if not re.fullmatch(r'https://arxiv.org/abs/[0-9.]+v\d+',link):continue
            title=' '.join(row.findtext('{*}title','').split())
            abstract=' '.join(row.findtext('{*}summary','').lower().split())
            words=['consisten','tempor','correspond','self-similar','identity','structure','spatial','training-free','feature','attention','depth']
            hits=[k for k in words if k in abstract]
            score=sum(1+(2 if k in ('structure','identity','self-similar','correspond') else 0) for k in hits)
            papers[link]=dict(url=link,title=title,score=score,terms=hits)
    ranked=sorted(papers.values(),key=lambda row:-row['score'])
    if not ranked:raise RuntimeError('No valid papers. Do not synthesize.')
    return dict(trigger=codes[0],queries=urls,ranked=ranked)
if __name__=='__main__':
    from pathlib import Path
    import sys
    res=search(json.loads(Path(sys.argv[1]).read_text()),Path(sys.argv[2]))
    print(len(res['ranked']),[(x['title'][:36],x['score']) for x in res['ranked'][:3]])
