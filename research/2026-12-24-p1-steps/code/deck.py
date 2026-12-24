from proof import *
def yard(name,groups):
    src=[cv2.imread(str(r/groups[0 if i<=3 else 1]/'sample'/f'0{i}.png')) for i in range(1,7)]
    a=[cv2.resize(x,(800,450),interpolation=cv2.INTER_AREA) for x in src]
    out=np.zeros((3*450+12,1600+6,3),'uint8')+19
    for i,x in enumerate(a):
        y,z=divmod(i,2);out[y*456:y*456+450,z*806:z*806+800]=x
    cv2.imwrite(str(p/(name+'.jpg')),out,[cv2.IMWRITE_JPEG_QUALITY,95])
if __name__=='__main__':
    yard('yard',['yard-a','yard-b'])
    if (r/'west/sample/06.png').exists():yard('yard-feedback',['east','west'])
