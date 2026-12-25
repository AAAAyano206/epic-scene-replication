"""P1-R11 CABIN: small, anchored tailoring details on both front-seat shoulders.

Executed once after glazing.py and before the world is built.  The original
seat surface is read only.  Two shallow padded leather inserts and two rows of
real thread geometry per seat are generated in current, post-load world
coordinates.  Every generated surface/thread sample is ray-checked against
the actual shoulder triangulation and against all of Object_245's surface.

No original material, pass_index, object, global variable or helper is
changed.  New material pass indices are 37 (insert) and 38 (thread); their
objects inherit the original coach object-index class.
"""

def _p1r11_cabin_detail():
    import math
    from mathutils import Vector as _V
    from mathutils.bvhtree import BVHTree as _BVHTree

    _scene = sc
    _coach = bpy.data.objects.get('Object_245')

    def _skip(_why):
        print('P1-R11-CABIN skip: ' + str(_why), flush=True)
        try:
            _scene['p1r11_cabin_detail'] = 'skip: ' + str(_why)
        except Exception:
            pass

    if _coach is None or _coach.type != 'MESH' or _coach.data is None:
        _skip('Object_245 was not found')
        return
    if _scene.get('p1r11_cabin_detail_v1'):
        print('P1-R11-CABIN already applied', flush=True)
        return

    _needed = (
        'Meshesleatherdark20011_diff',
        'Meshesleatherwht1_diff',
        'MeshesstitchingCust1_diff',
    )
    _slot = {}
    for _i, _s in enumerate(_coach.material_slots):
        if _s.material is not None and _s.material.name in _needed:
            _slot[_s.material.name] = _i
    _missing = [n for n in _needed if n not in _slot]
    if _missing:
        _skip('missing original seat materials: ' + ','.join(_missing))
        return

    _me = _coach.data
    if len(_me.vertices) == 0 or len(_me.polygons) == 0:
        _skip('empty coach mesh')
        return
    _dark_slot = _slot[_needed[0]]
    _dark_polys = [p for p in _me.polygons if p.material_index == _dark_slot]
    if len(_dark_polys) < 100:
        _skip('too few dark-leather polygons')
        return

    # Original pass indices are a hard contract for the image passes.  Keep a
    # snapshot and verify that not one of them is changed by this script.
    _pi_snapshot = {m.name: int(m.pass_index) for m in bpy.data.materials}
    _orig_dark_pi = int(bpy.data.materials[_needed[0]].pass_index)
    _orig_white_pi = int(bpy.data.materials[_needed[1]].pass_index)
    _orig_thread_pi = int(bpy.data.materials[_needed[2]].pass_index)

    try:
        _mw = _coach.matrix_world
        _pts = [_mw @ _v.co for _v in _me.vertices]
        _dark_vids = sorted({int(_vi) for _p in _dark_polys for _vi in _p.vertices})
        if len(_dark_vids) < 20:
            raise RuntimeError('dark leather vertex set is empty')
        _zmax = max(_pts[_vi].z for _vi in _dark_vids)

        _all_polys = [tuple(int(_vi) for _vi in _p.vertices) for _p in _me.polygons]
        _dark_faces = [tuple(int(_vi) for _vi in _p.vertices) for _p in _dark_polys]
        _all_bvh = _BVHTree.FromPolygons(_pts, _all_polys)
        _dark_bvh = _BVHTree.FromPolygons(_pts, _dark_faces)

        _OX = 0.45
        _DIR = _V((-1.0, 0.0, 0.0))
        _stats = {'rays': 0, 'max_all_delta': 0.0, 'min_nx': 1.0,
                  'min_hit_x': 1.0e9, 'max_hit_x': -1.0e9}

        def _hit(_y, _z):
            _origin = _V((_OX, float(_y), float(_z)))
            _loc, _nor, _idx, _dist = _dark_bvh.ray_cast(_origin, _DIR, 2.0)
            if _loc is None:
                raise RuntimeError('seat ray missed at %.6f %.6f' % (_y, _z))
            _aloc, _anor, _aidx, _adist = _all_bvh.ray_cast(_origin, _DIR, 2.0)
            if _aloc is None:
                raise RuntimeError('occlusion ray missed at %.6f %.6f' % (_y, _z))
            _delta = (_aloc - _loc).length
            _stats['rays'] += 1
            _stats['max_all_delta'] = max(_stats['max_all_delta'], float(_delta))
            if _delta > 0.00001:
                raise RuntimeError('first hit is not shoulder leather: %.6f %.6f '
                                   'delta=%.7f' % (_y, _z, _delta))
            if _nor.x < 0.0:
                _nor = -_nor
            _nx = float(_nor.normalized().x)
            _stats['min_nx'] = min(_stats['min_nx'], _nx)
            if _nx < 0.50:
                raise RuntimeError('shoulder normal is too oblique: %.3f' % _nx)
            _stats['min_hit_x'] = min(_stats['min_hit_x'], float(_loc.x))
            _stats['max_hit_x'] = max(_stats['max_hit_x'], float(_loc.x))
            return _loc

        # Geometry constants measured from this exact mesh, then carried by the
        # load-dependent world Z.  No fixed post-load height is assumed.
        _half_w = 0.0520
        _z_top_off = 0.0235       # crest of dark insert down to new band top
        _band_h = 0.0125
        _nj, _nk = 25, 9
        _edge_lift = 0.00032
        _bulge = 0.00074
        _bury = 0.00022
        _thread_rz = 0.00066
        _thread_rx = 0.00056
        _thread_rise = 0.68
        _dash_len = 0.0042
        _dash_pitch = 0.0071
        _thread_margin = 0.0070
        _rows_from_edge = 0.0026
        _radial = 8
        _ring_t = (-1.0, -0.8, -0.55, -0.3, 0.0, 0.3, 0.55, 0.8, 1.0)
        _ring_rs = (0.38, 0.72, 0.92, 1.0, 1.0, 1.0, 0.92, 0.72, 0.38)

        def _lift(_u, _v):
            _u = min(1.0, max(0.0, float(_u)))
            _v = min(1.0, max(0.0, float(_v)))
            _su = math.sin(math.pi * _u)
            _sv = math.sin(math.pi * _v)
            return _edge_lift + _bulge * (_su ** 0.45) * (_sv ** 0.65)

        _specs = []
        _anchor_log = []
        for _side in (1, -1):
            _side_vids = [_vi for _vi in _dark_vids
                          if _side * _pts[_vi].y > 0.15 and
                          _pts[_vi].z > _zmax - 0.16]
            if len(_side_vids) < 12:
                raise RuntimeError('shoulder vertices not found on side %d' % _side)
            _ys = [_pts[_vi].y for _vi in _side_vids]
            _yc = 0.5 * (min(_ys) + max(_ys))
            if not (0.25 < abs(_yc) < 0.50):
                raise RuntimeError('unexpected seat centre y %.4f' % _yc)
            _zt = _zmax - _z_top_off
            _zb = _zt - _band_h
            _yl = _yc - _half_w
            _yr = _yc + _half_w

            # --- padded insert: all coordinates are ray hits on original
            # dark leather, offset in +X by a smooth, doubly curved pillow.
            _tvs = []
            _bvs = []
            for _k in range(_nk):
                _v = float(_k) / float(_nk - 1)
                _z = _zb + _band_h * _v
                for _i in range(_nj):
                    _u = float(_i) / float(_nj - 1)
                    _y = _yl + 2.0 * _half_w * _u
                    _h = _hit(_y, _z)
                    _l = _lift(_u, _v)
                    _tvs.append((float(_h.x + _l), _y, _z))
                    _bvs.append((float(_h.x - _bury), _y, _z))
            _nf = len(_tvs)
            _bv = _tvs + _bvs
            _bf = []
            _top_face_count = (_nk - 1) * (_nj - 1)
            for _k in range(_nk - 1):
                for _i in range(_nj - 1):
                    _a = _k * _nj + _i
                    _bf.append((_a, _a + 1, _a + 1 + _nj, _a + _nj))
            for _k in range(_nk - 1):
                for _i in range(_nj - 1):
                    _a = _nf + _k * _nj + _i
                    _bf.append((_a, _a + _nj, _a + _nj + 1, _a + 1))
            # Four rim strips close the thin solid.  They are buried 0.22 mm
            # into the original leather, so there is no floating edge.
            for _i in range(_nj - 1):
                _bf.append((_i, _nf + _i, _nf + _i + 1, _i + 1))  # low-z rim
                _e = (_nk - 1) * _nj + _i
                _bf.append((_e, _e + 1, _nf + _e + 1, _nf + _e))  # high-z rim
            for _k in range(_nk - 1):
                _a = _k * _nj
                _bf.append((_a, _a + _nj, _nf + _a + _nj, _nf + _a))  # left rim
                _e = _a + _nj - 1
                _bf.append((_e, _nf + _e, _nf + _e + _nj, _e + _nj))  # right rim

            # --- discontinuous top-stitch rows, one near each band edge.
            _tv = []
            _tf = []
            _span = 2.0 * (_half_w - _thread_margin)
            _nd = int(round((_span - _dash_len) / _dash_pitch)) + 1
            if _nd < 3:
                raise RuntimeError('too few stitches')
            _pitch = (_span - _dash_len) / float(_nd - 1)
            _rows = (_zb + _rows_from_edge, _zt - _rows_from_edge)
            for _zr in _rows:
                _v = (_zr - _zb) / _band_h
                for _j in range(_nd):
                    _cy = _yc - _span * 0.5 + _dash_len * 0.5 + _pitch * _j
                    _base = len(_tv)
                    _rbase = _base
                    _first_cx = None
                    _last_cx = None
                    for _ri, (_t, _rs) in enumerate(zip(_ring_t, _ring_rs)):
                        _yy = _cy + 0.5 * _dash_len * _t
                        _h = _hit(_yy, _zr)
                        _u = (_yy - _yl) / (2.0 * _half_w)
                        _cx = float(_h.x) + _lift(_u, _v) + _thread_rx * _thread_rise
                        if _ri == 0:
                            _first_cx = _cx
                        if _ri == len(_ring_t) - 1:
                            _last_cx = _cx
                        _rrx = _thread_rx * _rs
                        _rrz = _thread_rz * _rs
                        for _q in range(_radial):
                            _ang = 2.0 * math.pi * float(_q) / float(_radial)
                            _tv.append((_cx + _rrx * math.sin(_ang),
                                        _yy,
                                        _zr + _rrz * math.cos(_ang)))
                    _nring = len(_ring_t)
                    for _ri in range(_nring - 1):
                        _ra = _rbase + _ri * _radial
                        _rb = _ra + _radial
                        for _q in range(_radial):
                            _qn = (_q + 1) % _radial
                            _tf.append((_ra + _q, _ra + _qn,
                                        _rb + _qn, _rb + _q))
                    _tip0 = len(_tv)
                    _tv.append((_first_cx, _cy - 0.5 * _dash_len - 0.00016, _zr))
                    _tip1 = len(_tv)
                    _tv.append((_last_cx, _cy + 0.5 * _dash_len + 0.00016, _zr))
                    _rfirst = _rbase
                    _rlast = _rbase + (_nring - 1) * _radial
                    for _q in range(_radial):
                        _qn = (_q + 1) % _radial
                        _tf.append((_tip0, _rfirst + _qn, _rfirst + _q))
                        _tf.append((_tip1, _rlast + _q, _rlast + _qn))

            _specs.append({
                'side': _side, 'yc': float(_yc), 'zt': float(_zt),
                'zb': float(_zb), 'band_v': _bv, 'band_f': _bf,
                'band_smooth': _top_face_count,
                'thread_v': _tv, 'thread_f': _tf,
                'nd': int(_nd), 'rows': 2,
            })
            _anchor_log.append(
                '%s y=%.4f z=%.4f..%.4f x=%.4f..%.4f stitches=%d'
                % ('L' if _side > 0 else 'R', _yc, _zb, _zt,
                   _stats['min_hit_x'], _stats['max_hit_x'], _nd * 2))

        # Check the pass-index contract before creating any new datablock.
        for _name, _old in _pi_snapshot.items():
            _mm = bpy.data.materials.get(_name)
            if _mm is None or int(_mm.pass_index) != _old:
                raise RuntimeError('original material pass_index changed: ' + _name)

        _mat_band = material(
            'R11 shoulder inset graphite weave',
            (0.060, 0.054, 0.048), 0.45, 0.0, 0.05, 37)
        _mat_thread = material(
            'R11 shoulder topstitch warm grey',
            (0.145, 0.124, 0.100), 0.59, 0.0, 0.0, 38)

        # Fine woven/filled micro-relief on the new layer only.  Its shader has
        # no dependency on an image/UV, so it is valid on the generated quad
        # grid.  Existing seat shaders are left untouched.
        _p = principled(_mat_band)
        if _p is not None:
            for _key, _val in (('Sheen Weight', 0.16), ('Sheen Roughness', 0.52)):
                _sock = _p.inputs.get(_key)
                if _sock is not None and not _sock.is_linked:
                    _sock.default_value = _val
            _nt = _mat_band.node_tree
            _ns = _nt.nodes
            _lk = _nt.links
            _geo = _ns.new('ShaderNodeNewGeometry')
            _noi = _ns.new('ShaderNodeTexNoise')
            _noi.inputs['Scale'].default_value = 1050.0
            _noi.inputs['Detail'].default_value = 2.0
            _noi.inputs['Roughness'].default_value = 0.62
            _lk.new(_geo.outputs['Position'], _noi.inputs['Vector'])
            _bump = _ns.new('ShaderNodeBump')
            _bump.inputs['Strength'].default_value = 0.17
            _bump.inputs['Distance'].default_value = 0.00009
            _lk.new(_noi.outputs['Fac'], _bump.inputs['Height'])
            _nrm = _p.inputs.get('Normal')
            if _nrm is not None:
                if _nrm.is_linked:
                    _lk.new(_nrm.links[0].from_socket, _bump.inputs['Normal'])
                _lk.new(_bump.outputs['Normal'], _nrm)
        _p = principled(_mat_thread)
        if _p is not None:
            _sock = _p.inputs.get('Sheen Weight')
            if _sock is not None and not _sock.is_linked:
                _sock.default_value = 0.10

        _made = []
        try:
            for _sp in _specs:
                _tag = 'L' if _sp['side'] > 0 else 'R'
                for _kind, _vs, _fs, _mat, _sm in (
                        ('padded insert', _sp['band_v'], _sp['band_f'],
                         _mat_band, _sp['band_smooth']),
                        ('topstitch', _sp['thread_v'], _sp['thread_f'],
                         _mat_thread, None)):
                    _nm = 'R11 shoulder %s %s' % (_kind, _tag)
                    _m = bpy.data.meshes.new(_nm)
                    _m.from_pydata([tuple(float(_c) for _c in _v) for _v in _vs],
                                   [], [tuple(int(_q) for _q in _f) for _f in _fs])
                    _m.update(calc_edges=True)
                    _m.materials.append(_mat)
                    for _pi, _poly in enumerate(_m.polygons):
                        _poly.use_smooth = (_sm is None or _pi < _sm)
                    _ob = bpy.data.objects.new(_nm, _m)
                    _ob.pass_index = int(_coach.pass_index)
                    _scene.collection.objects.link(_ob)
                    _made.append(_ob)
            bpy.context.view_layer.update()
        except Exception:
            for _ob in _made:
                try:
                    bpy.data.objects.remove(_ob, do_unlink=True)
                except Exception:
                    pass
            raise

        # Final contract and topology audit on the actual new datablocks.
        for _name, _old in _pi_snapshot.items():
            _mm = bpy.data.materials.get(_name)
            if _mm is None or int(_mm.pass_index) != _old:
                raise RuntimeError('pass_index audit failed: ' + _name)
        if int(_mat_band.pass_index) != 37 or int(_mat_thread.pass_index) != 38:
            raise RuntimeError('new detail material pass indices were altered')
        if len(_made) != 4:
            raise RuntimeError('wrong generated object count')
        _n_band_v = sum(len(s['band_v']) for s in _specs)
        _n_thread_v = sum(len(s['thread_v']) for s in _specs)
        _n_quads = sum(len(s['band_f']) for s in _specs)
        _n_thread_f = sum(len(s['thread_f']) for s in _specs)
        _scene['p1r11_cabin_detail_v1'] = 1
        _scene['p1r11_cabin_detail'] = (
            'ok seats=2 band_rows=2 stitches=52 rays=%d max_occlusion_delta_m=%.8f '
            'min_normal_x=%.3f insert_pi=37 thread_pi=38'
            % (_stats['rays'], _stats['max_all_delta'], _stats['min_nx']))
        print('P1-R11-CABIN anchors %s' % ' | '.join(_anchor_log), flush=True)
        print('P1-R11-CABIN mesh band_quads=%d thread_faces=%d band_verts=%d '
              'thread_verts=%d ray_samples=%d max_occlusion_delta_m=%.8f '
              'min_normal_x=%.3f orig_pi_dark=%d/%d/%d unchanged=%s'
              % (_n_quads, _n_thread_f, _n_band_v, _n_thread_v,
                 _stats['rays'], _stats['max_all_delta'], _stats['min_nx'],
                 _orig_dark_pi, _orig_white_pi, _orig_thread_pi, 'yes'),
              flush=True)
    except Exception as _exc:
        _skip('%s: %s' % (type(_exc).__name__, _exc))
        import traceback as _tb
        _tb.print_exc()
        return


_p1r11_cabin_detail()
del _p1r11_cabin_detail
