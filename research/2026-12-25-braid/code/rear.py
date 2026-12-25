"""P1-R11 rear: a real licence-plate carrier and sheet-metal exhaust interiors.

Injected after glazing.py and before world construction.  Everything is built
once, in the current post-load vehicle coordinates.  No existing object,
material, global helper or pass_index is changed.
"""

def _braid11_rear():
    import math
    import bmesh

    pi = math.pi
    # R11's load solver is injected before this file and changes the static
    # drop.  Read the actual vertical datum from the two Helios rolled tips
    # (still created at z=.5245 before static load), rather than assuming the
    # previous round's 12 mm mean drop.  dz is zero at that old datum.
    def rim_centre_z(o):
        wz = [(o.matrix_world @ Vector(v)).z for v in o.bound_box]
        return (min(wz) + max(wz)) * .5
    rims = sorted((o for o in sc.objects if o.type == 'MESH' and
                   o.name.startswith('Exhaust rolled rim')),
                  key=lambda o: rim_centre_z(o))
    if rims:
        dz = sum(rim_centre_z(o) for o in rims) / len(rims) - .5125
    else:
        dz = 0.0
    # Measured at the old datum on the loaded vehicle: the old blank plate
    # face is x = -2.2146 + .098*(z-dz) (its top is pulled forward 12 mm).
    plane_b = 0.098
    plane_a = -2.2146
    x_plane = lambda z: plane_a + plane_b * (z - dz)

    def new_mesh(name, verts, faces, mats, face_mats=None, smooth=False, recalc=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float, p)) for p in verts], [], [tuple(f) for f in faces])
        me.update(calc_edges=True)
        if recalc:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
            me.update()
        for mat in mats:
            me.materials.append(mat)
        if face_mats is not None:
            for poly, mi in zip(me.polygons, face_mats):
                poly.material_index = int(mi)
        for poly in me.polygons:
            poly.use_smooth = bool(smooth)
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        ob.pass_index = 0
        return ob

    def micro(mat, scale, depth, strength):
        ns = mat.node_tree.nodes
        link = mat.node_tree.links.new
        tc = ns.new('ShaderNodeTexCoord')
        noise = ns.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = float(scale)
        noise.inputs['Detail'].default_value = 2.0
        noise.inputs['Roughness'].default_value = .58
        bump = ns.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = float(strength)
        bump.inputs['Distance'].default_value = float(depth)
        link(tc.outputs['Object'], noise.inputs['Vector'])
        link(noise.outputs['Fac'], bump.inputs['Height'])
        link(bump.outputs['Normal'], principled(mat).inputs['Normal'])

    # New materials only; indices 31..36 are unused by the preceding vehicle.
    mat_plate = material('R11 rear blank plate satin polymer', (.024, .026, .028), .44, .18, .07, 31)
    mat_edge = material('R11 rear plate moulded edge', (.013, .014, .016), .32, .27, .24, 32)
    mat_bolt = material('R11 rear plate black oxide steel', (.069, .072, .077), .265, .86, .14, 33)
    mat_liner = material('R11 exhaust slotted inner alloy', (.055, .049, .042), .385, .80, .06, 34)
    mat_weld = material('R11 exhaust oxidised weld bead', (.081, .060, .042), .305, .84, .11, 35)
    mat_throat = material('R11 exhaust rolled throat alloy', (.073, .062, .047), .335, .81, .10, 36)
    micro(mat_plate, 310.0, .00013, .11)
    micro(mat_edge, 235.0, .00010, .09)
    micro(mat_bolt, 520.0, .000055, .10)
    micro(mat_liner, 840.0, .00011, .16)
    micro(mat_weld, 760.0, .00012, .19)
    micro(mat_throat, 660.0, .00009, .13)

    # ---------------------------------------------------------------- plate
    # Rounded-rectangle loops in (y, z), centred at z = .5113.  Outer board
    # 266 x 117 mm sits inside the measured 293 x 145 mm old face/bezel; its
    # back section penetrates the old face, so it is not a free-floating card.
    zmid = .5113 + dz
    frame_n = 6

    def rounded_loop(hw, hh, rad):
        pts = []
        for cu, cv, a0 in ((hw - rad, hh - rad, 0.0),
                           (-(hw - rad), hh - rad, 90.0),
                           (-(hw - rad), -(hh - rad), 180.0),
                           (hw - rad, -(hh - rad), 270.0)):
            for k in range(frame_n + 1):
                a = math.radians(a0 + 90.0 * k / frame_n)
                pts.append((cu + rad * math.cos(a), cv + rad * math.sin(a)))
        return pts

    # inset from the board rim, plane-relative depth (negative is rearward),
    # corner radius.  A pressed bevel frames the plain, text-free field.
    stages = ((.0000, .0045, .0064),
              (.0000, -.0008, .0064),
              (.0014, -.0022, .0052),
              (.0055, -.0022, .0016),
              (.0082, -.0008, .0011))
    loop_n = 4 * (frame_n + 1)
    pv = []
    for inset, depth, rad in stages:
        for u, v in rounded_loop(.1330 - inset, .0585 - inset, rad):
            z = zmid + v
            pv.append((x_plane(z) + depth, u, z))
    pf = []
    pfm = []
    for level in range(len(stages) - 1):
        for j in range(loop_n):
            k = (j + 1) % loop_n
            pf.append((level * loop_n + j, level * loop_n + k,
                       (level + 1) * loop_n + k, (level + 1) * loop_n + j))
            # field stays in the satin polymer; rim/bevel use the moulded edge
            pfm.append(0 if level == len(stages) - 2 else 1)
    # front field and hidden back close the solid
    pf.append(tuple((len(stages) - 1) * loop_n + j for j in range(loop_n)))
    pfm.append(0)
    pf.append(tuple(j for j in reversed(range(loop_n))))
    pfm.append(0)
    new_mesh('R11 rear blank plate', pv, pf, [mat_plate, mat_edge], pfm, smooth=False)

    # Mounting flange behind the existing bezel: overlapping solids, not a
    # coplanar decal.  It bridges to the frame's inner/back faces.
    bx = []
    bz0, bz1, by0, by1 = .4455 + dz, .5790 + dz, -.1400, .1400
    bd0, bd1 = .0008, .0060
    for y in (by0, by1):
        for z in (bz0, bz1):
            for d in (bd0, bd1):
                bx.append((x_plane(z) + d, y, z))
    bf = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6),
          (0, 2, 6, 4), (1, 5, 7, 3)]
    new_mesh('R11 rear plate backing flange', bx, bf, [mat_edge], smooth=False)

    # Black-oxide fasteners: each washer sits 0.5 mm into the face; each
    # chamfered hex head rises 2.9 mm above the same face.  The basis follows
    # the measured tilted plate plane.
    norm = math.sqrt(1.0 + plane_b * plane_b)
    ey = (0.0, 1.0, 0.0)
    ez = (plane_b / norm, 0.0, 1.0 / norm)
    en = (-1.0 / norm, 0.0, plane_b / norm)

    def ring_points(cu, cv, rad, n, delta, phase=0.0):
        out = []
        for j in range(n):
            a = 2.0 * pi * j / n + phase
            # p is already in the y/z plane because p0 has zmid+cv; add the
            # in-plane offsets along ey and ez.
            z = zmid + cv
            x = x_plane(z) - .0008
            out.append((x + en[0] * delta + ez[0] * rad * math.sin(a),
                        cu + rad * math.cos(a),
                        z + en[2] * delta + ez[2] * rad * math.sin(a)))
        return out

    washer_v, washer_f, bolt_v, bolt_f = [], [], [], []
    for bix, (cu, cv) in enumerate(((-.104, .040), (.104, .040),
                                     (-.104, -.040), (.104, -.040))):
        # washer: annular prism, 24 sides, .5 mm embedded / .9 mm proud
        W = 24
        base = len(washer_v)
        for delta, ro, ri in ((-.0005, .0081, .00565), (.0009, .0081, .00565)):
            washer_v.extend(ring_points(cu, cv, ro, W, delta))
            washer_v.extend(ring_points(cu, cv, ri, W, delta))
        for j in range(W):
            k = (j + 1) % W
            # top and bottom annuli, outer and inner walls
            washer_f.append((base + 2 * W + j, base + 2 * W + k,
                             base + 3 * W + k, base + 3 * W + j))
            washer_f.append((base + j, base + W + j, base + W + k, base + k))
            washer_f.append((base + j, base + k, base + 2 * W + k, base + 2 * W + j))
            washer_f.append((base + W + j, base + 3 * W + j, base + 3 * W + k, base + W + k))
        # chamfered six-sided head: bottom -> shoulder -> top
        H = 6
        base = len(bolt_v)
        for delta, rad in ((.0002, .00565), (.00215, .00535), (.0029, .00450)):
            bolt_v.extend(ring_points(cu, cv, rad, H, delta, phase=pi / 6.0))
        for lev in range(2):
            for j in range(H):
                k = (j + 1) % H
                bolt_f.append((base + lev * H + j, base + lev * H + k,
                               base + (lev + 1) * H + k, base + (lev + 1) * H + j))
        bolt_f.append(tuple(base + 2 * H + j for j in range(H)))
        bolt_f.append(tuple(base + j for j in reversed(range(H))))
    new_mesh('R11 rear plate washers', washer_v, washer_f, [mat_bolt], smooth=False)
    new_mesh('R11 rear plate hex bolts', bolt_v, bolt_f, [mat_bolt], smooth=False)

    # -------------------------------------------------------------- exhaust
    # Current static-load centreline of the two Helios rolled tips.
    anchors = ((-.351, 'R'), (.351, 'L'))
    x_rim = -2.2180
    ex0, ex1 = -2.1960, -2.1330

    def revolve(name, cy, cz, profile, mat, n=96, smooth=True):
        """Closed revolved profile; profile is a closed (x, radius) loop."""
        m = len(profile)
        vs = []
        for i in range(n):
            a = 2.0 * pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            for x, rad in profile:
                vs.append((x, cy + rad * ca, cz + rad * sa))
        fs = []
        for i in range(n):
            i1 = (i + 1) % n
            for j in range(m):
                j1 = (j + 1) % m
                fs.append((i * m + j, i1 * m + j, i1 * m + j1, i * m + j1))
        return new_mesh(name, vs, fs, [mat], smooth=smooth)

    def arc_panel(name, cy, cz, xa, xb, rin, rout, aa, ab, mat, steps=4):
        # rounded sector solid: four corners x two radii x arc samples
        vs, fs = [], []
        K = steps + 1
        def idx(xi, ri, ji):
            return xi * 2 * K + ri * K + ji
        for xi, x in enumerate((xa, xb)):
            for ri, rad in enumerate((rin, rout)):
                for ji in range(K):
                    a = aa + (ab - aa) * ji / steps
                    vs.append((x, cy + rad * math.cos(a), cz + rad * math.sin(a)))
        for ji in range(K - 1):
            # outer and inner curved skins
            fs.append((idx(0, 1, ji), idx(0, 1, ji + 1),
                       idx(1, 1, ji + 1), idx(1, 1, ji)))
            fs.append((idx(0, 0, ji), idx(1, 0, ji),
                       idx(1, 0, ji + 1), idx(0, 0, ji + 1)))
            # two radial end faces at x = xa and x = xb
            for xi in range(2):
                fs.append((idx(xi, 0, ji), idx(xi, 1, ji),
                           idx(xi, 1, ji + 1), idx(xi, 0, ji + 1)))
        # two angular end walls at aa and ab
        for ji in (0, steps):
            fs.append((idx(0, 0, ji), idx(0, 1, ji),
                       idx(1, 1, ji), idx(1, 0, ji)))
        return new_mesh(name, vs, fs, [mat], smooth=True)

    for cy, side in anchors:
        # the live rim bbox is the authoritative current load datum
        cz = .5125 + dz
        # two carrier hoops overlap the existing tapered sleeve by 0.6-1.1 mm
        revolve('R11 exhaust inner carrier %s' % side, cy, cz,
                ((-2.1980, .0512), (-2.1980, .0575), (-2.1935, .0575),
                 (-2.1935, .0512)), mat_liner)
        revolve('R11 exhaust rear carrier %s' % side, cy, cz,
                ((-2.1360, .0512), (-2.1360, .0560), (-2.1310, .0560),
                 (-2.1310, .0512)), mat_liner)
        # 20 real thin sheet sectors; 3 degree gaps centered every 18 degrees.
        for k in range(20):
            a0 = math.radians(270.0 + 18.0 * k + 1.5)
            a1 = a0 + math.radians(15.0)
            arc_panel('R11 exhaust slotted liner %s %02d' % (side, k), cy, cz,
                      ex0, ex1, .0511, .0519, a0, a1, mat_liner)
        # inner cone: a sheet-metal throat that keeps a real opening while
        # replacing the old 108 mm deep matte-black dead end with a lit wall.
        revolve('R11 exhaust inner throat %s' % side, cy, cz,
                ((-2.1350, .0510), (-2.1595, .0332),
                 (-2.1595, .0348), (-2.1350, .0524)), mat_throat)
        # rolled lip on the throat, a real torus section
        tor = []
        for j in range(8):
            a = 2.0 * pi * j / 8
            tor.append((-2.1595 + .00135 * math.cos(a), .0340 + .00135 * math.sin(a)))
        revolve('R11 exhaust throat lip %s' % side, cy, cz, tor, mat_throat)
        # annular front weld bead at the inner carrier / sleeve junction
        tor = []
        for j in range(8):
            a = 2.0 * pi * j / 8
            tor.append((-2.1942 + .00085 * math.cos(a), .05615 + .00085 * math.sin(a)))
        revolve('R11 exhaust carrier weld %s' % side, cy, cz, tor, mat_weld)
        # longitudinal seam bead, seated in the 270 degree gap of the liner
        sx, sy, sz, fs = [], [], [], []
        M, NS = 7, 8
        for i in range(M + 1):
            x = ex0 + (ex1 - ex0) * i / M
            for j in range(NS):
                a = 2.0 * pi * j / NS
                rad = .0520 + .00085 * math.cos(a)
                tang = .00085 * math.sin(a)
                sx.append(x)
                sy.append(cy + tang)          # gap at theta=270 degrees
                sz.append(cz - rad)
        vs = list(zip(sx, sy, sz))
        for i in range(M):
            for j in range(NS):
                k = (j + 1) % NS
                fs.append((i * NS + j, i * NS + k,
                           (i + 1) * NS + k, (i + 1) * NS + j))
        fs.append(tuple(j for j in reversed(range(NS))))
        fs.append(tuple(M * NS + j for j in range(NS)))
        new_mesh('R11 exhaust longitudinal weld %s' % side, vs, fs, [mat_weld], smooth=True)

    # Structural checks at the injected stage: additions must not reach the
    # script badge (z > .66), tail lamps (|y| > .40) or any existing material.
    new = [o for o in sc.objects if o.type == 'MESH' and
           (o.name.startswith('R11 rear ') or o.name.startswith('R11 exhaust '))]
    assert len(new) >= 50
    for o in new:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        assert min(v.z for v in bb) > .40 + dz and max(v.z for v in bb) < .60 + dz, o.name
        assert max(abs(v.y) for v in bb) < .41, o.name
    print('P1-R11-REAR plate_faces', len(pv), 'added_meshes', len(new),
          'dz', round(dz, 6), flush=True)

_braid11_rear()
del _braid11_rear
