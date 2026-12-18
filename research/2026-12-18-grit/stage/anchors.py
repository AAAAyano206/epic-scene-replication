"""Assess screen-space edge retention without mistaking it for realism."""
from edition import c,cv,D,S,O,json,np,capture
def compare(a,b,start):
    x=capture(a);y=capture(b)
    x.set(1,start)
    values=[]
    def edge(frame):
        luma=cv.cvtColor(cv.resize(frame,(672,294),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
        return cv.Canny(cv.GaussianBlur(luma,(3,3),.64),46,112)>0
    for f in range(120):
        ok,p=x.read();ret,q=y.read();assert ok and ret
        u=edge(p);v=edge(q)
        def match(i,j):
            return np.mean(cv.dilate(j.astype('uint8'),np.ones((5,5),'uint8'))[i])
        values.append([match(u,v),match(v,u)])
    x.release();y.release()
    z=np.array(values)
    return dict(input_sha256=c.sha(a),take_sha256=c.sha(b),offset=start,mean=z.mean(0).round(4).tolist(),worst=z.min(0).round(4).tolist(),worst_frame=z.argmin(0).tolist())
if __name__=='__main__':
    data={}
    for name,s,offset in [('delta',S/'outputs/impact-action.mp4',102),('cobalt',D/'takes/input-front.mp4',0),('quay',D/'takes/input-strike.mp4',0)]:
        f=D/'takes'/f'{name}.mp4'
        if f.is_file():data[name]=compare(s,f,offset)
    (D/'evidence/edge-support.json').write_text(json.dumps(data,indent=2)+'\n')
    for k,v in data.items():print(k,v['mean'],v['worst'],v['worst_frame'])
