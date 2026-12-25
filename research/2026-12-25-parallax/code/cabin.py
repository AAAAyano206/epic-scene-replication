"""P1-R7-CABIN: restraint-first cabin leather / steering / dashboard / tail materials.

Executed by rig6.py (edition >= 5) after finish.py, contact-load.py and the
owner's tyre/paint scripts, before the world is built.  It only edits shader
node trees of explicitly named, original cabin and rear-exterior materials.
It never moves vertices, never creates geometry or text, never touches glass,
paint, wheel/tyre materials, camera data or any exterior black/lighting
materials (Gloss_Black, Black_Parts, Chrome_0, Glass_Parts, lights).

All names introduced here are prefixed _p1r7_ so the caller's variables and
functions are left intact.  No network, no image files, no external assets.
"""
def _p1r7_cabin_apply(_p1r7_scene, _p1r7_meshes):
    import bpy as _B
    import traceback as _traceback

    if _p1r7_scene.get("p1r7_cabin_v1"):
        print("P1-R7-CABIN already applied; skipped")
        return
    _p1r7_scene["p1r7_cabin_v1"] = 1

    _materials = _B.data.materials
    _report = {"leather": [], "thread": [], "alcantara": [], "exhaust": [],
               "grille": [], "badge": [], "skipped": [], "errors": []}

    # ------------------------------------------------------------------ nodes
    def _bsdf(_mat):
        if _mat is None or _mat.node_tree is None:
            return None
        for _n in _mat.node_tree.nodes:
            if _n.type == "BSDF_PRINCIPLED":
                return _n
        return None

    def _pos(_nt, _links):
        _g = _nt.nodes.new("ShaderNodeNewGeometry")
        return _g.outputs["Position"]

    def _noise(_nt, _links, _pos_src, _scale, _detail=2.0, _rough=0.5):
        _n = _nt.nodes.new("ShaderNodeTexNoise")
        _n.inputs["Scale"].default_value = float(_scale)
        _n.inputs["Detail"].default_value = float(_detail)
        _n.inputs["Roughness"].default_value = float(_rough)
        _links.new(_pos_src, _n.inputs["Vector"])
        return _n

    def _mixrgb(_nt, _blend):
        # ShaderNodeMixRGB still exists in 4.5; the fallback also works on 4.x.
        try:
            _n = _nt.nodes.new("ShaderNodeMixRGB")
            _n.blend_type = _blend
            return _n, _n.inputs[0], _n.inputs[1], _n.inputs[2], _n.outputs[0]
        except Exception:
            _n = _nt.nodes.new("ShaderNodeMix")
            _n.data_type = "RGBA"
            _n.blend_type = _blend
            return _n, _n.inputs[0], _n.inputs[6], _n.inputs[7], _n.outputs[2]

    def _bump(_nt, _links, _p, _height, _strength, _distance):
        _b = _nt.nodes.new("ShaderNodeBump")
        _b.inputs["Strength"].default_value = float(_strength)
        _b.inputs["Distance"].default_value = float(_distance)
        _links.new(_height, _b.inputs["Height"])
        _nrm = _p.inputs.get("Normal")
        if _nrm is None:
            return
        if _nrm.is_linked:
            _links.new(_nrm.links[0].from_socket, _b.inputs["Normal"])
        _links.new(_b.outputs["Normal"], _nrm)

    def _base_source(_nt, _p):
        _base = _p.inputs.get("Base Color")
        if _base is None:
            return None, None
        if _base.is_linked:
            return _base.links[0].from_socket, _base
        _rgb = _nt.nodes.new("ShaderNodeRGB")
        _rgb.outputs[0].default_value = tuple(_base.default_value)
        return _rgb.outputs[0], _base

    def _tint(_nt, _links, _p, _scale, _strength):
        # Only for flat-coloured (calibrated) leather: low-frequency mottling.
        _base = _p.inputs.get("Base Color")
        if _base is None or _base.is_linked:
            return False
        _src, _base = _base_source(_nt, _p)
        _n = _noise(_nt, _links, _pos(_nt, _links), _scale, 2.0, 0.55)
        _ramp = _nt.nodes.new("ShaderNodeValToRGB")
        _e = _ramp.color_ramp.elements
        _e[0].position = 0.28
        _e[0].color = (1.0 - _strength, 1.0 - _strength, 1.0 - _strength, 1.0)
        _e[1].position = 0.72
        _e[1].color = (1.0, 1.0, 1.0, 1.0)
        _links.new(_n.outputs["Fac"], _ramp.inputs["Fac"])
        _mix, _fac, _a, _b, _out = _mixrgb(_nt, "MULTIPLY")
        _fac.default_value = 1.0
        _links.new(_src, _a)
        _links.new(_ramp.outputs["Color"], _b)
        _links.new(_out, _base)
        return True

    def _rough_var(_nt, _links, _p, _scale, _delta):
        _r = _p.inputs.get("Roughness")
        if _r is None or _r.is_linked:
            return False
        _base = float(_r.default_value)
        _n = _noise(_nt, _links, _pos(_nt, _links), _scale, 2.0, 0.55)
        _mr = _nt.nodes.new("ShaderNodeMapRange")
        _mr.clamp = True
        _mr.inputs["From Min"].default_value = 0.22
        _mr.inputs["From Max"].default_value = 0.78
        _mr.inputs["To Min"].default_value = max(0.18, _base - _delta)
        _mr.inputs["To Max"].default_value = min(0.78, _base + _delta)
        _links.new(_n.outputs["Fac"], _mr.inputs["Value"])
        _links.new(_mr.outputs[0], _r)
        return True

    def _perforate(_nt, _links, _p, _scale=250.0, _hole=0.13):
        # 3D F1 cells give ~1 mm round perforations at ~4 mm pitch in metres.
        _v = _nt.nodes.new("ShaderNodeTexVoronoi")
        try:
            _v.voronoi_dimensions = "3D"
            _v.feature = "F1"
            _v.distance = "EUCLIDEAN"
        except Exception:
            pass
        _v.inputs["Scale"].default_value = float(_scale)
        _links.new(_pos(_nt, _links), _v.inputs["Vector"])
        _ramp = _nt.nodes.new("ShaderNodeValToRGB")
        _e = _ramp.color_ramp.elements
        _e[0].position = _hole
        _e[0].color = (0.42, 0.42, 0.42, 1.0)   # dark hole, not pure black
        _e[1].position = _hole + 0.055
        _e[1].color = (1.0, 1.0, 1.0, 1.0)
        _links.new(_v.outputs["Distance"], _ramp.inputs["Fac"])
        _src, _base = _base_source(_nt, _p)
        if _base is not None:
            _mix, _fac, _a, _b, _out = _mixrgb(_nt, "MULTIPLY")
            _fac.default_value = 1.0
            _links.new(_src, _a)
            _links.new(_ramp.outputs["Color"], _b)
            _links.new(_out, _base)
        # Recess the holes with a shallow bump; chains onto any existing bump.
        _inv = _nt.nodes.new("ShaderNodeMath")
        _inv.operation = "SUBTRACT"
        _inv.inputs[0].default_value = 1.0
        _links.new(_ramp.outputs["Color"], _inv.inputs[1])
        _bump(_nt, _links, _p, _inv.outputs[0], 0.30, 0.00042)

    # -------------------------------------------------------------- materials
    def _do_leather(_name, _perforated, _add_grain, _tint_amt, _rough_delta,
                    _grain_strength=0.24, _grain_dist=0.00017, _grain_scale=460.0):
        _m = _materials.get(_name)
        _p = _bsdf(_m)
        if _p is None:
            _report["skipped"].append(_name)
            return
        _nt = _m.node_tree
        _lk = _nt.links
        if _tint_amt > 0.0:
            _tint(_nt, _lk, _p, 36.0, _tint_amt)
        if _add_grain:
            _n = _noise(_nt, _lk, _pos(_nt, _lk), _grain_scale, 2.5, 0.55)
            _bump(_nt, _lk, _p, _n.outputs["Fac"], _grain_strength, _grain_dist)
        if _perforated:
            _perforate(_nt, _lk, _p)
        _rough_var(_nt, _lk, _p, 47.0, _rough_delta)
        _report["leather"].append(_name)

    # Seat inserts: flat cal leather after scene.py; parts.py already added the
    # 412-scale micro bump.  Add only perforation, subtle mottling and sheen.
    _do_leather("Meshesleatherdark20011_diff", True, False, 0.10, 0.060)
    # Pale inset leather after scene.py's calibration; no perforation.
    _do_leather("Meshesleatherwht1_diff", False, False, 0.08, 0.050)
    # Original textured leather bolsters / trim: keep texture, add fine grain.
    for _n in ("Meshesleatherdarkdif0021_diff", "Meshesleatherdarkdif0011_diff",
               "Meshesleatherdarkdif0031_diff"):
        _do_leather(_n, False, True, 0.0, 0.060)
    # Steering hub leather is smooth and small: lighter grain only.
    for _n in ("Meshesleatherdarkdif1_diff", "Meshesleatherdark21_diff"):
        _do_leather(_n, False, True, 0.0, 0.045,
                    _grain_strength=0.16, _grain_dist=0.00010, _grain_scale=520.0)

    # Red contrast thread: fibrous micro bump + roughness jitter, no recolour.
    try:
        _m = _materials.get("MeshesstitchingCust1_diff")
        _p = _bsdf(_m)
        if _p is not None:
            _nt = _m.node_tree
            _lk = _nt.links
            _n = _noise(_nt, _lk, _pos(_nt, _lk), 1250.0, 2.5, 0.6)
            _bump(_nt, _lk, _p, _n.outputs["Fac"], 0.22, 0.00009)
            _rough_var(_nt, _lk, _p, 260.0, 0.050)
            _report["thread"].append("MeshesstitchingCust1_diff")
        else:
            _report["skipped"].append("MeshesstitchingCust1_diff")
    except Exception as _exc:
        _report["errors"].append("stitching: " + repr(_exc))

    # ------------------------------------------------- alcantara / dash / floor
    def _do_alcantara(_name, _sheen, _strength, _dist, _grain_scale,
                      _rough_delta, _rough_scale):
        _m = _materials.get(_name)
        _p = _bsdf(_m)
        if _p is None:
            _report["skipped"].append(_name)
            return
        _nt = _m.node_tree
        _lk = _nt.links
        _n = _noise(_nt, _lk, _pos(_nt, _lk), _grain_scale, 3.0, 0.6)
        _bump(_nt, _lk, _p, _n.outputs["Fac"], _strength, _dist)
        _rough_var(_nt, _lk, _p, _rough_scale, _rough_delta)
        _sw = _p.inputs.get("Sheen Weight")
        if _sw is not None and not _sw.is_linked:
            _sw.default_value = max(float(_sw.default_value), float(_sheen))
        _sr = _p.inputs.get("Sheen Roughness")
        if _sr is not None and not _sr.is_linked:
            _sr.default_value = 0.52
        _report["alcantara"].append(_name)

    try:
        # Steering rim (finish.py already set its calibrated flat colour).
        _do_alcantara("Meshesalcnt0011_diff", 0.16, 0.15, 0.000075, 1350.0,
                      0.052, 78.0)
        # Alcantara dashboard / upper door surfaces and suede headliner.
        _do_alcantara("Meshesalcnt0021_diff", 0.09, 0.12, 0.000070, 1300.0,
                      0.045, 64.0)
        _do_alcantara("Meshessuedeblack1_diff", 0.11, 0.13, 0.000080, 1150.0,
                      0.048, 58.0)
        # Alcantara carpet/floor trim: slightly coarser, no sheen peak.
        _do_alcantara("Meshesalcntcust11_diff", 0.04, 0.12, 0.00016, 840.0,
                      0.050, 52.0)
    except Exception as _exc:
        _report["errors"].append("alcantara: " + repr(_exc))

    # ------------------------------------------------------------ exhaust heat
    def _heat_ramp(_nt, _links, _p, _n_stops):
        # t = 1 at the rolled tip, 0 in the tailpipe.  Axial only: independent
        # of the 12 mm body drop and of the wheel contact deformation.
        _pos_src = _pos(_nt, _links)
        _sep = _nt.nodes.new("ShaderNodeSeparateXYZ")
        _links.new(_pos_src, _sep.inputs[0])
        _mr = _nt.nodes.new("ShaderNodeMapRange")
        _mr.clamp = True
        _mr.inputs["From Min"].default_value = -2.215
        _mr.inputs["From Max"].default_value = -2.085
        _mr.inputs["To Min"].default_value = 1.0
        _mr.inputs["To Max"].default_value = 0.0
        _links.new(_sep.outputs["X"], _mr.inputs["Value"])
        # low-frequency mottling so the oxidation bands are not perfect rings
        _n = _noise(_nt, _links, _pos_src, 55.0, 3.0, 0.6)
        _mul = _nt.nodes.new("ShaderNodeMath")
        _mul.operation = "MULTIPLY"
        _mul.inputs[1].default_value = 0.12
        _links.new(_n.outputs["Fac"], _mul.inputs[0])
        _add = _nt.nodes.new("ShaderNodeMath")
        _add.operation = "ADD"
        _links.new(_mr.outputs[0], _add.inputs[0])
        _links.new(_mul.outputs[0], _add.inputs[1])
        _ramp = _nt.nodes.new("ShaderNodeValToRGB")
        _els = _ramp.color_ramp.elements
        _stops = [(0.00, (0.022, 0.020, 0.018)),
                  (0.20, (0.060, 0.044, 0.028)),
                  (0.40, (0.092, 0.060, 0.028)),
                  (0.58, (0.046, 0.029, 0.060)),
                  (0.76, (0.022, 0.038, 0.072)),
                  (0.90, (0.052, 0.058, 0.068)),
                  (1.00, (0.115, 0.108, 0.096))]
        _els[0].position = _stops[0][0]
        _els[0].color = (*_stops[0][1], 1.0)
        _els[1].position = _stops[-1][0]
        _els[1].color = (*_stops[-1][1], 1.0)
        for _sp, _col in _stops[1:-1]:
            _e = _els.new(_sp)
            _e.color = (*_col, 1.0)
        _links.new(_add.outputs[0], _ramp.inputs["Fac"])
        return _pos_src, _mr.outputs[0], _ramp.outputs["Color"]

    try:
        _m = _materials.get("Heat discolored steel")
        _p = _bsdf(_m)
        if _p is not None:
            _nt = _m.node_tree
            _lk = _nt.links
            _pos_src, _t_sock, _col_sock = _heat_ramp(_nt, _lk, _p, 7)
            _base = _p.inputs.get("Base Color")
            for _l in list(_base.links):
                _lk.remove(_l)
            _lk.new(_col_sock, _base)
            _r = _p.inputs.get("Roughness")
            if _r is not None and not _r.is_linked:
                _rm = _nt.nodes.new("ShaderNodeMapRange")
                _rm.clamp = True
                _rm.inputs["From Min"].default_value = 0.0
                _rm.inputs["From Max"].default_value = 1.0
                _rm.inputs["To Min"].default_value = 0.58
                _rm.inputs["To Max"].default_value = 0.40
                _lk.new(_t_sock, _rm.inputs["Value"])
                _lk.new(_rm.outputs[0], _r)
            _n = _noise(_nt, _lk, _pos_src, 780.0, 2.5, 0.55)
            _bump(_nt, _lk, _p, _n.outputs["Fac"], 0.18, 0.00007)
            _report["exhaust"].append("Heat discolored steel")
        else:
            _report["skipped"].append("Heat discolored steel")

        # Rolled stainless lip: faint straw/blue at the very edge plus jitter.
        _m = _materials.get("Brushed steel")
        _p = _bsdf(_m)
        if _p is not None:
            _nt = _m.node_tree
            _lk = _nt.links
            _pos_src = _pos(_nt, _lk)
            _sep = _nt.nodes.new("ShaderNodeSeparateXYZ")
            _lk.new(_pos_src, _sep.inputs[0])
            _mr = _nt.nodes.new("ShaderNodeMapRange")
            _mr.clamp = True
            _mr.inputs["From Min"].default_value = -2.215
            _mr.inputs["From Max"].default_value = -2.100
            _mr.inputs["To Min"].default_value = 0.26
            _mr.inputs["To Max"].default_value = 0.0
            _lk.new(_sep.outputs["X"], _mr.inputs["Value"])
            _src, _base = _base_source(_nt, _p)
            if _base is not None:
                _mix, _fac, _a, _b, _out = _mixrgb(_nt, "MIX")
                _lk.new(_src, _a)
                _b.default_value = (0.36, 0.24, 0.13, 1.0)
                _lk.new(_mr.outputs[0], _fac)
                _lk.new(_out, _base)
            _n = _noise(_nt, _lk, _pos_src, 1500.0, 2.5, 0.55)
            _bump(_nt, _lk, _p, _n.outputs["Fac"], 0.16, 0.00006)
            _rough_var(_nt, _lk, _p, 170.0, 0.045)
            _report["exhaust"].append("Brushed steel")
        else:
            _report["skipped"].append("Brushed steel")
    except Exception as _exc:
        _report["errors"].append("exhaust: " + repr(_exc))

    # --------------------------------------------------- rear grille / badge
    def _rear_only(_name):
        # Guard: every polygon using this material must sit in the rear half.
        _seen = False
        for _o in _p1r7_meshes:
            if getattr(_o, "type", None) != "MESH" or getattr(_o, "data", None) is None:
                continue
            _idxs = {_i for _i, _s in enumerate(_o.material_slots)
                     if _s.material is not None and _s.material.name == _name}
            if not _idxs:
                continue
            _seen = True
            for _f in _o.data.polygons:
                if _f.material_index in _idxs:
                    if (_o.matrix_world @ _f.center).x > -1.50:
                        return False
        return _seen

    def _do_grille(_name, _metal, _rough, _bump_scale, _strength, _dist):
        if not _rear_only(_name):
            _report["skipped"].append(_name + " (not rear-only)")
            return
        _m = _materials.get(_name)
        _p = _bsdf(_m)
        if _p is None:
            _report["skipped"].append(_name)
            return
        _nt = _m.node_tree
        _lk = _nt.links
        _met = _p.inputs.get("Metallic")
        if _met is not None and not _met.is_linked:
            _met.default_value = float(_metal)
        _r = _p.inputs.get("Roughness")
        if _r is not None and not _r.is_linked:
            _r.default_value = float(_rough)
        _rough_var(_nt, _lk, _p, 29.0, 0.055)
        _n = _noise(_nt, _lk, _pos(_nt, _lk), _bump_scale, 2.5, 0.55)
        _bump(_nt, _lk, _p, _n.outputs["Fac"], _strength, _dist)
        _report["grille"].append(_name)

    try:
        # Rear honeycomb bumper panel (alpha-blended: Alpha is never touched).
        _do_grille("Meshesgrille6diff1_diff", 0.28, 0.34, 980.0, 0.20, 0.00013)
        # Dark centre honeycomb behind the exhaust/badge bar.
        _do_grille("Meshesgrille2diff1_diff", 0.34, 0.37, 980.0, 0.20, 0.00013)
    except Exception as _exc:
        _report["errors"].append("grille: " + repr(_exc))

    try:
        _name = "Meshesperformantespyderbadgediff1_diff"
        if _rear_only(_name):
            _m = _materials.get(_name)
            _p = _bsdf(_m)
            if _p is not None:
                for _k, _v in (("Metallic", 0.82), ("Roughness", 0.21)):
                    _s = _p.inputs.get(_k)
                    if _s is not None and not _s.is_linked:
                        _s.default_value = _v
                _report["badge"].append(_name)
            else:
                _report["skipped"].append(_name)
        else:
            _report["skipped"].append(_name + " (not rear-only)")
    except Exception as _exc:
        _report["errors"].append("badge: " + repr(_exc))

    # ---------------------------------------------------------------- summary
    print("P1-R7-CABIN leather=" + ",".join(_report["leather"]))
    print("P1-R7-CABIN thread=" + ",".join(_report["thread"]))
    print("P1-R7-CABIN alcantara=" + ",".join(_report["alcantara"]))
    print("P1-R7-CABIN exhaust=" + ",".join(_report["exhaust"]))
    print("P1-R7-CABIN grille=" + ",".join(_report["grille"]))
    print("P1-R7-CABIN badge=" + ",".join(_report["badge"]))
    if _report["skipped"]:
        print("P1-R7-CABIN skipped=" + ",".join(_report["skipped"]))
    if _report["errors"]:
        print("P1-R7-CABIN errors=" + " | ".join(_report["errors"]))
    try:
        _p1r7_scene["p1r7_cabin_summary"] = (
            "leather=%d thread=%d alcantara=%d exhaust=%d grille=%d badge=%d skipped=%d errors=%d"
            % (len(_report["leather"]), len(_report["thread"]),
               len(_report["alcantara"]), len(_report["exhaust"]),
               len(_report["grille"]), len(_report["badge"]),
               len(_report["skipped"]), len(_report["errors"])))
    except Exception:
        pass


try:
    _p1r7_cabin_apply(sc, meshes)
except Exception:
    import traceback as _p1r7_traceback
    _p1r7_traceback.print_exc()
    print("P1-R7-CABIN FAILED but render continues")
