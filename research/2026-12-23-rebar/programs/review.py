"""Visual dailies. Compare single continuous shots at equal presentation times."""
from pathlib import Path
import json,hashlib,sys,subprocess as sp
from PIL import Image,ImageFont,ImageDraw
import numpy as np,cv2 as cv
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];O=D/'outputs';E=D/'evidence'
FONT_CANDIDATES=(
    Path('/System/Library/Fonts/STHeiti Medium.ttc'),
    Path('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'),
    Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
)
def font(size):
    for path in FONT_CANDIDATES:
        if path.is_file():return ImageFont.truetype(str(path),size)
    return ImageFont.load_default(size=size)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(f):
    v=cv.VideoCapture(str(f));h=hashlib.sha256();fps=v.get(5);frames=int(v.get(7));last=None;diff=[]
    for i in range(frames):
        ok,pic=v.read();assert ok
        h.update(pic)
        if i:diff.append(float(cv.absdiff(pic,last).mean()))
        last=pic
    v.release()
    return dict(file=f.name,sha256=sha(f),decoded=h.hexdigest(),fps=fps,frames=frames,seconds=frames/fps,size=list(pic.shape[:2][::-1]),repeats=diff.count(0.),max_delta=max(diff))
def slow(n):
    f=O/(n+'.mp4');s=O/(n+'-slow.mp4')
    sp.run(['ffmpeg','-nostdin','-y','-v','error','-i',str(f),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(s)],check=True)
    a,b=check(f),check(s)
    assert a['decoded']==b['decoded'] and a['seconds']==4 and b['seconds']==16 and not a['repeats']
    return [a,b]
def pair(title,names,labels):
    src=[D.parent/'2026-12-23-spindle/outputs/seam.mp4' if name=='seam' else O/(name+'.mp4') for name in names]
    streams=[cv.VideoCapture(str(p)) for p in src]
    rate=24
    assert rate==24
    label_font=font(23)
    bars=[]
    for j,label in enumerate(labels):
        im=Image.new('RGB',(1008,46),'#10171e');pen=ImageDraw.Draw(im);pen.rectangle((17,13,23,33),fill=['#97aabb','#efc069','#41d7b5'][j]);pen.text((40,23),label,font=label_font,fill='white',anchor='lm')
        bars.append(np.asarray(im)[:,:,::-1].copy())
    pipe=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'1008x{514*len(names)}','-r','24','-i','-','-c:v','libx264','-crf','15','-threads','3','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(title+'.mp4'))],stdin=sp.PIPE)
    for i in range(96):
        rows=[]
        for bar,s in zip(bars,streams):
            ok,x=s.read();assert ok
            for _ in range(round(s.get(5)/24)-1):s.grab()
            stamp=bar.copy();cv.putText(stamp,f'F{i:02}    {i/24:.3f} s',(809,31),0,.65,(180,215,215),1,cv.LINE_AA)
            rows.extend((stamp,cv.resize(x,(1008,468),interpolation=cv.INTER_AREA)))
        stack=np.vstack(rows)
        pipe.stdin.write(stack.tobytes())
        if i in [12,32,37,38,40,49,76,95]:cv.imwrite(str(E/f'{title}-{i}.jpg'),stack)
    pipe.stdin.close();assert pipe.wait()==0
    for s in streams:s.release()
# One definition for the command line and the final evidence pass.
COMPARISONS = {
    'geometry': (['rigid', 'steel'], ['A   /   固定外壳，保留相同翻转轨迹', 'B   /   门皮与顶框按载荷改变形状']),
    'neural': (['nested', 'loose', 'locked'], ['B3   /   三维几何引导', 'C   /   外观重绘，较弱几何约束', 'D   /   同一几何，加强轮廓约束']),
    'material': (['natural', 'relit', 'support'], ['N　原始材质', 'E　分部件估计颜色和黑位', 'F　加入右侧受压、轮胎和警灯支架接地约束']),
    'physical': (['seam', 'locked', 'support'], ['S　上一轮镜头，摄影观感参考', 'D　强约束 H3，注意底盘火光', 'F　三维部件直接成像，火星按接触发射']),
}

def compare(title):
    names, labels = COMPARISONS[title]
    pair(title, names, labels)
    if title in ('geometry', 'neural'):
        report = {n: slow(n) for n in [*(names if title == 'geometry' else names[1:]), title]}
    else:
        report = slow(title)
    (E / f'{title}-audit.json').write_text(json.dumps(report, indent=1) + '\n')

if __name__=='__main__':
    compare(sys.argv[1])
