"""Check H3 control traces, source files and playback. No judgement of mass from image speed."""
from pathlib import Path
import hashlib, json, importlib.util
import numpy as np
D=Path(__file__).resolve().parents[1]
E=D/'evidence'
S=D.parent/'2026-12-22-stanchion'
F=D.parent/'2026-12-22-foundry'
K=D.parent/'2026-12-22-keelson'
old=S/'retake/outputs/coupled.mp4'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(n):return json.loads((E/n).read_text())
def write(n,z):(E/n).write_text(json.dumps(z,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def check():
    src={a:b for b,a in (line.split() for line in (E/'inputs.txt').read_text().splitlines())}
    paths={'clips/hero.png':K/'inputs/hero.png','clips/end.png':E/'exit.png',
           'clips/glide.mp4':D/'outputs/guide.mp4','prompts/timing.txt':D/'programs/glide.txt',
           'clips/glide.py':S/'retake/operator.py','worker/guidance.py':F/'g8/guidance.py',
           'worker/intervention.py':S/'programs/intervention.py'}
    for name in ['material.py','constraint.py']:paths['worker/'+name]=S/'retake'/name
    for suffix in ['.npz','.attn.npz','.material.npz']:paths['clips/glide'+suffix]=E/('glide'+suffix)
    for k,p in paths.items():assert sha(p)==src[k],k
    assert set(src)-set(paths)=={'clips/glide.rgb'} # temporary worker buffer
    st=[json.loads(line) for line in (E/'glide.ndjson').read_text().splitlines()]
    def events(kind):return [r for r in st if r['event']==kind]
    assert events('frames')[0]['sha256']==src['clips/glide.mp4']
    assert events('encoded')[0]['map_sha256']==src['clips/glide.npz']
    assert [i['step'] for i in events('guide')]==list(range(14))
    edits=events('value_edit')
    assert len(edits)==33 and {(j['layer'],j['step']) for j in edits}=={(x,k) for x in [12,24,36] for k in range(2,13)}
    assert all(j['qk_unchanged'] and j['state']==src['clips/glide.attn.npz'] and
        j['program']==src['clips/glide.py'] and j['interface']==src['worker/intervention.py'] and
        j['changed']==190 and j['maximum_relative']<1 for j in edits)
    bound=events('material_bound')[0]
    assert bound['state']==src['clips/glide.material.npz'] and bound['program']==src['worker/material.py']
    mat=events('material_step')
    assert [i['step'] for i in mat]==list(range(3,13))
    assert all((i['cells'],i['door'])==(760,180) and i['rms']>0 for i in mat)
    assert read('glide-settings.json')['seed']==9652259
    stream=(E/'glide-stream.txt').read_text().splitlines()
    assert stream[-1]=='331333632'
    for line in stream[:-1]:
        h,p=line.split()
        assert sha(D/p)==h
    for l,p in [('old',old),('guide',D/'outputs/guide.mp4'),('glide',D/'outputs/glide.mp4')]:
        assert sha(p)==read('travel-'+l+'.json')['media']['sha256']
    spec=importlib.util.spec_from_file_location('surface',F/'g12/old-surface.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    a=np.load(m.PANELS)
    j=a['names'].tolist().index('old_damage_door')
    surf=m.assess(D/'outputs/glide.mp4',a['xy'][:,j],a['confidence'][:,j])
    write('glide-surface.json',surf)
    files=[old,K/'physics/hold.csv',F/'g10/programs/gates.npz',S/'retake/evidence/coupled.attn.npz',m.PANELS,*paths.values(),*sorted((D/'programs').glob('*.py'))]
    write('audit.json',dict(guide_steps=14,attention_edits=len(edits),material_steps=len(mat),
        old_damage=surf['decision'],usable_pairs=surf['usable_comparisons'],permit_expansion=False,
        source_hashes={str(p.relative_to(D.parent.parent)):sha(p) for p in files}))
    print('trace verified',surf['decision'],surf['usable_comparisons'])
if __name__=='__main__':check()
