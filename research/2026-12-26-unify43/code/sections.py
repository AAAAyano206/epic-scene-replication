"""Orthographic diagnostics of source vertices. No inpainting, no hidden surface completion."""
import numpy as np,cv2 as cv,json,sys
from pathlib import Path
def diagnostic(root,scores,out):
    board=np.full((900,1320,3),(28,22,19),np.uint8)
    def label(x,y,text,sz=.56):
        cv.putText(board,text,(x,y),0,sz,(210,229,241),1,cv.LINE_AA)
    label(28,40,'P1   /   R43       MEASURED COVERAGE      /      3DRealCar',.84)
    label(28,71,'Same mesh: side elevation, centre section and low returns. No inferred geometry. Ground points removed.')
    for x,txt in zip([28,460,892],['01     All observed heights','02     Centre slice  |y| < 0.23 m','03     Plan view  0.06 < h < 0.36 m']):
        label(x,113,txt)
    for j,path in enumerate(sorted(root.glob('2*'))):
        r=json.load(open(scores/(path.name+'.json')))
        raw=np.array([list(map(float,l.split()[1:4])) for l in open(path/'export_refined.obj')if l.startswith('v ')])
        v=r['vehicle'];x,y,h=((raw-v['origin_world_on_ground_plane'])@np.array(v['axes_rows_local_x_y_z']).T).T
        valid=(abs(x)<2.75)&(abs(y)<1.23)&(h>.06)&(h<2.1)
        yy=j*255+145
        label(28,yy,f"{path.name}     /     {len(list(path.glob('frame_*.jpg')))} RGB     /     {len(raw):,} vertices     /     cabin and underbody unverified",.51)
        for k in range(3):
            region=board[yy+12:yy+222,26+432*k:436+432*k]
            region[:]=(17,15,13)
            mask=valid & ([True,abs(y)<.23,h<.36][k])
            u=np.rint(x*73+204).astype(int)
            w=np.rint(176-h*73 if k!=2 else 104-y*73).astype(int)
            a=np.clip(255*h/1.6,0,255).astype('uint8')
            bgr=cv.applyColorMap(a,cv.COLORMAP_VIRIDIS).reshape(-1,3)
            region[w[mask],u[mask]]=bgr[mask]
            cv.line(region,(8,180),(81,180),(232,213,162),2)
            cv.putText(region,'1 m',(8,202),0,.45,(220,220,220),1,cv.LINE_AA)
    cv.imwrite(str(out),board,[cv.IMWRITE_JPEG_QUALITY,97])
if __name__=='__main__':diagnostic(*map(Path,sys.argv[1:4]))
