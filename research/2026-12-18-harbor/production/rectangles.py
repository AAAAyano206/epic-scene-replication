"""Screen for near-black, low-variance rectangles in moving plates. Review flags visually."""
import sys,cv2 as cv,numpy as np,json
from pathlib import Path
H=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
def screen(stem):
    cap=cv.VideoCapture(str(H/'outputs'/(stem+'.mp4')))
    values=[];assert cap.isOpened()
    while True:
        ok,img=cap.read()
        if not ok:break
        img=cv.cvtColor(cv.resize(img,(448,196),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
        mask=cv.morphologyEx((img<11).astype(np.uint8),cv.MORPH_OPEN,np.ones((9,13),np.uint8))
        values.append(int(np.sum(mask)))
    cap.release()
    return dict(frames=len(values),worst=int(np.argmax(values)),largest_black_area=max(values),suspect=[i for i,x in enumerate(values) if x>780])
if __name__=='__main__':
    for name in sys.argv[1:]:
        result=screen(name)
        (H/'evidence'/(name+'-flags.json')).write_text(json.dumps(result,indent=1)+'\n')
        print(name,result['frames'],result['worst'],result['largest_black_area'],len(result['suspect']),flush=True)
