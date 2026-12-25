"""PRISM-LIGHT: physical glazing response plus a restrained leather sheen.

Run by exec after scene11.py's mould stages and before ``world=sc.world=``.
The existing window materials, mesh coordinates, material indices, pass
indices and object transforms are never changed.  Only shader node trees are
edited.  The world is intentionally not read or created here: the single
Glossy BSDF added to each pane reflects the scene's existing shared world.

Optional input: here.parent/glass.json with
    {"front_gain": 1.0, "side_gain": 1.0, "control": false}
Missing or malformed input falls back to the two documented defaults.
"""


def _prism17_light():
    from pathlib import Path
    from collections import Counter
    import json
    import math

    _p17_prefix = "P17_LIGHT_"
    _p17_defaults = {"front_gain": 1.0, "side_gain": 1.0}
    _p17_ior = 1.52
    _p17_thickness_m = 0.00076          # nominal laminated interlayer, metres
    _p17_rough_default = 0.026
    _p17_gain_lo = 0.002
    _p17_gain_hi = 1.0
    _p17_od = {                         # prior per-channel normal-incidence OD
        "front": (0.073, 0.036, 0.049),
        "side": (0.215, 0.131, 0.155),
    }
    _p17_sheen = {
        # Seat inserts targeted by seat-tone.py / cabin.py; values are modest
        # Principled sheen lobes, not emission or added lights.
        "Meshesleatherdark20011_diff": {"weight": 0.26, "rough": 0.42},
        "Meshesleatherwht1_diff": {"weight": 0.16, "rough": 0.42},
    }

    _p17_input = Path(here).parent / (("glass-"+glass17+".json") if glass17 else "glass.json")
    _p17_raw = {}
    _p17_parse_error = None
    try:
        if _p17_input.is_file():
            _p17_obj = json.loads(_p17_input.read_text(encoding="utf-8"))
            if isinstance(_p17_obj, dict):
                _p17_raw = _p17_obj
            else:
                _p17_parse_error = "top-level JSON is not an object"
        else:
            _p17_parse_error = "file missing"
    except Exception as exc:
        _p17_parse_error = type(exc).__name__ + ": " + str(exc)

    _p17_fallback = []

    def _p17_gain(key):
        _p17_default = _p17_defaults[key]
        _p17_v = _p17_raw.get(key, _p17_default)
        try:
            _p17_v = float(_p17_v)
        except Exception:
            _p17_fallback.append(key + ": not numeric; default used")
            return _p17_default, _p17_default
        if not math.isfinite(_p17_v):
            _p17_fallback.append(key + ": non-finite; default used")
            return _p17_default, _p17_default
        _p17_applied = max(_p17_gain_lo, min(_p17_gain_hi, _p17_v))
        if abs(_p17_applied - _p17_v) > 1e-12:
            _p17_fallback.append(key + ": clamped to allowed gain range")
        return _p17_v, _p17_applied

    _p17_requested_front, _p17_front = _p17_gain("front_gain")
    _p17_requested_side, _p17_side = _p17_gain("side_gain")
    _p17_control_value = _p17_raw.get("control", False)
    _p17_control = _p17_control_value is True or _p17_control_value in (1, "1", "true", "True")

    def _p17_material_key(mat):
        return int(mat.as_pointer())

    _p17_windows = {"side": [], "front": []}
    _p17_window_objects = {"side": "Object_273", "front": "Object_277"}
    _p17_window_ptr = {"side": set(), "front": set()}
    for _p17_kind, _p17_objname in _p17_window_objects.items():
        _p17_ob = bpy.data.objects.get(_p17_objname)
        if _p17_ob is None or _p17_ob.type != "MESH":
            raise RuntimeError("PRISM17-LIGHT missing window object " + _p17_objname)
        _p17_seen = set()
        for _p17_slot in _p17_ob.material_slots:
            _p17_mat = _p17_slot.material
            if _p17_mat is None or _p17_mat.node_tree is None:
                continue
            _p17_types = {_p17_n.type for _p17_n in _p17_mat.node_tree.nodes}
            if "BSDF_TRANSPARENT" not in _p17_types:
                continue
            if not ({"BSDF_GLOSSY", "BSDF_ANISOTROPIC", "BSDF_GLASS"} & _p17_types):
                continue
            _p17_ptr = _p17_material_key(_p17_mat)
            if _p17_ptr not in _p17_seen:
                _p17_seen.add(_p17_ptr)
                _p17_windows[_p17_kind].append(_p17_mat)
                _p17_window_ptr[_p17_kind].add(_p17_ptr)
        if not _p17_windows[_p17_kind]:
            raise RuntimeError("PRISM17-LIGHT no transmissive material on " + _p17_objname)
    if _p17_window_ptr["front"] & _p17_window_ptr["side"]:
        raise RuntimeError("PRISM17-LIGHT a window shader is shared by front and side; "
                           "front_gain/side_gain would be ambiguous")

    _p17_material_count = len(bpy.data.materials)
    _p17_pass_before = {m.name: int(m.pass_index) for m in bpy.data.materials}
    _p17_slots_before = {}
    for _p17_obname in _p17_window_objects.values():
        _p17_ob = bpy.data.objects[_p17_obname]
        _p17_slots_before[_p17_obname] = [
            _p17_slot.material.as_pointer() if _p17_slot.material else 0
            for _p17_slot in _p17_ob.material_slots
        ]

    def _p17_f(value):
        return round(float(value), 8)

    def _p17_measure(mat):
        _p17_ns = list(mat.node_tree.nodes)
        _p17_counts = Counter(_p17_n.type for _p17_n in _p17_ns)
        _p17_iors = []
        _p17_roughs = []
        _p17_math = []
        for _p17_n in _p17_ns:
            if _p17_n.type == "FRESNEL" and len(_p17_n.inputs):
                _p17_iors.append(_p17_f(_p17_n.inputs[0].default_value))
            if _p17_n.type in ("BSDF_GLOSSY", "BSDF_ANISOTROPIC"):
                for _p17_s in _p17_n.inputs:
                    if _p17_s.name == "Roughness":
                        _p17_roughs.append(_p17_f(_p17_s.default_value))
            if _p17_n.type == "MATH" and _p17_n.operation == "MULTIPLY":
                try:
                    if not _p17_n.inputs[1].is_linked:
                        _p17_math.append(_p17_f(_p17_n.inputs[1].default_value))
                except Exception:
                    pass
        return {
            "material": str(mat.name),
            "pass_index": int(mat.pass_index),
            "node_count": len(_p17_ns),
            "node_types": {str(k): int(v) for k, v in sorted(_p17_counts.items())},
            "legacy_fresnel_ior": sorted(set(_p17_iors)),
            "legacy_glossy_roughness": sorted(set(_p17_roughs)),
            "legacy_multiply_constants": _p17_math[:12],
            "link_count": len(mat.node_tree.links),
        }

    _p17_legacy = {
        "side": [_p17_measure(m) for m in _p17_windows["side"]],
        "front": [_p17_measure(m) for m in _p17_windows["front"]],
    }

    def _p17_normal_prediction(kind):
        # This is a closed-form audit of the node graph at normal incidence,
        # not a render measurement.  A(0)=exp(-OD) because alpha=OD/thickness.
        _p17_r0 = ((_p17_ior - 1.0) / (_p17_ior + 1.0)) ** 2
        _p17_rows = []
        for _p17_ch, _p17_depth in zip(("r", "g", "b"), _p17_od[kind]):
            _p17_a = math.exp(-_p17_depth)
            _p17_den = 1.0 - _p17_r0 * _p17_r0 * _p17_a * _p17_a
            _p17_rn = _p17_r0 + ((1.0 - _p17_r0) ** 2 * _p17_r0 *
                                 _p17_a * _p17_a) / _p17_den
            _p17_tn = ((1.0 - _p17_r0) ** 2 * _p17_a) / _p17_den
            _p17_rows.append({
                "channel": _p17_ch,
                "R_net": _p17_f(_p17_rn),
                "T_net": _p17_f(_p17_tn),
            })
        return {
            "single_interface_R0": _p17_f(_p17_r0),
            "per_channel": _p17_rows,
        }

    _p17_changes = []
    _p17_seat_report = []
    _p17_window_report = {"side": [], "front": []}

    def _p17_apply_window(mat, kind, gain):
        _p17_nt = mat.node_tree
        _p17_ns = _p17_nt.nodes
        _p17_lk = _p17_nt.links
        # Remove only nodes made by an earlier invocation of this same script.
        for _p17_n in list(_p17_ns):
            if _p17_n.name.startswith(_p17_prefix):
                _p17_ns.remove(_p17_n)
        _p17_old_nodes = len(_p17_ns)

        _p17_out = None
        for _p17_n in _p17_ns:
            if _p17_n.type == "OUTPUT_MATERIAL" and getattr(_p17_n, "is_active_output", False):
                _p17_out = _p17_n
                break
        if _p17_out is None:
            for _p17_n in _p17_ns:
                if _p17_n.type == "OUTPUT_MATERIAL":
                    _p17_out = _p17_n
                    break
        if _p17_out is None:
            raise RuntimeError("PRISM17-LIGHT no material output on " + mat.name)

        # Preserve the measured legacy glossy width; 0.026 is the fall-back.
        _p17_old_rough = None
        for _p17_n in _p17_ns:
            if _p17_n.type in ("BSDF_GLOSSY", "BSDF_ANISOTROPIC"):
                for _p17_s in _p17_n.inputs:
                    if _p17_s.name == "Roughness" and not _p17_s.is_linked:
                        try:
                            _p17_old_rough = float(_p17_s.default_value)
                        except Exception:
                            pass
        if _p17_old_rough is None:
            _p17_old_rough = _p17_rough_default
        _p17_rough = max(0.018, min(0.06, _p17_old_rough))

        def _p17_n(bl_id, label):
            _p17_node = _p17_ns.new(bl_id)
            _p17_node.name = _p17_prefix + label
            _p17_node.label = _p17_prefix + label
            return _p17_node

        def _p17_m(op, label, a, b=None, c=None):
            _p17_node = _p17_n("ShaderNodeMath", label)
            _p17_node.operation = op
            for _p17_i, _p17_v in enumerate((a, b, c)):
                if _p17_v is None:
                    continue
                if isinstance(_p17_v, (int, float)):
                    _p17_node.inputs[_p17_i].default_value = float(_p17_v)
                else:
                    _p17_lk.new(_p17_v, _p17_node.inputs[_p17_i])
            return _p17_node.outputs[0]

        # Incidence cosine from the unchanged surface normal and world-space
        # Incoming vector.  Absolute value also handles a back-facing pane.
        _p17_geo = _p17_n("ShaderNodeNewGeometry", "world_geometry")
        _p17_dot = _p17_n("ShaderNodeVectorMath", "view_dot_normal")
        _p17_dot.operation = "DOT_PRODUCT"
        _p17_lk.new(_p17_geo.outputs["Normal"], _p17_dot.inputs[0])
        _p17_lk.new(_p17_geo.outputs["Incoming"], _p17_dot.inputs[1])
        _p17_cos = _p17_m("ABSOLUTE", "cos_i_abs", _p17_dot.outputs["Value"])
        _p17_cos = _p17_m("MAXIMUM", "cos_i_floor", _p17_cos, 0.0001)
        _p17_cos = _p17_m("MINIMUM", "cos_i_ceiling", _p17_cos, 1.0)
        _p17_cos2 = _p17_m("MULTIPLY", "cos_i_sq", _p17_cos, _p17_cos)
        _p17_sin2_air = _p17_m("SUBTRACT", "sin_i_sq", 1.0, _p17_cos2)
        _p17_n2 = float(_p17_ior * _p17_ior)
        _p17_sin2_t = _p17_m("MULTIPLY", "snell_sin_t_sq", _p17_sin2_air, 1.0 / _p17_n2)
        _p17_sin2_t = _p17_m("MINIMUM", "snell_clamp", _p17_sin2_t, 0.999999)
        _p17_cos_t2 = _p17_m("SUBTRACT", "cos_t_sq", 1.0, _p17_sin2_t)
        _p17_cos_t = _p17_m("MAXIMUM", "cos_t_floor", _p17_cos_t2, 0.0)
        _p17_cos_t = _p17_m("SQRT", "cos_t", _p17_cos_t)
        _p17_cos_t = _p17_m("MAXIMUM", "cos_t_nonzero", _p17_cos_t, 0.0001)

        # Exact unpolarised Fresnel at the first air/glass interface.
        _p17_ncos = _p17_m("MULTIPLY", "n_cos_t", _p17_ior, _p17_cos_t)
        _p17_rs_num = _p17_m("SUBTRACT", "rs_numerator", _p17_cos, _p17_ncos)
        _p17_rs_den = _p17_m("ADD", "rs_denominator", _p17_cos, _p17_ncos)
        _p17_rs = _p17_m("DIVIDE", "rs", _p17_rs_num, _p17_rs_den)
        _p17_rs2 = _p17_m("MULTIPLY", "rs_sq", _p17_rs, _p17_rs)
        _p17_ncos_i = _p17_m("MULTIPLY", "n_cos_i", _p17_ior, _p17_cos)
        _p17_rp_num = _p17_m("SUBTRACT", "rp_numerator", _p17_ncos_i, _p17_cos_t)
        _p17_rp_den = _p17_m("ADD", "rp_denominator", _p17_ncos_i, _p17_cos_t)
        _p17_rp = _p17_m("DIVIDE", "rp", _p17_rp_num, _p17_rp_den)
        _p17_rp2 = _p17_m("MULTIPLY", "rp_sq", _p17_rp, _p17_rp)
        _p17_R = _p17_m("MULTIPLY", "interface_R", _p17_m("ADD", "rs_plus_rp", _p17_rs2, _p17_rp2), 0.5)
        _p17_R = _p17_m("MAXIMUM", "interface_R_floor", _p17_R, 0.0)
        _p17_R = _p17_m("MINIMUM", "interface_R_ceiling", _p17_R, 0.999)
        _p17_R2 = _p17_m("MULTIPLY", "interface_R_sq", _p17_R, _p17_R)

        # A ray crosses the absorber at the *refracted* path length t/cos(t).
        _p17_path = _p17_m("DIVIDE", "interlayer_path_m", _p17_thickness_m, _p17_cos_t)
        _p17_As = []
        _p17_Ts = []
        for _p17_ch, _p17_depth in zip(("r", "g", "b"), _p17_od[kind]):
            _p17_alpha = -math.log(math.exp(-_p17_depth)) / _p17_thickness_m
            _p17_tau = _p17_m("MULTIPLY", "tau_" + _p17_ch, _p17_path, _p17_alpha)
            _p17_a = _p17_m("EXPONENT", "interlayer_A_" + _p17_ch,
                            _p17_m("MULTIPLY", "neg_tau_" + _p17_ch, _p17_tau, -1.0))
            _p17_a2 = _p17_m("MULTIPLY", "interlayer_A2_" + _p17_ch, _p17_a, _p17_a)
            _p17_den = _p17_m("SUBTRACT", "den_" + _p17_ch,
                             1.0, _p17_m("MULTIPLY", "R2_A2_" + _p17_ch, _p17_R2, _p17_a2))
            _p17_den = _p17_m("MAXIMUM", "den_floor_" + _p17_ch, _p17_den, 0.000001)
            _p17_one_m_R = _p17_m("SUBTRACT", "one_minus_R_" + _p17_ch, 1.0, _p17_R)
            _p17_one_m_R2 = _p17_m("MULTIPLY", "one_minus_R_sq_" + _p17_ch, _p17_one_m_R, _p17_one_m_R)
            # Incoherent two-interface sum: R + (1-R)^2 R A^2 / (1-R^2 A^2)
            _p17_r_extra = _p17_m("MULTIPLY", "R_extra_num_" + _p17_ch,
                                  _p17_m("MULTIPLY", "R_extra_pair_" + _p17_ch,
                                         _p17_one_m_R2, _p17_R), _p17_a2)
            _p17_Rnet = _p17_m("ADD", "Rnet_" + _p17_ch, _p17_R,
                               _p17_m("DIVIDE", "R_extra_" + _p17_ch, _p17_r_extra, _p17_den))
            _p17_Tnet = _p17_m("DIVIDE", "Tnet_" + _p17_ch,
                               _p17_m("MULTIPLY", "T_num_" + _p17_ch, _p17_one_m_R2, _p17_a),
                               _p17_den)
            _p17_As.append(_p17_a)
            _p17_Ts.append(_p17_Tnet)
            _p17_Rnet = _p17_m("MAXIMUM", "Rnet_floor_" + _p17_ch, _p17_Rnet, 0.0)
            _p17_Rnet = _p17_m("MINIMUM", "Rnet_cap_" + _p17_ch, _p17_Rnet, 0.995)
            # gain is an attenuation of the computed Fresnel/multiple-reflection
            # lobe.  It never emits light and cannot amplify beyond one.
            _p17_Rnet = _p17_m("MULTIPLY", "Rgain_" + _p17_ch, _p17_Rnet, gain)
            if _p17_ch == "r":
                _p17_Reff = [_p17_Rnet]
            elif _p17_ch == "g":
                _p17_Reff = [_p17_Reff[0], _p17_Rnet]
            else:
                _p17_Reff = [_p17_Reff[0], _p17_Reff[1], _p17_Rnet]

        _p17_fbase = _p17_m("MAXIMUM", "max_Reff_rg", _p17_Reff[0], _p17_Reff[1])
        _p17_fbase = _p17_m("MAXIMUM", "max_Reff", _p17_fbase, _p17_Reff[2])
        _p17_fbase = _p17_m("MAXIMUM", "safe_fbase", _p17_fbase, 0.000001)

        # Is Shadow Ray -> 0.0 keeps a tinted transparent shadow path even at
        # grazing incidence, rather than letting the glossy lobe block sun/sky.
        _p17_lp = _p17_n("ShaderNodeLightPath", "light_path")
        _p17_not_shadow = _p17_m("SUBTRACT", "not_shadow_ray", 1.0, _p17_lp.outputs["Is Shadow Ray"])
        _p17_feff = _p17_m("MULTIPLY", "mix_weight", _p17_fbase, _p17_not_shadow)
        _p17_feff = _p17_m("MAXIMUM", "mix_weight_floor", _p17_feff, 0.0)

        # Reflected colour = Rnet_channel / max(Rnet); Mix Shader supplies the
        # scalar max weight, so the product is the per-channel Rnet.
        _p17_gcol = _p17_n("ShaderNodeCombineXYZ", "glossy_reflectance_rgb")
        for _p17_i in range(3):
            _p17_lk.new(_p17_m("DIVIDE", "glossy_ratio_" + str(_p17_i),
                               _p17_Reff[_p17_i], _p17_fbase), _p17_gcol.inputs[_p17_i])

        # On camera rays: (1-feff) * [Tnet/(1-feff)] = Tnet.  On shadow rays
        # feff=0, so the tint is exactly Tnet for the transparency path.
        _p17_tint_den = _p17_m("SUBTRACT", "tint_weight", 1.0, _p17_feff)
        _p17_tint_den = _p17_m("MAXIMUM", "tint_weight_floor", _p17_tint_den, 0.0001)
        _p17_tcol = _p17_n("ShaderNodeCombineXYZ", "transmitted_color_rgb")
        for _p17_i in range(3):
            _p17_ti = _p17_m("DIVIDE", "transmitted_ratio_" + str(_p17_i),
                             _p17_Ts[_p17_i], _p17_tint_den)
            _p17_ti = _p17_m("MAXIMUM", "transmitted_floor_" + str(_p17_i), _p17_ti, 0.0)
            _p17_ti = _p17_m("MINIMUM", "transmitted_cap_" + str(_p17_i), _p17_ti, 1.0)
            _p17_lk.new(_p17_ti, _p17_tcol.inputs[_p17_i])

        _p17_trans = _p17_n("ShaderNodeBsdfTransparent", "tinted_transparent")
        _p17_lk.new(_p17_tcol.outputs[0], _p17_trans.inputs["Color"])
        _p17_gloss = _p17_n("ShaderNodeBsdfGlossy", "shared_environment_GGX")
        if hasattr(_p17_gloss, "distribution"):
            try:
                _p17_gloss.distribution = "GGX"
            except Exception:
                pass
        _p17_lk.new(_p17_gcol.outputs[0], _p17_gloss.inputs["Color"])
        _p17_gloss.inputs["Roughness"].default_value = _p17_rough
        _p17_mix = _p17_n("ShaderNodeMixShader", "surface")
        _p17_lk.new(_p17_feff, _p17_mix.inputs[0])
        _p17_lk.new(_p17_trans.outputs[0], _p17_mix.inputs[1])
        _p17_lk.new(_p17_gloss.outputs[0], _p17_mix.inputs[2])
        _p17_lk.new(_p17_mix.outputs[0], _p17_out.inputs["Surface"])

        _p17_win = {
            "kind": kind,
            "material": str(mat.name),
            "gain": _p17_f(gain),
            "ior": _p17_ior,
            "interlayer_m": _p17_thickness_m,
            "normal_incidence_od_rgb": list(_p17_od[kind]),
            "glossy_roughness_measured": _p17_f(_p17_old_rough),
            "glossy_roughness_used": _p17_f(_p17_rough),
            "nodes_added": len(_p17_ns) - _p17_old_nodes,
            "surface_output": str(_p17_out.name),
            "transparent_shadow_path": True,
        }
        _p17_window_report[kind].append(_p17_win)
        _p17_changes.append({
            "target": kind + " window material",
            "material": str(mat.name),
            "operation": "replace only the Material Output Surface connection with "
                         "a dual-interface Fresnel / refracted-path absorption / "
                         "shared-world GGX graph; legacy nodes retained but unused",
        })

    def _p17_seat(mat_name, spec):
        _p17_mat = bpy.data.materials.get(mat_name)
        if _p17_mat is None or _p17_mat.node_tree is None:
            _p17_seat_report.append({"material": mat_name, "status": "missing; skipped"})
            return
        _p17_p = next((n for n in _p17_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if _p17_p is None:
            _p17_seat_report.append({"material": mat_name, "status": "no Principled BSDF; skipped"})
            return
        _p17_s = _p17_p.inputs.get("Sheen Weight")
        _p17_sr = _p17_p.inputs.get("Sheen Roughness")
        _p17_st = _p17_p.inputs.get("Sheen Tint")
        _p17_before = {
            "sheen_weight": _p17_f(_p17_s.default_value) if _p17_s is not None else None,
            "sheen_roughness": _p17_f(_p17_sr.default_value) if _p17_sr is not None else None,
        }
        if _p17_s is None or _p17_sr is None:
            _p17_seat_report.append({
                "material": mat_name,
                "status": "Principled sheen sockets unavailable; skipped",
                "before": _p17_before,
            })
            return
        if _p17_s.is_linked or _p17_sr.is_linked:
            _p17_seat_report.append({
                "material": mat_name,
                "status": "sheen input already linked; left untouched",
                "before": _p17_before,
            })
            return
        _p17_old_weight = float(_p17_s.default_value)
        _p17_new_weight = max(_p17_old_weight, float(spec["weight"]))
        _p17_s.default_value = _p17_new_weight
        _p17_sr.default_value = float(spec["rough"])
        if _p17_st is not None and not _p17_st.is_linked:
            _p17_st.default_value = (1.0, 1.0, 1.0, 1.0)
        _p17_seat_report.append({
            "material": mat_name,
            "status": "applied" if _p17_new_weight > _p17_old_weight + 1e-12 else "already >= target",
            "before": _p17_before,
            "after": {
                "sheen_weight": _p17_f(_p17_new_weight),
                "sheen_roughness": _p17_f(_p17_sr.default_value),
            },
            "note": "Principled sheen response only; no emission or light added",
        })
        if _p17_new_weight > _p17_old_weight + 1e-12:
            _p17_changes.append({
                "target": "seat insert leather",
                "material": mat_name,
                "operation": "raise the existing Principled sheen weight and set "
                             "its roughness; keep Base Color/texture links and all indices",
            })

    if not _p17_control:
        for _p17_m in _p17_windows["side"]:
            _p17_apply_window(_p17_m, "side", _p17_side)
        for _p17_m in _p17_windows["front"]:
            _p17_apply_window(_p17_m, "front", _p17_front)
        for _p17_mn, _p17_spec in _p17_sheen.items():
            _p17_seat(_p17_mn, _p17_spec)

    # Hard guards for the requested non-goals.
    if len(bpy.data.materials) != _p17_material_count:
        raise RuntimeError("PRISM17-LIGHT material count changed")
    _p17_pass_after = {m.name: int(m.pass_index) for m in bpy.data.materials}
    if _p17_pass_after != _p17_pass_before:
        raise RuntimeError("PRISM17-LIGHT material pass index changed")
    for _p17_obname in _p17_window_objects.values():
        _p17_ob = bpy.data.objects[_p17_obname]
        _p17_slots_after = [
            _p17_slot.material.as_pointer() if _p17_slot.material else 0
            for _p17_slot in _p17_ob.material_slots
        ]
        if _p17_slots_after != _p17_slots_before[_p17_obname]:
            raise RuntimeError("PRISM17-LIGHT window material slot changed on " + _p17_obname)

    _p17_report = {
        "schema": "prism17-light-v1",
        "script": "light.py",
        "mode": "control" if _p17_control else "candidate",
        "parameters": {
            "front_gain": _p17_f(_p17_front),
            "side_gain": _p17_f(_p17_side),
            "defaults": _p17_defaults,
            "allowed_gain_range": [_p17_gain_lo, _p17_gain_hi],
            "ior_air_to_glass": _p17_ior,
            "nominal_interlayer_m": _p17_thickness_m,
            "glossy_roughness_fallback": _p17_rough_default,
            "seat_sheen_targets": _p17_sheen,
            "normal_incidence_prediction": {
                "front": _p17_normal_prediction("front"),
                "side": _p17_normal_prediction("side"),
            },
        },
        "input": {
            "path": "here.parent/glass.json",
            "found": bool(_p17_input.is_file()),
            "parsed_object": bool(_p17_raw),
            "parse_note": _p17_parse_error,
            "requested_front_gain": _p17_requested_front,
            "requested_side_gain": _p17_requested_side,
            "fallback_reasons": _p17_fallback,
        },
        "assumptions": [
            "Both window groups are approximated as a thin, smooth, absorbing slab "
            "between two air/glass interfaces (incoherent internal reflections, "
            "n_air=1, n_glass=1.52).",
            "Nominal interlayer thickness is 0.76 mm. No independent physical "
            "thickness measurement was available; this is an explicit assumption.",
            "The per-channel absorption coefficients are derived from the prior "
            "normal-incidence optical depths (front 0.073/0.036/0.049, side "
            "0.215/0.131/0.155) divided by the assumed 0.76 mm. They are tint "
            "estimates, not spectrophotometer measurements.",
            "The refracted path is thickness/cos(theta_t) via Snell's law. "
            "Multiple internal reflections carry the same per-channel absorption.",
            "Reflection is one GGX lobe evaluated against the scene's existing "
            "world. This file creates no world, texture, lamp, emissive surface, "
            "reference card or extra geometry.",
            "Seat sheen is a Principled BSDF grazing response. The target values "
            "are visual estimates, not measured leather BRDF values.",
            "Gains attenuate the computed reflection lobe in [0.002, 1.0]; they "
            "never add energy. Defaults 1.0/1.0 are the full physical estimate.",
        ],
        "changes": _p17_changes if not _p17_control else [],
        "control": {
            "enabled": bool(_p17_control),
            "how_to_run": "Put {\"control\": true} in here.parent/glass.json to "
                          "measure the legacy graph without editing any shader. "
                          "Remove control or set it false for the candidate.",
            "legacy_measurements": _p17_legacy,
        },
        "window_materials": _p17_window_report,
        "seat_materials": _p17_seat_report,
        "unchanged": {
            "material_count": _p17_material_count,
            "all_material_pass_indices_match": True,
            "window_material_slot_assignments_match": True,
            "mesh_vertices_and_world_transforms_touched": False,
            "camera_touched": False,
            "paint_tyres_tail_rear_touched": False,
        },
    }
    _p17_dest = Path(dest)
    _p17_dest.mkdir(parents=True, exist_ok=True)
    _p17_outpath = _p17_dest / "glass.json"
    _p17_outpath.write_text(json.dumps(_p17_report, indent=2, ensure_ascii=False,
                                       allow_nan=False) + "\n", encoding="utf-8")
    print("PRISM17 LIGHT", _p17_report["mode"],
          "front_gain=%.4f side_gain=%.4f" % (_p17_front, _p17_side),
          "windows=%d seats=%d" % (
              sum(len(v) for v in _p17_windows.values()),
              sum(1 for r in _p17_seat_report if r.get("status") == "applied"),
          ), flush=True)


_prism17_light()
del _prism17_light
