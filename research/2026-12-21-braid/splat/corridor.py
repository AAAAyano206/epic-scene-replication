"""Search camera-aligned Helsinki corridors without copying or stretching geometry."""
import sys,time,json,subprocess as sp, cv2 as cv,numpy as np
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/braid'
spec=spec_from_file_location('projector',D.parent/'2026-12-21-parallax/splat/project-city.py')
m=module_from_spec(spec);spec.loader.exec_module(m)
points=Q.parent/'parallax/helsinki/points.bin'
W,H=1344,624
def render(process,row,offset):
    eye,aim,lens=row[1:4]+offset,row[4:7]+offset,float(row[7])
    req=m.request(m.camera_world(eye,aim),lens)
    process.stdin.write((' '.join(map(str,req))+'\n').encode());process.stdin.flush()
    rgba=np.frombuffer(process.stdout.read(W*H*4),np.uint8).reshape(H,W,4)
    d=np.frombuffer(process.stdout.read(W*H*2),np.uint16).reshape(H,W).astype('f')*(650/65535.)
    return rgba,d
def main():
    cams=np.loadtxt(D/'evidence/camera.tsv')
    starts=[(215,365),(220,395),(226,430),(230,468),(237,513),(241,550),(246,580),(195,215),(200,258),(206,300),(256,660),(256,719)]
    nodes=np.fromfile(points,'f').reshape(-1,14)[:,:3]
    table=[];shots=[]
    with sp.Popen([m.PROJECTOR,points],stdin=sp.PIPE,stdout=sp.PIPE)as p:
        for x,y in starts:
            offset=np.array([x,y,0.])
            corridor=nodes-offset
            enters=np.sum((abs(corridor[:,0])<14)&(corridor[:,1]>-17)&(corridor[:,1]<90)&(corridor[:,2]>-.2)&(corridor[:,2]<8))
            tiles=[];totals=[]
            for f in [0,72,124,177,265,400,555,689]:
                img,z=render(p,cams[f],offset)
                alpha=img[:,:,3]>20
                near=alpha&(z<35)&(z>5)
                totals.append((alpha.mean(),near.mean(),np.min(z[alpha])if alpha.any()else 650))
                if f in [0,177,555]:
                    panel=cv.resize(img[:,:,:3][:,:,::-1],(242,112),interpolation=3)
                    cv.putText(panel,f'{x},{y} / {f}',(5,18),0,.4,(30,190,250),1)
                    tiles.append(panel)
            coverage,near,minimum=np.asarray(totals).T
            row=[x,y,int(enters),round(coverage.mean(),4),round(near.mean(),4),round(float(minimum.min()),2)]
            print(row,flush=True);table.append(row)
            shots.append(np.hstack(tiles))
        p.stdin.close();assert p.wait()==0
    np.savetxt(D/'evidence/corridors.tsv',table,fmt=['%d','%d','%d','%.4f','%.4f','%.2f'],header='x_m\ty_m\tpoints_in_road\tcoverage\tnear_5_35m\tmin_depth_m',delimiter='\t')
    cv.imwrite(str(D/'evidence/corridors.jpg'),np.vstack(shots))
if __name__=='__main__':main()
