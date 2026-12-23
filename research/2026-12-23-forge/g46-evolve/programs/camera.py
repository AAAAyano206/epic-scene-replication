"""Audit two photographic variants, paired by seed. Never select with these diagnostic runs."""
from pathlib import Path
import sys,json,hashlib,statistics
J=Path(__file__).resolve().parents[1]
D=J.parent
G=D/'g43-motion'
sys.path[:0]=[str(G/'programs'),str(D/'comparison')]
import anchors as a,transfer as tr,panel
import cv2 as cv,numpy as np
def audit(tag,cache):
    asset=np.load(D/'g37-asset/evidence/asset-buffer.npz')['mask']
    impact=np.load(D/'evidence/pulse.npz')['contact']
    mask=asset[31:39,147:475,690:1106]>0
    ref=tr.band(tr.stack(D/'g37-asset/outputs/asset.mp4'))-tr.band(tr.stack(D/'g33-parent/outputs/chassis.mp4'))
    report=[]
    for i in range(3,6):
        name=f'{tag}-{i}'
        p=G/f'outputs/parent-{i}.mp4'
        v=J/f'outputs/{name}.mp4'
        receipt=(J/f'evidence/{name}-recovery.txt').read_text().splitlines()
        logs=[json.loads(x)for x in (J/f'evidence/{name}.ndjson').read_text().splitlines()]
        check=[x for x in logs if x['event']=='camera']
        assert len(check)==14 and check[-1]['pixels']>0
        assert next(x['base']for x in logs if x['event']=='fields')==hashlib.sha256((D/'g44-surface/outputs/surface.mp4').read_bytes()).hexdigest()
        proj=tr.measure(tr.band(tr.stack(v))-tr.band(tr.stack(p)),ref,mask)
        caps=[cv.VideoCapture(str(f))for f in [p,v]]
        roi=[]; sheets=[]
        for t in range(96):
            frames=[c.read()[1]for c in caps]
            if t in (0,15,26,34,42,48,56,78,95):sheets.append(cv.resize(frames[1],(504,234),interpolation=cv.INTER_AREA))
            if t<22:continue
            masks,parts=a.supports(cache,t,asset,impact)
            roi.append(dict(t=t,values=a.match(*(cv.cvtColor(im,cv.COLOR_BGR2GRAY)for im in frames),masks,parts)))
        for c in caps:c.release()
        assert cv.imwrite(str(J/f'outputs/{name}.jpg'),np.vstack([np.hstack(sheets[j:j+3])for j in [0,3,6]]))
        def region(k,start,end):
            z=[f['values'][k]for f in roi if start<=f['t']<end]
            records=[x['p95']for x in z if x.get('p95')is not None]
            coverage=sum(x['tracked']for x in z)/max(1,sum(x.get('points',0)for x in z))
            return dict(count=len(records),coverage=coverage,p95=a.q(records))
        report.append(dict(name=name,seed=9653171+i-3,seconds=int(receipt[3])-int(receipt[2]),exit=int(receipt[4].split()[1]),
            mechanical=proj,roll=region('shell',31,39),slide=region('shell',54,96),contact=region('contact',39,54),frames=roi))
    (J/f'evidence/{tag}-camera.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    return report
if __name__=='__main__':
    panel.O=J/'outputs'
    print('| 种子 | 路线 | 视频与慢放 | 结构投影 | 翻滚区追踪覆盖 | 滑行区追踪覆盖 | 任务秒数 |\n|---|---|---|---:|---:|---:|---:|')
    repair='--repair' in sys.argv
    label='repair' if repair else 'camera'
    for t in (['phase','wash'] if repair else ['street','open']):
        for r in audit(t,Path(sys.argv[1])):
            n=r['name']
            print(f"| {r['seed']} | {t} | [原速](outputs/{n}.mp4) / [慢放](outputs/{n}-slow.mp4) / [九帧](outputs/{n}.jpg) | {r['mechanical']['projection']:.4f} | {r['roll']['coverage']:.1%} | {r['slide']['coverage']:.1%} | {r['seconds']} |")
    print()
    for i in range(3,6):
        items=[(D/f'g42-evolve/outputs/direct-{i}.mp4','G42 C'),(D/f'g44-surface/outputs/finish-{i}.mp4','G44 H3'),
               (panel.O/f'street-{i}.mp4','STREET / GUARDED'),(panel.O/f'open-{i}.mp4','OPEN / STRESS TEST')]
        if repair:
            items=[items[0],items[-1],(panel.O/f'phase-{i}.mp4','PHASE / RELEASE 0.14'),(panel.O/f'wash-{i}.mp4','WASH / RELEASE 0.76')]
        panel.panel(label+'-'+str(i-3),items)
        print(f'[第 {i-2} 组四屏](outputs/{label}-{i-3}.mp4) · [慢放](outputs/{label}-{i-3}-slow.mp4)\n')
