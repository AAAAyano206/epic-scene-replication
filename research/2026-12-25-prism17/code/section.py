"""Fit the projected wheel-lip proportion of a side reference with a continuous tyre section.
No transformation of paint, wheel centre or lower tread. A hypothesis, not factory metrology.
"""
def resize_lips():
    import bpy,json,math
    from mathutils import Vector
    g=json.loads((dest/'geometry.json').read_text())
    scales=json.loads((here.parent/'section.json').read_text())
    seen=set();stats={}
    for name,wheel in g['wheels'].items():
        front=name.startswith('front')
        gain=scales['front' if front else 'rear']
        x,y,z=wheel['after']
        r0,r1=(.282,.325) if front else (.297,.340)
        changed=0;max_shift=0.;oldz=1;newz=1
        for row in wheel['included_parts']:
            ob=bpy.data.objects[row['name']]
            if ob not in seen:
                if ob.data.users>1:ob.data=ob.data.copy()
                seen.add(ob)
            inverse=ob.matrix_world.inverted()
            for v in ob.data.vertices:
                p=ob.matrix_world@v.co
                if row['subset_of_merged_mesh'] and ((p.x>0)!=front or (p.y>0)!=(y>0)):continue
                r=math.hypot(p.x-x,p.z-z)
                if row['role']=='tyre':oldz=min(oldz,p.z)
                t=min(1.,max(0.,(r-r0)/(r1-r0)))
                m=1-(1-gain)*(1-t*t*(3-2*t))
                if m<1.:
                    p.x=x+(p.x-x)*m;p.z=z+(p.z-z)*m
                    v.co=inverse@p
                    max_shift=max(max_shift,(1-m)*r);changed+=1
                if row['role']=='tyre':newz=min(newz,p.z)
            ob.data.update()
        stats[name]=dict(scale=gain,n=changed,largest_mm=round(max_shift*1000,3),tread_min_before=oldz,tread_min_after=newz)
        assert changed>0 and abs(newz-oldz)<.00001
    bpy.context.view_layer.update()
    (dest/'section.json').write_text(json.dumps(stats,indent=1)+'\n')
resize_lips()
