from proof import *
out=[]
for name in ['lock-a','lock-b','lock-c']:
    for i in [2,3,4,5]:
        ref,base,test=[rgb(r/name/k/f'0{i}.png') for k in ('reference','unlocked','locked')]
        ids=rgb(p/'maps'/f'id{i}.png')
        fg=ids.max(-1)>0
        bg=~cv2.dilate(fg.astype('uint8'),np.ones((51,51),'uint8')).astype(bool)
        diff=np.abs(ref-base)
        left=np.abs(ref-test)
        def avg(x,zone):return round(float(x[zone].mean()),4)
        out.append(dict(batch=name,view=i,vehicle_before=avg(diff,fg),vehicle_after=avg(left,fg),
               bg_before=avg(diff,bg),bg_after=avg(left,bg),marker=[marker(x) for x in (ref,base,test)] if i==4 else None))
        if i==4:print(name,out[-1])
(p/'isolation.json').write_text(json.dumps(out,indent=2)+'\n')
print('counts, min max',sum(x['vehicle_before']>x['vehicle_after'] for x in out),min(x['bg_after'] for x in out),max(x['vehicle_after'] for x in out),np.mean([x['vehicle_before'] for x in out]),np.mean([x['vehicle_after'] for x in out]))
stack=[]
for s in ['reference','unlocked','locked']:
    f=cv2.imread(str(r/'lock-a'/s/'04.png'))
    stack.append(np.vstack([cv2.resize(f,(544,306),interpolation=cv2.INTER_AREA),f[286:553,442:986].copy()]))
cv2.imwrite(str(p/'isolation.png'),np.hstack(stack))
