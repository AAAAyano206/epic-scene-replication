"""Reconcile submissions and distinct content across every generated shot. No quality decisions."""
from pathlib import Path
import json, hashlib

D = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_text())


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def audit():
    caps = {'g1': 12, 'g2': 11, 'g3': 12}
    failed = read(D/'g1/evidence/technical-failures.json')
    ids = {r['job'] for r in failed}
    assert len(ids) == len(failed) and all(not r['video'] for r in failed)
    outputs, takes, stages = {}, {}, {}
    for stage in ('g1', 'g2', 'g2x', 'g3'):
        base = D/stage
        jobs = read(base/'evidence/jobs.json')
        media = read(base/'evidence/media.json')
        for key, row in jobs.items():
            assert row['job'] not in ids and row['steps'] == 14
            ids.add(row['job'])
            for kind, bucket, frames in [('outputs', outputs, 96), ('takes', takes, 107)]:
                path = f'{kind}/{key}.mp4'
                sha = digest(base/path)
                assert media[path]['sha256'] == sha and int(media[path]['nb_frames']) == frames
                if kind == 'outputs':
                    assert row['output'] == sha
                bucket.setdefault(sha, []).append(stage + '/' + key)
        stages[stage] = dict(completed=len(jobs), elapsed_sum=sum(j['elapsed'] for j in jobs.values()),
                             nonzero_client_exit=sum(j['client_exit'] != 0 for j in jobs.values()),
                             distinct_outputs=len({j['output'] for j in jobs.values()}))
    used = {s: stages[s]['completed'] for s in caps}
    used['g1'] += len(failed)
    used['g2'] += stages['g2x']['completed']
    assert all(used[s] <= caps[s] for s in caps) and sum(used.values()) == len(ids)
    return dict(caps=caps, submitted=used, stages=stages, failures=len(failed), completed=len(ids)-len(failed),
                successful_job_seconds=sum(x['elapsed_sum'] for x in stages.values()),
                distinct_107_frame_files=len(takes), distinct_96_frame_files=len(outputs),
                matching_takes=[v for v in takes.values() if len(v)>1],
                matching_outputs=[v for v in outputs.values() if len(v)>1])


if __name__ == '__main__':
    data = audit()
    (D/'budget.json').write_text(json.dumps(data, indent=2)+'\n')
    print(json.dumps(data))
