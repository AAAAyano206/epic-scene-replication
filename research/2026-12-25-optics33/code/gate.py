#!/usr/bin/env python3
"""JSON-only evidence-integrity gate; it never decides a visual pass."""
import argparse
import json
import re
import sys

FIELDS = ("cabin", "exterior", "glass", "wheels", "underbody",
          "photos", "lighting", "load")
PLACEHOLDERS = {"n/a", "na", "none", "null", "todo", "tbd", "unknown",
                "待补", "待定", "待测", "无", "未知", "暂无"}
PHOTO_ONLY = re.compile(
    r"^(?:(?:only|仅|只有)\s*)?(?:(?:a|one|single|1)\s+)?"
    r"(?:photo|image|picture|jpg|jpeg|png|webp|heic|照片|图片|影像|单张照片|一张照片)"
    r"(?:\s*(?:only|仅|而已))?[.!。！]?$", re.I)
ONE_PHOTO = re.compile(
    r"\b(?:one|single|1)\s+(?:photo|image|picture)\b|单张照片|一张照片|仅(?:有|是)?照片",
    re.I)
MEASURE_HINT = re.compile(
    r"\b(?:scan(?:ned|ning)?|lidar|point[\s-]?cloud|measur\w*|calibrat\w*|"
    r"photogrammetr\w*|metrolog\w*|dimension\w*|coordinate\w*|millimet\w*)\b|"
    r"扫描|点云|激光|实测|测量|标定|尺寸|坐标|毫米", re.I)
NEGATED_MEASURE = re.compile(
    r"\b(?:no|not|without|non|zero)\s+(?:a\s+|any\s+)?"
    r"(?:scan\w*|lidar|point[\s-]?cloud|measur\w*|calibrat\w*|photogrammetr\w*|"
    r"metrolog\w*|dimension\w*|coordinate\w*|millimet\w*)\b|"
    r"(?:无|没有|未|不是|并非|不含)(?:任何)?(?:扫描|点云|激光|测量|实测|标定|尺寸|坐标|毫米)",
    re.I)


def _photo_only(evidence):
    """Flag bare/binary photo references, but not photo-plus-measurement accounts."""
    if PHOTO_ONLY.match(evidence.strip()):
        return True
    if not ONE_PHOTO.search(evidence):
        return False
    positive = NEGATED_MEASURE.sub(" ", evidence)
    return not MEASURE_HINT.search(positive)


def _evidence_issue(value):
    if not isinstance(value, str) or not value.strip():
        return "evidence must be a non-empty string"
    text = value.strip()
    if text.casefold() in PLACEHOLDERS:
        return "evidence is a placeholder, not concrete evidence"
    if _photo_only(text):
        return "photo-only evidence is not a measurement"
    return None


def _result(missing, issues, input_error=None):
    complete = not missing and input_error is None
    result = {
        "complete": complete,
        "scan_data_complete": complete,
        "verdict": "scan-data-complete" if complete else "incomplete",
        "missing": list(missing),
        "issues": issues,
        "visual_pass": None,
        "research_only": not complete,
        "scope": "artifact-evidence-integrity-only; no visual-pass assessment",
    }
    if input_error:
        result["input_error"] = input_error
    return result


def evaluate(a: dict) -> dict:
    """Return completeness from explicit measured status plus concrete evidence."""
    if not isinstance(a, dict):
        return _result(FIELDS, {"input": ["input must be a JSON object"]},
                       "input must be a JSON object")
    missing, issues = [], {}
    for field in FIELDS:
        item, found = a.get(field), []
        if not isinstance(item, dict):
            found.append("item must be an object with status and evidence")
        else:
            status = item.get("status")
            if status != "measured":
                found.append("status must be 'measured'; got {!r}".format(status))
            why = _evidence_issue(item.get("evidence"))
            if why:
                found.append(why)
        if found:
            missing.append(field)
            issues[field] = found
    return _result(missing, issues)


def _self_test():
    good = {k: {"status": "measured", "evidence": "calibrated 3D scan; mm; sample 01"}
            for k in FIELDS}
    r = evaluate(good)
    assert r["complete"] and r["scan_data_complete"] and r["visual_pass"] is None
    bad = {k: dict(v) for k, v in good.items()}
    bad["glass"] = {"status": "modeled", "evidence": "CAD proxy"}
    r = evaluate(bad)
    assert not r["complete"] and r["missing"] == ["glass"] and r["research_only"]
    bad = {k: dict(v) for k, v in good.items()}
    bad["cabin"] = {"status": "measured", "evidence": "single photo: roof.jpg"}
    assert evaluate(bad)["missing"] == ["cabin"]
    bad["cabin"]["evidence"] = "single photo, not a measurement"
    assert evaluate(bad)["missing"] == ["cabin"]
    bad["cabin"] = {"status": "measured", "evidence": "   "}
    assert evaluate(bad)["missing"] == ["cabin"]
    assert not evaluate({})["complete"]
    assert evaluate(None)["complete"] is False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate JSON artifact evidence completeness.")
    parser.add_argument("path", nargs="?", help="JSON file; omit or use - for stdin")
    parser.add_argument("--input", dest="input_path", help="JSON file or - for stdin")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        _self_test()
        print("self-test: ok")
        return 0
    path = args.input_path or args.path or "-"
    try:
        with (sys.stdin if path == "-" else open(path, encoding="utf-8")) as stream:
            data = json.load(stream)
    except (OSError, ValueError) as exc:
        print("gate: cannot read JSON: {}".format(exc), file=sys.stderr)
        return 2
    result = evaluate(data)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
