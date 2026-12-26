"""Recheck the published experiment without Blender or private files."""
from pathlib import Path
from collections import Counter
import json,hashlib,re
import cv2,numpy as np
root=Path(__file__).resolve().parents[1]
def read(name):return json.loads((root/name).read_text())
def group(n):return read('log/'+n+'.json')
def main():
    gallery=dict(q.split() for q in (root/'log/gallery.txt').read_text().splitlines())
    media=read('inventory.json');seen=set()
    expected=set()
    for slug in gallery.values():
        expected.update('frames/'+slug+'/%02d.png'%i for i in range(1,7))
        expected.add('proof/'+slug+'.jpg')
        logs=group(slug)
        assert sorted(v[0] for log in logs for v in log['seconds'])==list(range(1,7)),slug
        assert all(log['seed']==510 and '5090' in log['device'] for log in logs)
        assert ("'"+slug+"':") in (root/'review.html').read_text(),slug
    for item in media:
        p=root/item['path'];b=p.read_bytes()
        assert item['path'] not in seen
        seen.add(item['path'])
        assert hashlib.sha256(b).hexdigest()==item['sha256'],p
        img=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR)
        assert img.shape[:2]==(item['height'],item['width']) and img.std()>5,p
    assert seen==expected,(seen^expected)
    for link in re.findall(r'\]\(([^)]+)\)',(root/'README.md').read_text()):
        if not link.startswith(('http','#')):assert (root/link.split('#')[0]).exists(),link
    def wheels(slug):return {w['id']:w for w in group(slug)[0]['wheels']}
    load=wheels('r53');free=wheels('r53-free')
    delta={}
    for i,rec in load.items():
        assert rec['max_ground_penetration_m']==0 and abs(rec['force_residual_n'])<1.2
        assert rec['measured_contact_points_crown']==rec['points_on_road']>0
        assert rec['measured_contact_bins_occupied']>=10
        delta[i]=round(1000*(free[i]['loaded_center_height_m']-rec['loaded_center_height_m']),4)
    checked=[]
    for slug in gallery.values():
        if slug=='r53' or slug=='r53-macro' or int(slug[1:3])>=54:
            assert wheels(slug)==load,slug
            checked.append(slug)
    jobs=read('log/jobs.json')
    print('groups',len(gallery),'images',len(media),'wheel state matches',len(checked))
    print('free_to_load_mm',delta)
    print('success/exit',Counter((j['server'],j['exit'])for j in jobs.values()))
    print('sum of parallel job intervals',sum(j['wall_seconds']for j in jobs.values()))
    print('unique PNG content',len({i['sha256'] for i in media if i['path'].endswith('.png')}))
if __name__=='__main__':main()
