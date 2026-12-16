"""Check final files and deliberately inject four faults to check rejection."""
import base64, hashlib, json, re, subprocess
from pathlib import Path
from copy import deepcopy
from collections import Counter
from build import D, positions, parse, check, dump

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1<<20),b""): h.update(chunk)
    return h.hexdigest()
def main():
    if not __debug__:raise RuntimeError('Please run without -O')
    rows=json.loads((D/'shots.json').read_text())
    assert rows==positions(parse())
    status=check(rows)
    def fault(i,op):
        bad=deepcopy(rows);op(bad[i-1])
        try:check(bad)
        except AssertionError:return
        raise RuntimeError('Fault not rejected '+str(i))
    fault(19,lambda s:s['before'].update(A='回到红后'))
    fault(30,lambda s:s.update(visible='BD'))
    fault(62,lambda s:s.update(start=244))
    fault(38,lambda s:s.update(prop='原卡又出现在港外'))
    status['negative_tests_rejected']=4
    audit=(D/'audit.md').read_text()
    status['v1']=dict(Counter(re.findall(r'\*\*(条件成立|成立|不成立)。\*\*',audit)))
    assert sum(status['v1'].values())==74
    old=D.parent/'2026-12-15-redline'
    assert sha(old/'outputs/film.mp4')==json.loads((old/'logs/verification.json').read_text())['film']['sha256']
    assert sha(old/'edit.json')==json.loads((old/'logs/generation.json').read_text())['summary']['edl_sha256']
    log=json.loads((D/'readthrough.json').read_text())
    takes=log['placements']
    assert [(x['n'],role,text) for x in rows for role,text in re.findall('(红|蓝|黄|灰|父|记者)「([^」]+)」',x['sound'])]==[(x['shot'],x['role'],x['text']) for x in takes]
    assert len(takes)==57 and not log['overflows']
    prev=0
    for x in takes:
        r=rows[x['shot']-1]
        assert r['start']<=x['start']<x['end']<=r['end'] and prev<=x['start']
        prev=x['end']
    status['dialogue_seconds']=round(sum(x['duration'] for x in takes),3)
    audio=D/'outputs/readthrough.m4a'
    assert sha(audio)==log['output_sha256'] and sha(D/'outputs/readthrough.srt')==log['subtitles_sha256']
    subprocess.run(['ffmpeg','-v','error','-xerror','-threads','1','-i',str(audio),'-f','null','-'],check=True)
    board=(D/'board.html').read_text()
    def data(key):return json.loads(re.search('id="'+key+'-data">(.+?)</script>',board,re.S)[1])
    assert data('shots')==rows
    meta=data('meta')
    assert base64.b64decode(meta['audio']['src'].split(',',1)[1])==audio.read_bytes()
    imgs=data('evidence');assert len(imgs)==74
    for k,v in imgs.items():assert base64.b64decode(v.split(',',1)[1])==(D/f'evidence/{int(k):02}.jpg').read_bytes()
    for k,v in meta['maps'].items():assert base64.b64decode(v.split(',',1)[1])==(D/f'maps/{k}.svg').read_bytes()
    assert len(meta['maps'])==4
    for md in D.glob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)',md.read_text()):
            if '://' not in link:assert (md.parent/link.split('#')[0]).exists(),(md,link)
    status['hashes']={str(x.relative_to(D)):sha(x) for x in [D/'board.html',D/'shots.json',D/'storyboard.md',audio,D/'outputs/readthrough.srt']}
    dump(status,'checks.json')
    print('OK',status)
if __name__=='__main__':main()
