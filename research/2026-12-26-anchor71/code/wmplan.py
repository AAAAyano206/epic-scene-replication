#!/usr/bin/env python3
"""Static six-view dependency planning with the original WorldMax scheduler.

Usage:
    PYTHONPATH=<worldmax>/src python wmplan.py INPUT.json TEMP_WORK_DIR OUTPUT.json

The input carries one measured entity snapshot per view (v01 through v06):

    {"views": [{"id": "v01", "entities": [
        {"name": "p123", "area": 0.001, "visible": true, "kind": "prop"}, ...]}, ...]}

For each shot this script writes a minimal WorldMax world page at
``TEMP_WORK_DIR/shots/shot_NNN/case/index.html``.  The page exposes
``window.reconstruction`` (pause, seek, getCameraState, setView, entities) and its
``entities()`` returns the same static snapshot at every time.

The real ``worldmax.agents.video_producer.schedule.plan()`` then measures the
boundaries through the real ``worldmax.core.render.sample_entities()``, which
drives those pages in Chromium via ``render.open_world()``.  No WorldMax source
is modified, no scheduler or renderer function is replaced, and no model is called.

``schedule.plan()`` catches measurement errors and silently degrades every boundary
to a serial fallback (reason "entities unavailable", score 1.0).  That is not a
measurement.  This script detects it, writes ``ok: false`` diagnostics, and exits
non-zero.
"""

from __future__ import annotations

import json
import math
import sys
import importlib.util
from pathlib import Path


SCHEMA = "worldmax-p1-static-six-view-plan/v1"
SHOT_IDS = tuple(f"v{i:02d}" for i in range(1, 7))
FALLBACK_REASON = "entities unavailable"


class PlanError(RuntimeError):
    """A precondition failed, so the command must exit non-zero."""


def _die(message: str) -> None:
    raise PlanError(message)


