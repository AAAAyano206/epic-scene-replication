from scene import *
def render(s,tag,colors,lighting='cloud',angles=YAW,w=1440,h=810):
 start=time.time()
 out=Path('work',tag);out.mkdir(exist_ok=True,parents=True)
 p=env(lighting)
 log=[]
 for i,a in enumerate(angles):
  C,R,K=camera(a,w,h);P=s.project(C,R,K)
  im,alpha=s.draw(P,publish(s,colors(C)),h,w)
  save(im+(1-alpha[:,:,None])*world(p,C,R,K,h,w),out/f'{i+1:02}.png')
  nz=t.nonzero(alpha>.52);mi=nz.min(0).values;ma=nz.max(0).values
  log.append(dict(yaw=a,C=C.tolist(),R=R.tolist(),K=K,box=[*mi.tolist(),*ma.tolist()],coverage=round(float(alpha.mean()),6),border=int(((alpha[0]>.5).sum()+(alpha[-1]>.5).sum()+(alpha[:,0]>.5).sum()+(alpha[:,-1]>.5).sum()).item())))
 info=dict(round=tag,lighting=lighting,views=log,size=[w,h],seconds=time.time()-start,gpu=t.cuda.get_device_name(),torch=t.__version__)
 (out/'views.json').write_text(json.dumps(info,indent=1))
 print(tag,round(info['seconds'],3),[row['border'] for row in log],flush=True)
if __name__=='__main__':
 s=Scan();tag=sys.argv[1]
 render(s,tag,lambda c:s.color(c,tag!='r27'))
