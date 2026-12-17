"""Three-dimensional back streets visible only to the aerial camera."""
from street.street import _box_faces as box, _mesh_object, _material, COLLECTION_NAME
import bpy, random
def add():
    co=bpy.data.collections[COLLECTION_NAME]
    r=random.Random(91821)
    U=r.uniform
    palette={'slate':(.08,.09,.097),'pale':(.23,.21,.184),'cream':(.47,.434,.387),
         'rust':(.154,.081,.056),'concrete':(.105,.092,.079),'brick':(.248,.139,.102),
         'cool':(.114,.166,.161),'iron':(.032,.044,.045),'green':(.063,.104,.052),
         'tarmac':(.03,.033,.038),'paint':(.55,.525,.391),'blue':(.041,.06,.098)}
    a={c:([],[]) for c in palette}
    for side in (-1,1):
        for cross in (745,1070):
            box(a['tarmac'],(side*144,cross,-.035),(242,25,.06))
            for j in range(32):
                for t in (-1,1):
                    box(a['paint'],(side*(48+5.74*j),cross+4.3*t,.013),(2.3,.144,.022))
        for row,dist in enumerate([77,118,157,197]):
            x=side*dist
            box(a['tarmac'],(x-side*20,951,-.035),(10,536,.074))
            for j in range(88):
                p=697+j*5.83
                if min(abs(p-t) for t in (745,1070))<13:continue
                box(a['pale'],(x-side*20,p,.015),(.14,2.3,.021))
                if U(0,1)<.46:
                    clr=r.choice(['cream','blue','iron','pale','rust'])
                    box(a[clr],(x-side*23.4,p,.54),(1.87,4.38,.98))
                    box(a['iron'],(x-side*23.4,p,1.08),(1.68,2.76,.69))
                    box(a[clr],(x-side*23.4,p,1.421),(1.56,1.70,.06))
            for p0,p1 in [(686,729),(761,905),(916,1054),(1086,1230)]:
                y=p0
                while p1-y>=11:
                    sy=min(p1-y,U(16,38));sx=U(18,29)
                    h=r.choice([11.6,15.2,18.8,22.4,26,29.6,33.2,40.4,44])
                    cy=y+sy*.5;cx=x+side*U(-.65,1.7)
                    box(a['pale'],(x,cy,.05),(31,sy,.14))
                    clr=r.choice(['cream','pale','slate','rust','brick','cool'])
                    box(a[clr],(cx,cy,h*.5),(sx,sy-1.5,h))
                    for t in (-1,1):
                        for k in range(1,int(h/3.6)):
                            z=k*3.6+1
                            box(a['iron'],(cx+sx*.5*t,cy,z),(.18,sy-3.5,1.43))
                            box(a['iron'],(cx,cy+(sy-1.5)*t*.5,z),(sx-2.1,.18,1.43))
                        for k in range(2,int(sx)-1,3):
                            box(a[clr],(cx-sx*.5+k,cy+(sy-1.5)*t*.5,h*.5),(.37,.34,h))
                        box(a['pale'],(cx+sx*.5*t,cy,h+.43),(.275,sy-1.42,.86))
                        box(a['pale'],(cx,cy+(sy-1.5)*t*.5,h+.43),(sx,.27,.86))
                    box(a[r.choice(['concrete','green','pale','slate','rust'])],(cx,cy,h+.12),(sx,sy-1.5,.23))
                    box(a['slate'],(cx,cy,h+.41),(sx*.84,.46,.36))
                    for j in range(r.randint(3,8)):
                        px=cx+U(-.32,.32)*sx;py=cy+U(-.3,.3)*sy
                        box(a['cream'],(px,py,h+.71),(U(1.7,3.1),U(2,3.4),1.22))
                        box(a['iron'],(px,py,h+1.34),(1.12,1.34,.085))
                        box(a['pale'],(px,cy*.5+py*.5,h+.58),(.353,abs(cy-py)+.18,.47))
                    y+=sy+U(.2,3.8)
    for c,geo in a.items():
        if geo[0]:_mesh_object('Side alleys '+c,*geo,_material('Blocks '+c,palette[c],.05,.61),co)
