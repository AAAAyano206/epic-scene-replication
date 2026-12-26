"""Reconcile public file metadata with a ZIP central directory without running any asset code."""
import hashlib,json,re,sys,zipfile
from pathlib import Path
from html import unescape
def audit(raw):
    results={}
    for name,i in [('smart',0),('bmw',1)]:
        html=(raw/f'{i}.html').read_text()
        title=unescape(re.search('<title>(.*?)</title>',html).group(1)).split(' - Google Drive')[0]
        sizes=re.findall(r'"(\d{8,10})"',html)
        assert len(sizes)==1
        results[name]=dict(public_file=title,advertised_bytes=int(sizes[0]))
    tail=raw/'smart.zip'
    with zipfile.ZipFile(tail) as archive:
        files=[dict(name=i.filename,bytes=i.file_size,crc32=f'{i.CRC:08x}') for i in archive.infolist() if not i.is_dir()]
    assert [Path(e['name']).suffix.lower() for e in files]==['.txt','.stl'], 'reassess updated package'
    results['smart'].update(inspection='end-of-archive central directory only',bytes_read=tail.stat().st_size,
         tail_sha256=hashlib.sha256(tail.read_bytes()).hexdigest(),members=files,
         status='no separate photos/calibration in archive, interior and underside geometry unverified')
    results['bmw'].update(inspection='public metadata only',status='no matched capture set substantiated')
    return results
if __name__=='__main__': print(json.dumps(audit(Path(sys.argv[1])),indent=2))
