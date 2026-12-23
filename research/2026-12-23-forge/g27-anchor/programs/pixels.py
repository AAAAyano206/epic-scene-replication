"""Read uncompressed model RGB in the temporary worker; publish only time-resolved checksums/errors."""
from pathlib import Path
import sys,re,json,hashlib
def scan(name,ref=None):
    def source(s):
        assert re.fullmatch(r'(anchor|guard|neutral|tyre)-[0-5]',s)
        raw=Path(Path('ramdir').read_text().strip())/(re.search('[a-f0-9-]{36}',Path('logs',s+'.receipt').read_text())[0]+'.raw')
        assert raw.stat().st_size==107*768*1344*3
        return raw.open('rb')
    rows=[];n=768*1344*3
    with source(name) as f:
        baseline=source(ref) if ref else None
        for i in range(96):
            raw=f.read(n)
            cropped=raw[72*1344*3:-72*1344*3]
            digest=hashlib.sha256(cropped).hexdigest()
            rows.append(digest)
        if baseline:
            same=[x==hashlib.sha256(baseline.read(n)[72*1344*3:-72*1344*3]).hexdigest()for x in rows]
            baseline.close()
        else:same=[True]*96
    return dict(name=name,parent=ref,sha256=rows,equal=same,
      first_different=next((i for i,b in enumerate(same) if not b),None),
      matched_roll_frames=sum(same[31:39]),matched_prefix_frames=sum(same[:39]))
if __name__=='__main__':
    family=sys.argv[1]
    print(json.dumps([scan(f'{family}-{i}',None if family=='anchor' else f'anchor-{i}')for i in range(3 if family in ("tyre","neutral") else 0,6)],indent=1))
