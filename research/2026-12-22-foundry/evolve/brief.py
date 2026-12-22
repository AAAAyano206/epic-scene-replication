"""Derive a research question and observable failure criteria from a frozen result."""
from pathlib import Path
import json,sys,hashlib
def brief(src,dest):
    a=json.loads(src.read_text())
    issues=[]
    for problem in a['ranked_problems']:
        details=problem['metrics']
        issues.append(dict(code=problem['code'],frame_window=problem['frame_window'],
                          lost_coverage=details['coverage']<1 if 'coverage' in details else None,
                          priority=problem['severity'],evidence_frames=details.get('worst_frames',[]),
                          object=problem['object']))
    payload={'diagnosis_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
             'media_sha256':a['media']['sha256'],'issues':issues,
             'query':'video diffusion 3D trajectories occlusion '+ ' '.join(x['object'] for x in issues[:2]),
             'limits':['do not change judge, test frames, exposure or seed','reject loss of tracking','no post-processing of the video']}
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':brief(Path(sys.argv[1]),Path(sys.argv[2]))
