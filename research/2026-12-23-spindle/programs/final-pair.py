"""Final P / M / S picture comparison."""
import review as r,json
r.compare('final',['passive','settle','seam'])
out={}
for tag in ['final','final-detail']:
    r.prev.slow(tag)
    a,b=[r.prev.inspect(r.O/(tag+end+'.mp4')) for end in ('','-slow')]
    assert a['decoded']==b['decoded']
    out[tag]=[a,b]
(r.E/'final-audit.json').write_text(json.dumps(out,indent=1)+'\n')
