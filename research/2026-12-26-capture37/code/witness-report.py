"""Paired evaluation of independent fitting and frozen witness lights."""
from boards import *
u=Path(sys.argv[1]);log=BASE/'log'/'r41'
all_runs=[]
for seed in [73,109]:
    stamp=str(seed);records=[];rows=[];labels=[]
    c=u/('c'+stamp+'.npz');cal=np.load(c)
    for m in [ORDER[4]]+ORDER[:4]:
        for tag in (['s']if m==ORDER[4] else ['s','w']):
            key=tag+stamp+'-'+m
            src=u/'out'/key;dst=log/(key+'.json')
            rawcopy(src/'metrics.json',dst)
            q=json.loads(dst.read_text())
            rc,sec,gpu=map(int,(u/'log'/(key+'.rc')).read_text().split());assert rc==0
            node='A' if seed==109 and (m==ORDER[2] or (tag=='s' and m==ORDER[1])) else 'B'
            all_runs.append(dict(name=key,rc=rc,wall_s=sec,node=node,gpu=gpu,
                val_rmse=q['errors']['primary_neural_corrected']['validation']['rmse'],
                light_error=q['illumination']['error_against_truth']['relative_rmse_after_common_scale']))
            if m==ORDER[4]:continue
            out=BASE/'frames'/'r41'/stamp/m/(tag+'.png')
            rawcopy(u/'relight'/stamp/m/(tag+'.png'),out)
            if tag=='s':
                b=np.load(src/'pred.npz');prev=out
            else:
                a=np.load(src/'pred.npz')
                assert np.array_equal(a['val_idx'],b['val_idx']) and np.array_equal(a['rgb_observed'],b['rgb_observed'])
                assert np.allclose(a['recovered_intensity'],cal['recovered_intensity'],atol=2e-6)
                assert q['reference_object_fixed_light_witness']['reference_file_sha256']==hashlib.sha256(c.read_bytes()).hexdigest()
                rows.append([BASE/'frames'/'calibrated'/m/'measured.png',prev,out])
                labels.append([m.replace('-',' ').title()]+['RGB RMSE %.5f'%r['val_rmse']for r in all_runs[-2:]])
    sheet(BASE/'proof'/('witness-'+stamp+'.jpg'),'P1    /    R41      REFERENCE LIGHTING    /    '+stamp,
          'Same exposure within a row   /   New three-light render   /   RMSE from held-out observations',
          rows,['Measured table','Independent light fit','Fixed witness light'],labels,296,296)
write(BASE/'log'/'r41.json',all_runs)
inventory()
