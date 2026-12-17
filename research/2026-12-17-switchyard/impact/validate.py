#!/usr/bin/env python3
"""Validate the secondary street-destruction replay cache."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


HERE=Path(__file__).resolve().parent


def validate(directory:Path,state_path:Path)->dict[str,object]:
    parts=json.loads((directory/'parts.json').read_text())
    events=json.loads((directory/'events.json').read_text())
    source=json.loads((directory/'source.json').read_text())
    pack=np.load(directory/'debris.npz',allow_pickle=False)
    failures=[];groups=[];total_parts=0;displaced=0
    for name,meta in parts.items():
        path=np.asarray(pack[name])
        items=meta['items'];total_parts+=len(items);displaced+=int(meta['displaced'])
        if path.shape!=(int(meta['end'])-int(meta['start'])+1,len(items),7):
            failures.append(f'{name}: shape {path.shape}')
        if not np.isfinite(path).all():failures.append(f'{name}: non-finite')
        quaternion=np.linalg.norm(path[...,3:],axis=2)
        if np.max(np.abs(quaternion-1.0))>.003:failures.append(f'{name}: quaternion norm')
        if np.min(path[...,2])<-.08:failures.append(f'{name}: below ground')
        groups.append({'name':name,'parts':len(items),'displaced':int(meta['displaced']),
            'peak_m_s':float(meta['peak_m_s']),'events':sum(e['name']==name for e in events)})
    pack.close()
    required={'t','end','name','material','point','count','bay','impulse'}
    for index,event in enumerate(events):
        missing=required-set(event)
        if missing:failures.append(f'event {index}: missing {sorted(missing)}')
        if event.get('count',0)<1 or event.get('impulse',-1)<0:failures.append(f'event {index}: invalid values')
    digest=hashlib.sha256(state_path.read_bytes()).hexdigest()
    if source.get('sha256')!=digest:failures.append('state sha256 mismatch')
    return {'status':'pass' if not failures else 'fail','state_sha256':digest,
        'groups':groups,'parts':total_parts,'displaced_parts':displaced,
        'event_count':len(events),'materials':sorted({e.get('material','') for e in events}),
        'failures':failures}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--directory',type=Path,default=HERE)
    parser.add_argument('--state',type=Path,default=HERE.parent/'physics'/'state.npz')
    parser.add_argument('--output',type=Path,default=HERE/'validation.json')
    args=parser.parse_args();result=validate(args.directory,args.state)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(result['status']!='pass')
