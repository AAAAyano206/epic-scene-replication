"""Audit the actual negative, rejecting stale source frames even when the dimensions match."""
from wetprint import source,T,D,np,cv,json,hashlib
from pathlib import Path
rows=[]
for i in range(6120,7680):
    meta=json.loads((T/f'finish/{i}.json').read_text())
    assert meta['frame']==i and meta['near_leaks']==0
    assert hashlib.sha256((source(i)/f'{i}.jpg').read_bytes()).hexdigest()==meta['raw_hash'],i
    assert (source(i)/'depth'/f'z{i}.png').is_file()
    rows.append(meta)
def stat(a):
    return {k:round(float(v),6) for k,v in zip(['min','median','mean','max'],[np.min(a),np.median(a),np.mean(a),np.max(a)])}
summary=dict(samples=len(rows),thresholds={'measured':.015,'synthetic':.035},
    measured_fraction=stat([r['nonzero']/790272 for r in rows]),measured_mean_alpha=stat([r['visible_area']for r in rows]),
    synthetic_fraction=stat([r['survey_pixels']/790272 for r in rows]),synthetic_mean_alpha=stat([r['survey_weight'] for r in rows]),
    near_leaks=sum(r['near_leaks']for r in rows),
    frames_without_measured=sum(r['nonzero']==0 for r in rows),frames_without_synthetic=sum(r['survey_pixels']==0 for r in rows))
print(summary)
(D/'evidence/visibility.json').write_text(json.dumps(summary,indent=2)+'\n')
(D/'evidence/negative.json').write_text(json.dumps(rows)+'\n')
