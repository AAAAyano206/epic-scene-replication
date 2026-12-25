"""Verify documented links, every frame, its recorded input and the review index."""
from pathlib import Path
import hashlib,json,re,cv2,collections
root=Path(__file__).resolve().parents[1]
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check():
    expected=json.loads((root/'inventory.json').read_text())
    actual={str(p.relative_to(root)) for p in (root/'frames').glob('*/??.png')}
    assert len(actual)==len(expected)==len({r['sha256'] for r in expected})
    assert actual=={r['file'] for r in expected}
    page=(root/'review.html').read_text()
    totals=collections.Counter()
    for d in expected:
        f=root/d['file'];m=json.loads(f.with_suffix('.json').read_text())
        assert d['sha256']==digest(f) and m['view']==int(f.stem) and m['seconds']==d['seconds'],f
        assert d['file'] in page,f
        assert cv2.imread(str(f)).shape==(1152,2048,3),f
        if 'source_sha256' in m:
            assert m['source_sha256']==digest(root/'frames'/m['source']/f.name),f
            assert m['depth_passes']==8
            totals['generated']+=1
        else:
            for suffix in ['depth','object','material']:
                mask=f.parent/f"{suffix}{m['view']}.png"
                assert cv2.imread(str(mask),0).shape==(1152,2048),mask
            totals['rendered']+=1
    for doc in root.glob('*.md'):
        for ref in re.findall(r'\]\(([^\s\)]+)\)',doc.read_text()):
            if not ref.startswith(('https://','http://','#')):assert (doc.parent/ref).exists(),(doc.name,ref)
    for sheet in (root/'proof').glob('*.jpg'):
        assert cv2.imread(str(sheet)) is not None,sheet
    print(dict(totals),'all local links and source hashes verified')
if __name__=='__main__':check()
