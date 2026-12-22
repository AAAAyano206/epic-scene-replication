"""Side-by-side native frames with synchronized plots of the current solution."""
from measure import d,s,movies
from review import font,writer
from PIL import Image,ImageDraw
import cv2 as cv,numpy as np
def main():
    P=movies();clips=[cv.VideoCapture(str(P[k])) for k in ('oldplate','plate')]
    a=np.loadtxt(s/'contact-final.tsv',skiprows=1)
    assert np.array_equal(a[:,0],np.arange(480))
    if s.name in ('seat','refit'):
        m=np.load(s/'motion.npz')
        a=np.column_stack((a[:,:5],np.zeros((480,1)),m['delta_position_m'][:,1:],m['delta_roll_rad']))
    canvas=Image.new('RGB',(1600,874),'#101820');g=ImageDraw.Draw(canvas)
    for x,title,col in [(24,'上轮  /  Axle    原轨迹与门框响应','#e5b55e'),(822,'本轮  /  Bearing    压溃与车身运动相互反馈','#71e5ca')]:
        g.rectangle([x,17,x+5,40],fill=col)
        g.text((x+20,14),title,font=font,fill='#edf2f5')
    g.text((26,594),'同刻五倍慢放   ·   120 帧 / 秒   ·   每帧直接取自结构底片',font=font,fill='#ccd9e2')
    data=[('车身高度修正',a[:,7]*100,'cm'),('横滚角修正',np.rad2deg(a[:,8]),'deg'),('纵向位置修正',a[:,6]*100,'cm')]
    plots=[]
    for j,(label,values,unit) in enumerate(data):
        x=22+j*526
        g.rounded_rectangle([x,652,x+506,849],radius=13,fill='#1a2834')
        g.text((x+15,669),label,font=font,fill='#e4eff7')
        low=min(values.min(),0);high=max(values.max(),0);span=max(high-low,.005)
        y=lambda v:int(821-92*(v-low)/span)
        xx=np.linspace(x+17,x+488,480).astype(int)
        g.line((xx[0],y(0),xx[-1],y(0)),fill='#617281',width=1)
        path=[(int(k),y(v)) for k,v in zip(xx,values)]
        g.line(path,fill='#526e7c',width=2)
        plots.append(np.array(path,'int32'))
    art=np.array(canvas)[:,:,::-1].copy()
    enc=writer('feedback.mp4',1600,874,24)
    for n in range(480):
        frame=art.copy()
        for j,cap in enumerate(clips):
            ok,img=cap.read();assert ok
            # Same fixed crop, without compensating for the trajectory difference.
            frame[58:566,j*800:j*800+798]=cv.resize(img[104:613,168:968],(798,508),interpolation=cv.INTER_AREA)
        cv.putText(frame,'T  %05.3f s      F %03d / 479'%(n/120,n),(1065,619),cv.FONT_HERSHEY_SIMPLEX,.89,(202,229,117),2,cv.LINE_AA)
        for j,(line,(_,v,unit)) in enumerate(zip(plots,data)):
            cv.putText(frame,'%+6.2f %s'%(v[n],unit),(302+j*526,694),cv.FONT_HERSHEY_SIMPLEX,.81,(202,229,117),2,cv.LINE_AA)
            cv.polylines(frame,[line[:n+1]],False,(178,222,105),2,cv.LINE_AA)
            cv.circle(frame,line[n],5,(243,255,210),-1,cv.LINE_AA)
        if n in (202,245,404):cv.imwrite(str(d/'evidence'/('feedback-%03d.jpg'%n)),frame,[1,94])
        enc.stdin.write(frame.tobytes())
    enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':main()
