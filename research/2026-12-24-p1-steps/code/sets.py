from proof import *
def assemble(name,files):
    assert len(files)==6
    a=[cv2.imread(str(t)) for t in files]
    assert all(x.shape==(1152,2048,3) for x in a)
    b=[cv2.resize(x,(912,513),interpolation=cv2.INTER_AREA) for x in a]
    out=np.zeros((3*513+12,1824+6,3),'uint8')+19
    for i,x in enumerate(b):
        y,z=divmod(i,2);out[y*519:y*519+513,z*918:z*918+912]=x
    cv2.imwrite(str(p/(name+'.jpg')),out,[cv2.IMWRITE_JPEG_QUALITY,95])
    return a
def panel(f,images):
    cv2.imwrite(str(p/f),np.vstack([np.hstack(row) for row in images]),[cv2.IMWRITE_JPEG_QUALITY,97])
def im(g,j):return cv2.imread(str(r/g/'sample'/f'0{j}.png'))
if __name__=='__main__':
    c=assemble('cabin',[r/f'cabin{j}/sample/0{j}.png' for j in range(1,7)])
    rows=[]
    for i,x in ((3,1353),(6,287)):
        rows.append([g[631:979,x:x+451] for g in (im('fine%d-%d-1'%(i,i),i),im('region-p' if i==3 else 'region-q',i),c[i-1])])
    panel('wheels.jpg',rows)
    if (r/'rays6').exists():
        a=assemble('rays',[r/(('rays' if j!=5 else 'cabin')+str(j))/f'sample/0{j}.png' for j in range(1,7)])
        panel('windows.jpg',[[g[j-1][506:753,x:x+682] for g in (c,a)] for j,x in [(1,679),(2,719),(3,651),(6,747)]])
