#!/usr/bin/env python3
"""Freeze and run the signed-roll reviewer calibration on known historical clips."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import signed_roll as S

G49 = Path(__file__).resolve().parents[1]
ROOT = G49.parents[1]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    cfg = json.loads((G49 / "review/calibration_points.json").read_text())
    out = {
        "schema": "g49-signed-roll-calibration-v1",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": "tools/signed_roll.py",
        "tool_sha256": sha256(G49 / "tools/signed_roll.py"),
        "note": "Known historical reference clips used only to freeze error-counterexample calibration before G49 blind review; not G49 outputs.",
        "cases": {},
    }
    ok_all = True
    for name, case in cfg["cases"].items():
        res = S.measure(case["points"])
        expected = case["expected"]
        got = res["direction"]
        if expected == "uncertain":
            ok = got == "uncertain" and res["confidence"] == "low"
        else:
            ok = got == expected and res["confidence"] in ("high", "medium")
        ok_all = ok_all and ok
        src = case.get("source")
        src_path = ROOT / src if src and not Path(src).is_absolute() else None
        if src_path is not None and src_path.is_file():
            src_sha = sha256(src_path)
        else:
            src_sha = None
        out["cases"][name] = {
            "expected": expected,
            "got": got,
            "confidence": res["confidence"],
            "passed": bool(ok),
            "reason": res["reason"],
            "alpha_delta_deg": res.get("alpha_delta_deg"),
            "span_frames": res.get("span_frames"),
            "consistency": res.get("consistency"),
            "source": src,
            "source_sha256": src_sha,
            "points_sha256": hashlib.sha256(
                json.dumps(case["points"], sort_keys=True).encode()
            ).hexdigest(),
            "rows": res["rows"],
        }
    out["calibration_passed"] = bool(ok_all)
    (G49 / "evidence").mkdir(exist_ok=True)
    (G49 / "evidence/reviewer-calibration.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "rows"} for k, v in out["cases"].items()}, indent=2, ensure_ascii=False))
    print("calibration_passed", ok_all)
    raise SystemExit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
