"""Compare at equal exposure and report repeatability on the same directions."""
from boards import *
u=Path(sys.argv[1])
rows=[];labels=[];charts=[];report=[]
for m in ORDER:
    sub=BASE/'frames'/'calibrated'/m
    rows.append([sub/(k+'.png') for k in ('measured','raw','lobe')])
    metrics=[json.loads((BASE/'log'/r/(m+'.json')).read_text())['comparison']['model_val_rmse']for r in ('r37','r38')]
    labels.append([m.replace('-',' ').title()]+[f'val RMSE  {v:.5f}'for v in metrics])
    f=u/'out'/('verified-'+m)
    rawcopy(f/'metrics.json',BASE/'log'/'inverse'/(m+'.json'))
    q=json.loads((f/'metrics.json').read_text())
    s=q['illumination'];ratio=s['error_against_truth']['relative_rmse_after_common_scale']
    yhat=np.array(s['recovered_intensity_anchor_gauge'])*s['error_against_truth']['gauge_scale_to_truth']
    y=np.array(s['truth_intensity_anchor_gauge'])
    assert np.isclose(np.linalg.norm(yhat-y)/np.linalg.norm(y),ratio,rtol=1e-4)
    pred=np.load(f/'pred.npz');last=np.load(u/'out'/('inv-'+m)/'pred.npz')
    diff=float(abs(last['pred']-pred['pred']).max())
    assert np.array_equal(last['val_idx'],pred['val_idx'])
    neural,ggx=[q['errors'][k]['validation']['rmse']for k in ('primary_neural_corrected','ggx_only_ablation_refit')]
    timing=[list(map(int,(u/'log'/(tag+'-'+m+'.rc')).read_text().split())) for tag in ['inv','verified']]
    report.append(dict(material=m,node='A' if m==ORDER[-1] else 'B',jobs_rc_sec_gpu=timing,
                       repeat_max_abs=diff,light_relative_rmse=ratio,ggx=ggx,neural=neural))
    a=np.full((213,507,3),(37,32,29),np.uint8)
    label(a,14,25,m.replace('-',' ').title(),.56)
    for v in (0,.5,1,1.5):
        j=174-round(v*83)
        cv.line(a,(40,j),(490,j),(66,60,55));label(a,7,j+5,str(v),.38)
    for yy,color in [(y,(169,224,123)),(yhat,(82,153,255))]:
        xy=np.stack([np.arange(len(y))*23+44,174-yy*83],1).round().astype('i')
        assert xy[:,1].min()>25
        cv.polylines(a,[xy],False,color,1,cv.LINE_AA)
        for pt in xy:cv.circle(a,pt,2,color,-1,cv.LINE_AA)
    label(a,15,199,f'Light error  {ratio*100:.2f}%      GGX / Neural  {ggx:.4f} / {neural:.4f}',.44)
    charts.append(a)
write(BASE/'log'/'inverse.json',report)
sheet(BASE/'proof'/'equal.jpg','P1   /   R37 - R38      SPECULAR RESPONSE',
      'Same light and exposure within each row. Linear holdout RMSE below each fitted model.',
      rows,['Direct MERL table','R37    /   Original','R38    /   Radial features'],labels,298,298)
sheet(BASE/'proof'/'inverse.jpg','P1   /   R38      20 LIGHTS   x   6 MATERIALS',
      'Green: injected intensity     Orange: recovered, scale-aligned    /    Held-out RGB error below',
      [charts[i:i+2]for i in (0,2,4)],['01 - 03 - 05','02 - 04 - 06'],[['','']]*3,507,213)
inventory()
