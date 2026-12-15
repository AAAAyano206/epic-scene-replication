from reel import CONTROL, SOLVER, Take, LOG, OUT, SOURCE, sha, write, TIMES, shots
import bpy, time, argparse
import fleet, lenses, effects, shell, avenue


def make(name):
    if CONTROL and name != "control":
        raise ValueError("use --name control for counterfactual")
    source = sha(SOURCE)
    assert source == "96a56a0025b2588f2f85b8f01bd56c7cf121d667169c28d65571f80a3d9418bc"
    start = time.monotonic()
    take = Take()
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    s = bpy.context.scene
    s.frame_set(1)
    s.name = "Pier 7 / Cascade"
    report = dict(
        source=source,
        solver=sha(SOLVER),
        engine=bpy.app.version_string,
        actors={},
        body={},
        paths={},
    )
    report["retimed"] = fleet.sync_background(s, take)
    print("STEP time", report["retimed"], flush=True)
    for k, spec in take.specs.items():
        r, kind = fleet.variant(s, k, spec, take)
        report["actors"][k] = dict(
            kind=kind,
            triangles=r["source_triangles"],
            sha=r["asset_source_sha256"],
            livery=fleet.PALETTE[k],
        )
        report["paths"][k] = fleet.motion(s, r, k, take, True)
        print("STEP actor", k, flush=True)
    for k in ("red", "black", "silver", "amber", "bus"):
        report["paths"][k] = fleet.motion(s, s.objects["Drive." + k], k, take, False)
    report["rim_sets"] = fleet.special(s)
    for k in [*take.specs, "black", "silver"]:
        s.frame_set(1)
        r = s.objects["Drive." + k]
        kind = report["actors"][k]["kind"] if k in take.specs else k
        report["body"][k] = shell.apply(
            s,
            r,
            kind,
            take.paths[k],
            TIMES,
            take.hits(k),
            mode="full" if k in take.specs else "folds",
            actor=k,
        )
        print("STEP crush", k, report["body"][k]["failed_beams"], flush=True)
    import surfaces

    report["glass"] = surfaces.detail(s, take)
    report["panels_and_fragments"] = effects.shards(s)
    report["impacts_mist"] = effects.mist(take)
    report["street"] = avenue.apply(s)
    lenses.illumination(s)
    report["cameras"] = lenses.cameras(s, take)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    s.frame_set(1)
    s.render.resolution_x = 1280
    s.render.resolution_y = 576
    s.render.filepath = "//picture/"
    s.cycles.samples = 6
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    target = OUT / (name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    report.update(
        sha=sha(target),
        seconds=time.monotonic() - start,
        stats=s.statistics(bpy.context.view_layer),
        objects=len(s.objects),
        external=bpy.utils.blend_paths(absolute=True, packed=False),
    )
    write(LOG / (name + ".json"), report)
    write(
        LOG / ("control-cut.json" if CONTROL else "cut.json"),
        [
            dict(name=n, start=i, end_exclusive=j, physics_in=a, physics_out=b)
            for n, i, j, a, b in shots()
        ],
    )
    print("DONE", report["seconds"], report["stats"], report["external"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="cascade")
    make(parser.parse_args().name)
