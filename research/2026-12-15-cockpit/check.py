"""Prepare evidence, then admit only the same visually reviewed frames to the new master."""
from functools import lru_cache
import hashlib, json,sys
from axes import revised, changes
from examine import base, original, repo, panel, moments
from receive import digest, info
from faces import study
from assemble import validate

# The full-windshield inputs are checked against a separate seat map. A profile
# or an exterior without a complete cabin has its own review notes.
required={54:'red',56:'red',84:'gray',86:'gray',35:'yellow'}
vehicle={**required,65:'yellow',73:'yellow',76:'yellow',75:'blue'}
banned={original[i-1]['source'] for i in required}
def fingerprint(row):
    return hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
def candidates():
    selected=json.loads((base/'selection.json').read_text())
    result=revised()
    for item in selected:
        i=item['shot'];name=item['take']
        assert name.rsplit('-',1)[0]==vehicle[i]
        raw=base/'outputs/takes'/f'{name}.mp4'
        meta=json.loads((base/'logs'/f'{name}.json').read_text())
        assert meta['state']=='success' and digest(raw)==meta['sha256']
        assert digest(base/'outputs/frames'/f'{name}.png')==meta['image_sha256']
        row=result[i-1]
        row.update(take=name,source=str(raw.relative_to(repo)),kind='pickup',first=item['first'],
                   width=item['width'],left=item['left'],top=item['top'],flip=False,grade=item['grade'])
        assert row['first']>=0 and row['first']+row['frames']<=int(info(raw)[0]['nb_frames'])
        assert row['width']%64==row['left']%2==row['top']%2==0
    assert len({r['shot'] for r in selected})==len(selected)
    assert required.keys()<={r['shot'] for r in selected}
    return result
@lru_cache(maxsize=48)
def scan(row_json,source_hash):
    return study(json.loads(row_json))
def evidence(rows):
    changed=validate(original,rows)
    assert set(changed)==set(changes)|{i+1 for i,c in enumerate(rows) if c['kind']=='pickup'}
    seen=set()
    for i,c in enumerate(rows,1):
        assert c['source'] not in banned, f'problematic take still present at {i}'
        section={(c['source'],j) for j in range(c['first'],c['first']+c['frames'])}
        assert seen.isdisjoint(section),i
        seen|=section
    rec={}
    for i in changed:
        c=rows[i-1]
        test=dict(shot=i,take=c['take'],edit=fingerprint(c),source_sha256=digest(repo/c['source']),sample_frames=moments(c))
        if c['kind']=='pickup' or i in (17,32):test['face_hint']=scan(json.dumps(c,sort_keys=True), test['source_sha256'])
        rec[str(i)]=test
    return rec
def prepare(rows):
    rec=evidence(rows)
    (base/'logs'/'candidate.json').write_text(json.dumps(rec,indent=2)+'\n')
    panel(rows,[int(i) for i in rec if rows[int(i)-1]['kind']=='pickup'],base/'shots'/'pickups.jpg',416)
    for k,v in rec.items():
        if 'face_hint' in v: print(k,v['take'],v['face_hint']['flag'],v['face_hint']['median'])
    print('review key',fingerprint(rec))
def admit(rows,review):
    rec=evidence(rows)
    assert review['candidate_sha256']==fingerprint(rec),'Changed frames require review'
    assert review['results'].keys()==rec.keys()
    assert all(r['decision']=='keep' and r['evidence'].strip() for r in review['results'].values())
    for i in required:
        note=review['results'][str(i)]
        assert note['seat']=='right-of-console' and note['wheel']=='right-of-console'
        assert note['passenger']=='left-empty'
    return rows
def approved():
    rows=candidates()
    return admit(rows,json.loads((base/'review.json').read_text()))
if __name__=='__main__':
    if len(sys.argv)==1:prepare(candidates())
    elif sys.argv[1]=='approve':
        final=approved()
        (base/'approved.json').write_text(json.dumps(final,indent=2,ensure_ascii=False)+'\n')
        print('approved',len(final),'shots')
    else:raise SystemExit('Use check.py for inspection, check.py approve after visual review')
