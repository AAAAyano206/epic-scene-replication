"""Time-synchronous picture comparisons. First and second runs keep separate manifests."""
import sys,json,hashlib,subprocess as sp,os
from pathlib import Path
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
from support import C,D
from measure import module
cv.setNumThreads(1)
O=D/'outputs'
E=D/'evidence'
prev=module(C/'programs/screen.py')
prev.O=O
def header(w,label,color):
    a=Image.new('RGB',(w,46),'#10161e')
    pen=ImageDraw.Draw(a)
    font=ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),22)
    pen.rectangle((17,13,22,33),fill=color)
    pen.text((36,23),label,font=font,fill='#eef4f6',anchor='lm')
    return np.asarray(a)[:,:,::-1].copy()
def output(path,size):
    return sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',size,'-r','24','-i','-','-c:v','libx264','-crf','14','-threads','3','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=sp.PIPE)
def compare(title,names):
    tags={'coast':'COAST    /    上一版','base':'A    /    分离金库、旧伤与接触火星','load':'B    /    加入受力压溃与回弹',
          'panel':'C    /    车门局部透视重建','lock':'D    /    车门局部透视与特征保持',
          'heat':'E    /    摩擦亮斑与金库投影','fold':'F    /    叠加车顶局部弯折',
          'skin':'G    /    重绘后恢复旧伤','fleck':'H    /    恢复旧伤与摩擦颗粒'}
    paths=[C/'outputs/glide.mp4' if n=='coast' else O/(n+'.mp4') for n in names]
    caps=[cv.VideoCapture(str(p)) for p in paths]
    assert all(c.get(7)==96 for c in caps)
    labels=[header(1008,tags[n],col) for n,col in zip(names,['#9cadbf','#ecb460','#3fdfbd'])]
    p=output(O/(title+'.mp4'),'1008x1542')
    q=output(O/(title+'-detail.mp4'),'1024x1290')
    for i in range(96):
        rows=[];details=[]
        for v,bar in zip(caps,labels):
            ok,f=v.read();assert ok
            label=bar.copy()
            cv.putText(label,f'F{i:02d}    {i/24:.3f} s',(812,31),0,.64,(176,202,212),1,cv.LINE_AA)
            rows.extend([label,cv.resize(f,(1008,468),interpolation=cv.INTER_AREA)])
            # Fixed camera crops over each declared study window. Never alter the master.
            if i<39:crop=f[84:404,462:974]
            else:crop=f[176:560,208:1232]
            details.extend([cv.copyMakeBorder(label,0,0,8,8,cv.BORDER_REPLICATE),cv.resize(crop,(1024,384)) if i>=39 else cv.resize(crop[50:242],(1024,384))])
        comp=np.vstack(rows)
        p.stdin.write(comp.tobytes());q.stdin.write(np.vstack(details).tobytes())
        if i in [36,41,50,74,95]:cv.imwrite(str(E/(title+f'-{i}.jpg')),comp)
    for v in caps:v.release()
    for pipe in [p,q]:pipe.stdin.close();assert pipe.wait()==0
def verify(n):
    path=lambda a:D/'evidence'/(n+a)
    lines=[json.loads(t) for t in path('.ndjson').read_text().splitlines()]
    def events(k):return [r for r in lines if r['event']==k]
    src={a:b for b,a in (line.split() for line in path('-inputs.txt').read_text().splitlines())}
    source={'clips/'+n+'.mp4':O/(n+'-guide.mp4'),'prompts/timing.txt':D/'programs/shot.txt','clips/end.png':path('-end.png'),
            'clips/hero.png':D.parent/'2026-12-22-keelson/inputs/hero.png','clips/'+n+'.py':D.parent/'2026-12-22-stanchion/retake/operator.py'}
    for ext in ['.npz','.attn.npz','.material.npz']:source['clips/'+n+ext]=path(ext)
    for key,p in source.items():assert prev.sha(p)==src[key],key
    assert events('frames')[0]['sha256']==prev.sha(O/(n+'-guide.mp4'))
    assert events('encoded')[0]['map_sha256']==prev.sha(path('.npz'))
    assert [r['step'] for r in events('guide')]==list(range(14))
    edits=events('value_edit');mat=events('material_step')
    assert len(edits)==33 and {(r['step'],r['layer']) for r in edits}=={(j,k) for j in range(2,13) for k in (12,24,36)}
    assert all(r['changed']>0 and r['qk_unchanged'] and r['state']==src['clips/'+n+'.attn.npz'] and r['program']==src['clips/'+n+'.py'] and r['interface']==src['worker/intervention.py'] for r in edits)
    assert [r['step'] for r in mat]==list(range(3,13)) and all(r['cells']==760 and r['door']==180 and r['rms']>0 for r in mat)
    assert events('material_bound')[0]['state']==prev.sha(path('.material.npz'))
    assert json.loads(path('-settings.json').read_text())['seed']==9652259
    t=path('-stream.txt').read_text().splitlines();assert t[-1]=='331333632'
    for line in t[:-1]:
        h,f=line.split();assert h==prev.sha(D/f)
    a,b=map(int,path('.txt').read_text().splitlines()[0].split())
    return dict(seconds=b-a,steps=14,edits=len(edits),material_steps=len(mat),old_damage=json.loads(path('-surface.json').read_text())['decision'])
if __name__=='__main__':
    title=sys.argv[1]
    names={'comparison':['coast','base','load'],'retake':['load','panel','lock'],'ground':['panel','heat','fold'],'finish':['fold','skin','fleck']}[title]
    compare(title,names)
    target=[*names[1:],title,title+'-detail']
    for n in target:prev.slow(n)
    records={n:verify(n) for n in names[1:]} if title!='finish' else {'fold':verify('fold'),'post_only':names[1:]}
    media={str(p.relative_to(D)):prev.inspect(p) for p in sorted(D.rglob('*.mp4'))}
    for n in target:assert media['outputs/'+n+'.mp4']['decoded']==media['outputs/'+n+'-slow.mp4']['decoded']
    audit=dict(permit_expansion=False,jobs=records,media=media,hashes={str(p.relative_to(D.parent)):prev.sha(p) for p in [C/'outputs/glide.mp4',C/'evidence/camera.csv',D.parent/'2026-12-22-keelson/physics/hold.csv',*sorted((D/'programs').glob('*.py'))]})
    (E/(title+'-audit.json')).write_text(json.dumps(audit,indent=1)+'\n')
    print('verified',len(media),records)
