#!/usr/bin/env python3
"""Validate the frozen machine orange gate and verdict state machine on real decoded clips.
Labels are visual adjudications made before running the evaluator (see README table):
positive = visible saturated orange blob/spark on the underside/roof contact late in the shot.
This validates only the machine gate. The structural review fields have no automatic
detector here and therefore MUST stay ABSTAIN without external review evidence.
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent  # repo root
sys.path.insert(0, str(HERE))
import evaluate as E

LABELS = {
    # path, orange-label
    ("research/2026-12-23-identity/g007/outputs/g007-5-96.mp4", True),
    ("research/2026-12-23-identity/g006/outputs/g006-5-96.mp4", True),
    ("research/2026-12-23-identity/g005/outputs/g005-5-96.mp4", True),
    ("research/2026-12-23-identity/g003/outputs/g003-5-96.mp4", True),
    ("research/2026-12-24-g48/media/bare-s2-96.mp4", True),
    ("research/2026-12-24-g48/media/bare-s3-96.mp4", True),
    ("research/2026-12-23-identity/g007/outputs/g007-3-96.mp4", False),
    ("research/2026-12-23-identity/g004/outputs/g004-3-96.mp4", False),
    ("research/2026-12-23-identity/g004/outputs/g004-4-96.mp4", False),
    ("research/2026-12-23-identity/g004/outputs/g004-5-96.mp4", False),
    ("research/2026-12-24-g48/media/bare-s1-96.mp4", False),
}
RECORDS = {
    "clean-with-review": ("research/2026-12-24-g48/media/bare-s1-96.mp4",
                          {"single_vehicle_single_vault": "pass", "single_handwheel": "pass",
                           "roll_direction_matches_geometry": "pass", "roof_contact_timing": "pass",
                           "reviewer": "unit-test", "confidence": "high"}),
    "unknown-field": ("research/2026-12-24-g48/media/bare-s1-96.mp4",
                      {"single_vehicle_single_vault": "pass", "single_handwheel": "unknown",
                       "roll_direction_matches_geometry": "pass", "roof_contact_timing": "pass",
                       "reviewer": "unit-test", "confidence": "high"}),
    "failed-structural": ("research/2026-12-24-g48/media/bare-s1-96.mp4",
                          {"single_vehicle_single_vault": "pass", "single_handwheel": "fail",
                           "roll_direction_matches_geometry": "pass", "roof_contact_timing": "pass",
                           "reviewer": "unit-test", "confidence": "high"}),
    "orange-cannot-be-overridden": ("research/2026-12-23-identity/g007/outputs/g007-5-96.mp4",
                                    {"single_vehicle_single_vault": "pass", "single_handwheel": "pass",
                                     "roll_direction_matches_geometry": "pass", "roof_contact_timing": "pass",
                                     "reviewer": "unit-test", "confidence": "high"}),
}

def main():
    tp = fp = tn = fn = 0
    rows = []
    for rel, label in LABELS:
        res = E.evaluate(ROOT / rel)
        pred = bool(res["machine"]["late_orange_candidate"])
        ok = pred == label
        if label and pred: tp += 1
        elif label and not pred: fn += 1
        elif (not label) and pred: fp += 1
        else: tn += 1
        rows.append({"clip": rel, "label_orange": label, "pred_orange": pred,
                     "max_px": res["machine"]["late_orange_max_px"],
                     "peak_frame": res["machine"]["late_orange_peak_frame"],
                     "verdict_without_review": res["verdict"], "correct": ok})
    unit = []
    for name, (rel, rec) in RECORDS.items():
        res = E.evaluate(ROOT / rel, review={name: rec}, review_id=name)
        unit.append({"case": name, "verdict": res["verdict"], "reasons": res["reasons"]})
    expect = {"clean-with-review": "PASS", "unknown-field": "ABSTAIN",
              "failed-structural": "FAIL", "orange-cannot-be-overridden": "FAIL"}
    unit_ok = all(u["verdict"] == expect[u["case"]] for u in unit)
    report = {
        "gate": E.FROZEN,
        "orange_validation": {"tp": tp, "fp": fp, "tn": tn, "fn": fn,
                              "recall": tp / max(1, tp + fn), "precision": tp / max(1, tp + fp),
                              "note": "real decoded clips; labels fixed before running; n=11; only orange gate validated, NOT structural fields"},
        "rows": rows,
        "state_machine_unit": unit,
        "unit_ok": unit_ok,
        "structural_detector_coverage": 0.0,
        "structural_policy": "no automatic detector for single handwheel / roll direction / roof timing -> ABSTAIN/FAIL unless an independent blinded review record is supplied",
    }
    out = ROOT / "research/2026-12-24-g48/evidence" / "evaluator-validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report["orange_validation"], ensure_ascii=False))
    print(json.dumps(unit, ensure_ascii=False))
    print("unit_ok", unit_ok, "saved", out)

if __name__ == "__main__":
    main()