def _entities(raw: object, where: str) -> list[dict]:
    """Validate and normalize one view's measured entity snapshot."""
    if not isinstance(raw, list):
        _die(f"{where}: entities must be a list")
    rows: list[dict] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            _die(f"{where}: entity {index} must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name:
            _die(f"{where}: entity {index} needs a non-empty string name")
        kind = item.get("kind", "")
        if kind is None:
            kind = ""
        if not isinstance(kind, str):
            _die(f"{where}: entity {name!r} kind must be a string")
        area = item.get("area", 0.0)
        if isinstance(area, bool) or not isinstance(area, (int, float)):
            _die(f"{where}: entity {name!r} area must be a number")
        area = float(area)
        if not math.isfinite(area) or area < 0:
            _die(f"{where}: entity {name!r} area must be finite and non-negative")
        visible = item.get("visible", False)
        if not isinstance(visible, bool):
            if visible in (0, 1):
                visible = bool(visible)
            else:
                _die(f"{where}: entity {name!r} visible must be a boolean")
        rows.append({"name": name, "kind": kind, "visible": visible, "area": area})
    return rows


def load_input(path: Path) -> list[dict]:
    """Read the six measured views, returned in shot order v01..v06."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        _die(f"cannot read the input JSON: {type(exc).__name__}")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        _die(f"input is not valid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})")
    if not isinstance(data, dict):
        _die("input must be a JSON object")
    views = data.get("views")
    if not isinstance(views, list) or len(views) != len(SHOT_IDS):
        _die(f"input.views must be a list of exactly {len(SHOT_IDS)} views")

    by_id: dict[str, list[dict]] = {}
    for index, view in enumerate(views):
        if not isinstance(view, dict):
            _die(f"input.views[{index}] must be an object")
        view_id = view.get("id")
        if not isinstance(view_id, str) or view_id not in SHOT_IDS:
            _die(f"input.views[{index}].id must be one of {', '.join(SHOT_IDS)}")
        if view_id in by_id:
            _die(f"input.views has a duplicate id {view_id!r}")
        by_id[view_id] = _entities(view.get("entities"), f"view {view_id}")

    missing = [view_id for view_id in SHOT_IDS if view_id not in by_id]
    if missing:
        _die("input.views is missing " + ", ".join(missing))
    return [{"id": view_id, "entities": by_id[view_id]} for view_id in SHOT_IDS]


def _js_json(rows: list[dict]) -> str:
    """Serialize a snapshot as JS data without letting it close the script tag."""
    text = json.dumps(rows, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>WorldMax static snapshot - __SHOT_ID__</title>
<style>
  html, body { margin: 0; padding: 0; background: #0b0f14; overflow: hidden; }
  canvas { display: block; width: __WIDTH__px; height: __HEIGHT__px; }
</style>
</head>
<body>
<canvas id="stage" width="__WIDTH__" height="__HEIGHT__"></canvas>
<script>
(() => {
  "use strict";
  const SHOT_ID = "__SHOT_ID__";
  // One measured snapshot; the world is static, so every time sees these rows.
  const SNAPSHOT = __SNAPSHOT__;
  const camera = Object.freeze({
    position: [0, 0, 0],
    quaternion: [0, 0, 0, 1],
    fov: 45
  });
  const canvas = document.getElementById("stage");
  const ctx = canvas.getContext("2d");
  let filmTime = 0;

  function draw() {
    ctx.fillStyle = "#0b0f14";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#d7e2ee";
    ctx.font = "20px sans-serif";
    ctx.fillText("WorldMax static entity snapshot", 24, 34);
    ctx.fillStyle = "#7f95ae";
    ctx.font = "14px sans-serif";
    ctx.fillText(
      SHOT_ID + " | " + SNAPSHOT.length + " entities | t=" + filmTime.toFixed(3),
      24, 56
    );
    let y = 88;
    for (const row of SNAPSHOT) {
      if (!row.visible) continue;
      ctx.fillStyle = "#9dd6ff";
      ctx.fillRect(24, y - 14, 320, 24);
      ctx.fillStyle = "#071018";
      ctx.fillText(
        String(row.name) + "  " + String(row.kind) + "  " + Number(row.area).toFixed(4),
        30, y + 3
      );
      y += 28;
      if (y > canvas.height - 12) break;
    }
  }

  window.reconstruction = {
    pause() {},
    seek(t) {
      const value = Number(t);
      if (!Number.isFinite(value)) throw new TypeError("seek(t) requires a finite time");
      filmTime = value;
      draw();
      return Promise.resolve(filmTime);
    },
    getCameraState() {
      return {
        position: camera.position.slice(),
        quaternion: camera.quaternion.slice(),
        fov: camera.fov
      };
    },
    setView(spec) {
      // A static snapshot looks the same from every view.
      return null;
    },
    entities() {
      return SNAPSHOT.map((row) => ({
        name: row.name,
        kind: row.kind,
        visible: row.visible,
        area: row.area
      }));
    }
  };
  draw();
})();
</script>
</body>
</html>
"""


def build_page(shot_id: str, rows: list[dict], width: int, height: int) -> str:
    page = PAGE_TEMPLATE.replace("__SHOT_ID__", shot_id)
    page = page.replace("__WIDTH__", str(width)).replace("__HEIGHT__", str(height))
    # Substitute the payload last so its text can never be mistaken for a placeholder.
    return page.replace("__SNAPSHOT__", _js_json(rows))


class ShotDirectories:
    """The only job surface schedule.plan() consumes: shot_dir(idx)."""

    def __init__(self, root: Path, count: int) -> None:
        self._root = root
        self._count = count

    def shot_dir(self, idx: int) -> Path:
        index = int(idx)
        if not 0 <= index < self._count:
            raise IndexError(f"shot index {idx!r} is outside 0..{self._count - 1}")
        return self._root / "shots" / f"shot_{index:03d}"


def write_pages(work: Path, views: list[dict], width: int, height: int) -> list[dict]:
    """Write one self-contained page per shot and describe it with relative paths."""
    shots: list[dict] = []
    for index, view in enumerate(views):
        relative_dir = f"shots/shot_{index:03d}"
        case_dir = work / "shots" / f"shot_{index:03d}" / "case"
        try:
            case_dir.mkdir(parents=True, exist_ok=True)
            (case_dir / "index.html").write_text(
                build_page(view["id"], view["entities"], width, height), encoding="utf-8"
            )
        except OSError as exc:
            _die(f"cannot write the page for {view['id']}: {type(exc).__name__}")
        rows = view["entities"]
        shots.append(
            {
                "idx": index,
                "id": view["id"],
                "directory": relative_dir,
                "page": f"{relative_dir}/case/index.html",
                "entities": len(rows),
                "visible": sum(1 for row in rows if row["visible"]),
            }
        )
    return shots


def _redact(text: str, paths: list[Path]) -> str:
    """Keep diagnostics path-free even when a renderer exception names a file."""
    result = str(text)
    for path in paths:
        candidates = {str(path)}
        try:
            candidates.add(str(path.resolve()))
        except OSError:
            pass
        for candidate in sorted(candidates, key=len, reverse=True):
            if candidate and candidate not in (".", "/"):
                result = result.replace(candidate, "<path>")
    return result


def _write_json(path: Path, record: dict) -> None:
    text = json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    except OSError as exc:
        _die(f"cannot write the output JSON: {type(exc).__name__}")


def _load_schedule():
    """Import the unmodified official schedule module.

    The package __init__ also imports the video worker and its service clients.
    When those unrelated optional dependencies are absent, load the same official
    schedule.py directly so the scheduler itself can still run.
    """
    try:
        from worldmax.agents.video_producer import schedule

        return schedule
    except Exception as first_error:  # noqa: BLE001 - try the narrower import below
        try:
            import worldmax

            path = (
                Path(worldmax.__file__).resolve().parent
                / "agents"
                / "video_producer"
                / "schedule.py"
            )
            spec = importlib.util.spec_from_file_location("worldmax_p1_static_schedule", path)
            if spec is None or spec.loader is None:
                raise ImportError("schedule.py was not found")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        except Exception:
            raise PlanError(
                "cannot import the official WorldMax scheduler: "
                f"{type(first_error).__name__}: {first_error}"
            ) from first_error


def run(input_path: Path, work: Path, output_path: Path) -> int:
    if input_path.resolve() == output_path.resolve():
        _die("the input and output JSON paths must differ")

    views = load_input(input_path)

    try:
        schedule = _load_schedule()
        from worldmax.core import config, render
    except PlanError:
        raise
    except Exception as exc:  # noqa: BLE001 - report a concise dependency problem
        _die(f"cannot import the official WorldMax package: {type(exc).__name__}: {exc}")

    try:
        work.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        _die(f"cannot create the temporary work directory: {type(exc).__name__}")
    if not work.is_dir():
        _die("the temporary work path must be a directory")

    shots_info = write_pages(work, views, int(render.WIDTH), int(render.HEIGHT))
    timing = config.shot_timing()
    duration = float(timing.duration)
    shots = [{"idx": info["idx"]} for info in shots_info]
    job = ShotDirectories(work, len(shots))

    report_lines: list[str] = []

    def report(message: str) -> None:
        report_lines.append(str(message))

    # The original scheduler: its measure() calls render.sample_entities() on
    # job.shot_dir(idx) for every boundary sample.  Nothing here replaces either.
    official_plan = schedule.plan(shots, job, duration, report=report)
    if (
        not isinstance(official_plan, dict)
        or not isinstance(official_plan.get("boundaries"), list)
        or not isinstance(official_plan.get("levels"), list)
    ):
        _die("schedule.plan returned an unexpected result")

    boundaries = official_plan["boundaries"]
    levels = official_plan["levels"]
    ids = [info["id"] for info in shots_info]

    if len(boundaries) != len(shots) - 1:
        _die("schedule.plan returned the wrong number of boundaries")
    required = ("before", "after", "score", "mode", "role")
    if any(not all(key in boundary for key in required) for boundary in boundaries):
        _die("schedule.plan boundaries are missing required fields")

    fallback = any(bool(boundary.get("reason")) for boundary in boundaries) or any(
        "cannot read entities" in line for line in report_lines
    )

    if fallback:
        fallback_boundaries = [
            {
                "before": boundary.get("before"),
                "after": boundary.get("after"),
                "reason": boundary.get("reason") or "measurement error",
                "score": boundary.get("score"),
            }
            for boundary in boundaries
            if boundary.get("reason")
        ]
        record = {
            "schema": SCHEMA,
            "ok": False,
            "fallback": True,
            "error": (
                "schedule.plan fell back to unmeasured serial ordering; "
                "the output is not a successful plan"
            ),
            "fallback_boundaries": fallback_boundaries,
            "duration": duration,
            "shot_seconds": int(timing.seconds),
            "frames": int(timing.frames),
            "fps": int(config.FPS),
            "shots": shots_info,
            "levels": levels,
            "boundaries": boundaries,
            "plan": official_plan,
            "report": [_redact(line, [work, input_path, output_path]) for line in report_lines],
        }
        _write_json(output_path, record)
        print(
            "wmplan: schedule.plan fell back to unmeasured serial ordering; "
            "no valid plan was produced",
            file=sys.stderr,
        )
        for line in report_lines:
            print(_redact(line, [work, input_path, output_path]), file=sys.stderr)
        return 3

    flat_levels = [index for level in levels for index in level]
    if sorted(flat_levels) != list(range(len(shots))):
        _die("schedule.plan levels do not cover every shot exactly once")

    dependencies = []
    scores = []
    for boundary in boundaries:
        before, after = int(boundary["before"]), int(boundary["after"])
        if not (0 <= before < len(ids) and 0 <= after < len(ids)):
            _die("schedule.plan boundary references an unknown shot index")
        summary = {
            "before": before,
            "after": after,
            "before_id": ids[before],
            "after_id": ids[after],
            "mode": boundary["mode"],
            "role": boundary["role"],
            "score": boundary["score"],
        }
        scores.append(summary)
        if boundary["mode"] in schedule.SERIAL_MODES:
            dependencies.append(summary)

    record = {
        "schema": SCHEMA,
        "ok": True,
        "fallback": False,
        "duration": duration,
        "shot_seconds": int(timing.seconds),
        "frames": int(timing.frames),
        "fps": int(config.FPS),
        "shot_order": ids,
        "shots": shots_info,
        # These are the unmodified keys returned by schedule.plan().
        "levels": levels,
        "levels_by_id": [[ids[index] for index in level] for level in levels],
        "boundaries": boundaries,
        "dependencies": dependencies,
        "scores": scores,
        "plan": official_plan,
        "thresholds": {
            "parallel": schedule.TAU_PARALLEL,
            "serial": schedule.TAU_SERIAL,
            "presence": schedule.PRESENCE,
            "samples": schedule.SAMPLES,
        },
        "kind_weights": dict(schedule.KIND_WEIGHT),
        "modes": {
            "parallel": schedule.MODE_PARALLEL,
            "anchor": schedule.MODE_ANCHOR,
            "serial": schedule.MODE_SERIAL,
            "ordered": sorted(schedule.SERIAL_MODES),
            "align": schedule.ANCHOR_ALIGN,
            "reference": schedule.ANCHOR_REFERENCE,
        },
        "method": {
            "planner": "worldmax.agents.video_producer.schedule.plan",
            "sampler": "worldmax.core.render.sample_entities",
            "world_loader": "worldmax.core.render.open_world",
            "snapshot": "one measured static snapshot repeated at every sampled time",
        },
        "report": report_lines,
    }
    _write_json(output_path, record)
    print(
        "wmplan: "
        + " | ".join("[" + ", ".join(ids[index] for index in level) + "]" for level in levels)
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(
            "usage: wmplan.py INPUT.json TEMP_WORK_DIR OUTPUT.json",
            file=sys.stderr,
        )
        return 2
    input_path, work, output_path = (Path(value) for value in args)
    try:
        return run(input_path, work, output_path)
    except PlanError as exc:
        print(f"wmplan: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - a failed planner must not look successful
        print(f"wmplan: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
