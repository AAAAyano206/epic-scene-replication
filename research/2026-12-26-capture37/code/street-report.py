"""Report every view, including regressions. Reference images appear only as labelled thumbnails."""
from boards import *
u=Path(sys.argv[1]);rev=sys.argv[2];log=BASE/'log'/rev
sub=BASE/'frames'/rev;studies=['start','round','aniso','pose','wide']
if rev=='r40': studies='same ground same-long long lane-wide lane-same lane-ground lane-same-long lane-long'.split()
if rev=='r42': studies=['sky','clear','lane-sky','lane-clear']
for split in (['arc']if rev=='r39' else ['arc','lane']):
    rawcopy(u/split/'poses.json',log/(split+'-poses.json'))
    if rev=='r40':
        g=np.load(u/split/'ground.npz')
        write(log/(split+'-ground.json'),json.loads(g['diagnostics_json'].item()))
def each(z):
    src='round' if z=='start'else z
    path=u/'out'/('gs-'+src)
    fit=json.loads((path/'fit.json').read_text())
    score=json.loads((u/'eval'/z/'report.json').read_text())
    assert set(fit['test']).isdisjoint(fit['train'])
    assert fit['test']==[int(v['stem'])for v in score['views']]==[2,8,14,20,26,32]
    assert score['identical_views']==0
    rc,wall,card=map(int,(u/'log'/('gs-'+src+'.rc')).read_text().split())
    assert rc==0
    for k in fit['test']:
        n=f'{k:02}.png'
        rawcopy(path/('before'if z=='start'else 'pred')/n,sub/z/n)
    write(log/(z+'-score.json'),score)
    if z!='start':write(log/(z+'-fit.json'),fit)
    return dict(variant=z,before_training=z=='start',node='A' if src in ('ground','sky')else 'B',card=card,
                wall_s=wall,job='gs-'+src,rc=rc,summary=score['summary'],gaussians=fit['gaussians'],steps=0 if z=='start'else fit['steps'])
table=[each(z) for z in studies]
write(BASE/'log'/(rev+'.json'),table)
def gallery(name,split,items,names,heading):
    rows=[];captions=[]
    for i in [2,8,14,20,26,32]:
        row=[];labels=[];n=f'{i:02}.png'
        for v in items:
            if v=='ref':
                src=u/split/'test'/n
                ix=(378 if split=='arc' else 6)+i*2
                note=f'Left camera    /    #{ix:03d}'
            else:
                src=BASE/'frames'/('r39' if v in ['start','round','aniso','pose','wide'] else ('r42' if v.endswith(('sky','clear')) else 'r40'))/v/n
                metrics=json.loads((u/'eval'/v/'report.json').read_text())['views'][(i-2)//6]['metrics']
                note=f"{metrics['full']['psnr_db']:.2f} dB    /    lower third  {metrics['bottom_third']['psnr_db']:.2f} dB"
            row.append(src);labels.append(note)
        rows.append(row);captions.append(labels)
    sheet(BASE/'proof'/(name+'.jpg'),heading,'Malaga Urban Dataset 04   /   held-out RGB   /   30 training views   /   6 interpolated views',rows,names,captions,400,300)
if rev=='r39':
    gallery('r39','arc',['ref','start','wide'],['Real photograph','Initial stereo points','3DGS    /   205k    /    1,800 steps'],'P1    /    R39      STREET RECONSTRUCTION')
elif rev=='r42':
    for prefix,dataset,suffix in [('','arc','bend'),('lane-','lane','lane')]:
        gallery('sky-'+suffix,dataset,['ref']+[prefix+tag for tag in ['long','sky','clear']],
                ['Real photograph','R40    /    Road prior','R42    /    Directional sky','R42    /    Extra opacity penalty'],
                'P1    /    R42      SEPARATING SKY AND STREET     /     '+suffix.upper())
else:
    gallery('r40','arc',['ref','same','ground','long'],['Real photograph','Equal count, no road prior','Road prior   /   1,800 steps','Road prior    /   5,000 steps'],'P1    /    R40      GROUND CONSTRAINTS     /     BEND')
    gallery('lane','lane',['ref','lane-same','lane-ground','lane-long'],['Real photograph','Equal count, no road prior','Road prior   /   1,800 steps','Road prior    /   5,000 steps'],'P1    /    R40      TRANSFER     /     SECOND SEGMENT')
inventory()
