"""从第八版完整放映片按帧取样。默认只写本文件同级目录。"""
from pathlib import Path
from hashlib import sha256
import cv2
import numpy as np

out = Path(__file__).resolve().parent
source = out.parents[1] / '2026-12-16-impact' / 'outputs' / 'impact-screen.mp4'
with source.open('rb') as film:
    assert sha256(film.read()).hexdigest() == '32c54e3350ae330bc9e353deae21a39de3ed8a3a70f24d99fa7651f71b36f11b'
cap = cv2.VideoCapture(str(source))
assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 7200
assert cap.get(cv2.CAP_PROP_FPS) == 24

def board(name, seq, crop=(0,0,1280,600), size=(448,210), cols=3):
    frames=[]
    x,y,w,h = crop
    for f in seq:
        if int(cap.get(cv2.CAP_PROP_POS_FRAMES)) != f:
            cap.set(cv2.CAP_PROP_POS_FRAMES,f)
        ok,b=cap.read()
        assert ok and int(cap.get(cv2.CAP_PROP_POS_FRAMES)) == f+1
        a=cv2.resize(b[y:y+h,x:x+w],size,interpolation=cv2.INTER_AREA)
        cv2.putText(a,str(f),(8,18),0,.57,(0,230,255),1,16)
        frames.append(a)
    result=np.vstack([np.hstack(frames[i:i+cols]) for i in range(0,len(seq),cols)])
    assert cv2.imwrite(str(out / ('v8-'+name+'.jpg')),result)

board('port',[4601,4645,4685,4734,4759,4786,4805,4806,4825,4840,4867,4880,4909,4935,4964,5012,5031,5032])
board('red',[4047,4048,4090,4122,4140,4175,4205,5296,5311,5759,5833,5906,6307,6375,6442])
board('pinch',[4625,4626,4629,4635,4648,4655,4666,4678,4684,4688,4698,4708],(250,135,760,400),(420,221))
board('hinge',range(4125,4137),(490,140,300,180),(360,216),4)
board('tyre',range(4821,4833),(615,235,330,315),(300,286),4)
board('roof',[4864,4865,4866,4867,4868,4869,4929,4931,4933,4935,4937,4939],(310,0,670,600),(340,304),4)
board('route',[2874,2915,2935,2970,3011,3012,5278,5291,5310,5338,5363,5415,5440,5500,5591,6121,6200,6253])
board('entry',range(4600,4612),(200,130,820,440),(410,220))
board('roll-arc',[4825,4837,4849,4861,4873,4885,4897,4909,4921,4933,4945,4957])
board('mirror',[4048,4104,4120,4145,4155,4165,4180,4194,4205],(345,110,595,320),(396,213))
cap.release()
