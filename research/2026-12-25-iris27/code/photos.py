from prepare import *
import shutil
s=Path('source');p=Path('data')
m,rs,intr=read()
A,c=align(m)
dest=p/'photos';dest.mkdir(exist_ok=True)
meta=[]
for i,(name,(R,C)) in enumerate(rs.items()):
 assert (s/name).exists()
 shutil.copyfile(s/name,dest/name)
 mode='check' if i%9==4 else 'dev' if i%9==0 else 'fit'
 meta.append(dict(file=name,R=(R@A.T).tolist(),C=(C@A.T-c).tolist(),K=intr,group=mode,sha256=hashlib.sha256((s/name).read_bytes()).hexdigest()))
(p/'cameras.json').write_text(json.dumps(meta))
print([(k,sum(row['group']==k for row in meta))for k in ['fit','dev','check']])
