"""Measure leakage on the scene, windows and the exterior separately."""
from sets import *
def get(f):return cv2.imread(str(f)).astype('float32')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
report=[]
for j in (1,2,3,4,6):
    base=r/f'cabin{j}/sample/0{j}.png'
    recorded=r/f'sealed{j}/record/0{j}.png'
    case=r/f'sealed{j}/sample/0{j}.png'
    first=r/f'rays{j}/sample/0{j}.png'
    vehicle=cv2.resize(get(p/f'maps/id{j}.png').max(2),(2048,1152),interpolation=cv2.INTER_NEAREST)>0
    scene=cv2.dilate(vehicle.astype('uint8'),np.ones((53,53),'uint8'))==0
    x0,x1,bottom={1:(337,688,342),2:(259,698,350),3:(390,634,341),4:(305,502,351),6:(389,635,341)}[j]
    y,x=np.ogrid[:1152,:2048]
    glass=cv2.resize(get(p/f'maps/id{j}.png')[:,:,1],(2048,1152),interpolation=cv2.INTER_NEAREST)==219
    win=glass&(x>=2*x0)&(x<=2*x1)&(y<bottom*2)
    shell=vehicle&(cv2.dilate(win.astype('uint8'),np.ones((41,41),'uint8'))==0)
    diff=[np.abs(get(first)-get(base)),np.abs(get(case)-get(recorded))]
    row=dict(view=j,baseline_reproduced=sha(base)==sha(recorded),before_after={k:[round(float(m[v].mean()),5) for m in diff] for k,v in dict(scene=scene,body=shell,glass=win).items()})
    report.append(row);print(row)
(p/'results/leakage.json').write_text(json.dumps(report,indent=2)+'\n')
a=assemble('candidate',[r/(('sealed' if j!=5 else 'cabin')+str(j))/f'sample/0{j}.png' for j in range(1,7)])
panel('candidate-cabin.jpg',[[g[506:753,x:x+682] for g in (im(f'cabin{j}',j),a[j-1])] for j,x in [(1,679),(2,720),(3,666),(6,747)]])
panel('outside.jpg',[[g[100:530,600:1332] for g in (im(f'cabin{j}',j),im(f'rays{j}',j),a[j-1])] for j in (1,6)])
