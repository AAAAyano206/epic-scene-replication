#!/usr/bin/env python3
"""G48 independent evaluation gate (generator-external).

It never generates or edits video. It consumes decoded frames + a blinded review
record. Two kinds of evidence are kept separate:
  * machine evidence: decode integrity + saturated late-orange candidate pixels
    (a candidate flag, not a semantic verdict);
  * human/agent review evidence: structural checks that the current detector
    cannot establish automatically (single handwheel, roll direction, roof
    contact timing). Missing or low-confidence review => ABSTAIN, never pass.

Verdicts: PASS only if all checks have positive evidence; FAIL on any known
negative; ABSTAIN when evidence is missing/unknown. No average score is formed.
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FROZEN = {
    "version": "g48-eval-1",
    "review_frames": 96,
    "orange_frames": [70, 95],
    "orange_threshold_px": 120,
    "orange_roi": {"x0": 0.30, "x1": 0.92, "y0": 0.18, "y1": 1.0},
    "review_fields": ["single_vehicle_single_vault", "single_handwheel",
                      "roll_direction_matches_geometry", "roof_contact_timing"],
}

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def probe_meta(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
                        "-of", "json", str(p)], capture_output=True)
    if r.returncode != 0:
        return None, "ffprobe_failed"
    s = json.loads(r.stdout.decode()).get("streams", [{}])[0]
    if not s:
        return None, "no_video_stream"
    return {"width": int(s.get("width", 0)), "height": int(s.get("height", 0)),
            "fps": s.get("r_frame_rate"), "container_frames": s.get("nb_frames")}, None

def decode_672(p, limit=96):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", "scale=672:312",
                        "-frames:v", str(limit), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    if r.returncode != 0:
        return None, "ffmpeg_decode_failed: " + r.stderr.decode(errors="replace")[:200]
    a = np.frombuffer(r.stdout, np.uint8)
    if a.size == 0 or a.size % (672 * 312 * 3):
        return None, "partial_or_empty_decode"
    a = a.reshape(-1, 312, 672, 3)
    if a.shape[0] != limit:
        return None, f"decoded_frames_{a.shape[0]}_expected_{limit}"
    return a, None

def orange_pixels(a):
    """Return per-frame saturated orange highlight candidates in late frames."""
    H, W = 312, 672
    x0, x1 = int(0.30 * W), int(0.92 * W)
    y0 = int(0.18 * H)
    rows = {}
    for f in range(70, min(96, a.shape[0])):
        im = a[f].astype(np.int16)
        R, G, B = im[..., 0], im[..., 1], im[..., 2]
        m = (R > 225) & (G > 110) & (B < 120) & ((R - G) > 30)
        mm = np.zeros_like(m)
        mm[y0:, x0:x1] = m[y0:, x0:x1]
        rows[str(f)] = int(mm.sum())
    if not rows:
        return rows, 0, None
    f, c = max(rows.items(), key=lambda kv: kv[1])
    return rows, c, int(f)

def evaluate(video, review=None, review_id=None):
    out = {"evaluator": FROZEN, "video": str(video), "sha256": None,
           "machine": {}, "review": {}, "verdict": "ABSTAIN", "reasons": []}
    p = Path(video)
    if not p.is_file():
        out["reasons"].append("video_missing"); return out
    out["sha256"] = sha256(p)
    meta, err = probe_meta(p)
    if err:
        out["reasons"].append(f"meta:{err}"); return out
    out["meta"] = meta
    a, err = decode_672(p, FROZEN["review_frames"])
    if err:
        out["machine"] = {"decoded": False, "error": err}
        out["reasons"].append("decode_failed"); return out
    rows, mx, at = orange_pixels(a)
    flag = mx >= FROZEN["orange_threshold_px"]
    out["machine"] = {"decoded": True, "decoded_frames": int(a.shape[0]),
                      "late_orange_max_px": mx, "late_orange_peak_frame": at,
                      "late_orange_candidate": bool(flag),
                      "late_orange_rows": rows}
    if flag:
        out["reasons"].append(f"orange_candidate_px={mx}>={FROZEN['orange_threshold_px']}")
    # Structural evidence: from a blinded reviewer, never synthesized here.
    if not review:
        out["review"] = {"provided": False}
        out["reasons"].append("no_blinded_review_evidence")
        out["verdict"] = "FAIL" if flag else "ABSTAIN"
        return out
    if review_id is not None:
        rec = review.get(str(review_id))
    else:
        rec = review
    if not isinstance(rec, dict):
        out["reasons"].append("review_id_missing"); out["verdict"] = "FAIL" if flag else "ABSTAIN"; return out
    fields = {k: rec.get(k, "unknown") for k in FROZEN["review_fields"]}
    allowed = {"pass", "fail", "unknown"}
    bad = [k for k, v in fields.items() if v not in allowed]
    if bad:
        out["reasons"].append("invalid_review_values:" + ",".join(bad))
        out["verdict"] = "FAIL" if flag else "ABSTAIN"; return out
    out["review"] = {"provided": True, "reviewer": rec.get("reviewer", "unspecified"),
                     "blinded_id": rec.get("blinded_id"), "fields": fields,
                     "confidence": rec.get("confidence")}
    failed = [k for k, v in fields.items() if v == "fail"]
    unknown = [k for k, v in fields.items() if v != "pass" and v != "fail"]
    if rec.get("confidence") in (None, "low", "unknown"):
        out["reasons"].append("low_or_missing_confidence")
    if failed:
        out["reasons"].append("review_fail:" + ",".join(failed))
    if unknown:
        out["reasons"].append("review_unknown:" + ",".join(unknown))
    if flag or failed or unknown or rec.get("confidence") in (None, "low", "unknown"):
        out["verdict"] = "FAIL" if (flag or failed) else "ABSTAIN"
    else:
        out["verdict"] = "PASS"
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--review", help="JSON mapping blinded_id -> review record")
    ap.add_argument("--review-id")
    ap.add_argument("--out")
    a = ap.parse_args()
    review = json.loads(Path(a.review).read_text()) if a.review else None
    res = evaluate(a.video, review, a.review_id)
    txt = json.dumps(res, indent=2, ensure_ascii=False)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(txt + "\n")
    print(txt)

if __name__ == "__main__":
    main()
