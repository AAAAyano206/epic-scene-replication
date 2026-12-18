#!/usr/bin/env python3
"""Build the 13-second harbour finale pack from one uninterrupted 64 s replay.

The renderer consumes an absolute-time 64 second pack.  Review and validation
use a rebased 46--59 second pack.  Gold and blue are equal-mass tow vehicles in
the source solve.  Their identities are exchanged here so that the blue truck
occupies the outside line of the final right turn required by the new script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


START_S = 46.0
END_S = 59.0
EXPECTED_HZ = 120
TOW_SWAP = np.array([1, 0, *range(2, 13)])
EXPECTED_SOURCE = {
    "state.npz": "6d303033d513b1d1308f9b28d89bbfd83ff69358ba7fa5176c5320efbfd121c5",
    "events.json": "6cf236a74faf414c1042132b69677da5fb4a900765c55aeffdee8120ab3afe5f",
    "audit.json": "606b235e3ad9eb124af61b932a8d4574107a485cbdcbf31a7c191ca6c71727f9",
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
    return value.hexdigest()


def remap_event(event: dict, offset_s: float = 0.0) -> dict:
    result = dict(event)
    for field in ("a", "b"):
        result[field] = {"gold": "blue", "blue": "gold"}.get(result[field], result[field])
    result["t"] = round(float(result["t"]) - offset_s, 4)
    result["end"] = round(float(result["end"]) - offset_s, 4)
    return result


def write_pack(output: Path, arrays: dict[str, np.ndarray]) -> None:
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / "state.npz", **arrays)


def build(
    source: Path,
    output: Path,
    expected_source: dict[str, str] | None = EXPECTED_SOURCE,
    start_s: float = START_S,
    end_s: float = END_S,
) -> dict:
    if not 0 <= start_s < end_s <= 64:
        raise ValueError(f"invalid window {start_s}..{end_s}; solve covers 0..64 s")
    state_file = source / "state.npz"
    events_file = source / "events.json"
    audit_file = source / "audit.json"
    observed_source = {path.name: digest(path) for path in (state_file, events_file, audit_file)}
    if expected_source is not None and observed_source != expected_source:
        raise ValueError(f"source replay is not the locked Switchyard solve: {observed_source}")
    pack = np.load(state_file, allow_pickle=False)
    hz = int(pack["hz"])
    names = [str(value) for value in pack["names"]]
    if hz != EXPECTED_HZ:
        raise ValueError(f"expected {EXPECTED_HZ} Hz, got {hz}")
    if names[:3] != ["gold", "blue", "vault"] or pack["state"].shape != (7681, 13, 11):
        raise ValueError(f"unexpected Switchyard schema: {pack['state'].shape}, {names}")

    full = {
        "state": pack["state"][:, TOW_SWAP].copy(),
        "tension": pack["tension"][:, ::-1].copy(),
        "rope_distance": pack["rope_distance"][:, ::-1].copy(),
        "rope_slack": pack["rope_slack"][:, ::-1].copy(),
        "collision_min_z": pack["collision_min_z"][:, TOW_SWAP].copy(),
        "rope_rest": np.asarray(pack["rope_rest"]),
        "hz": np.asarray(pack["hz"]),
        "names": np.asarray(pack["names"]),
    }
    all_events = json.loads(events_file.read_text())
    remapped_events = [remap_event(event) for event in all_events]
    write_pack(output / "full-remapped", full)
    (output / "full-remapped" / "events.json").write_text(
        json.dumps(remapped_events, ensure_ascii=False, indent=2) + "\n"
    )

    first = round(start_s * hz)
    last = round(end_s * hz) + 1
    segment = {
        key: (value[first:last].copy() if value.ndim and value.shape[0] == len(full["state"]) else value)
        for key, value in full.items()
    }
    segment_events = [
        remap_event(event, start_s)
        for event in all_events
        if float(event["end"]) >= start_s and float(event["t"]) <= end_s
    ]
    write_pack(output / "segment", segment)
    (output / "segment" / "events.json").write_text(
        json.dumps(segment_events, ensure_ascii=False, indent=2) + "\n"
    )

    source_audit = json.loads(audit_file.read_text())
    manifest = {
        "source": {
            "state_sha256": observed_source["state.npz"],
            "events_sha256": observed_source["events.json"],
            "audit_sha256": observed_source["audit.json"],
            "solver": source_audit.get("solver"),
            "substep_hz": source_audit.get("substep_hz"),
            "output_hz": source_audit.get("output_hz"),
            "duration_s": source_audit.get("duration"),
        },
        "window": {"start_s": start_s, "end_s": end_s, "duration_s": end_s - start_s},
        "identity_mapping": {
            "blue": "source gold dynamics and outside-line trajectory",
            "gold": "source blue dynamics and inside-line trajectory",
            "reason": "new script requires blue outside and gold inside on the final right turn",
        },
        "renderer": {
            "pack": "full-remapped",
            "absolute_start_frame_at_24fps": round(start_s * 24),
            "absolute_end_frame_exclusive_at_24fps": round(end_s * 24),
            "structure_cache_must_be_rebuilt": True,
        },
        "limitations": [
            "The identity exchange is only valid because the two source tow vehicles have matching dynamic parameters.",
            "The rigid collision solve drives persistent damage and structure rendering, but the deformed render mesh does not change the MuJoCo collision surface.",
            "The 13-second window ends after both wrecks settle and the tow rig escapes; the 64-second cache remains the absolute-time renderer input.",
        ],
    }
    manifest["derived"] = {
        "full_state_sha256": digest(output / "full-remapped" / "state.npz"),
        "full_events_sha256": digest(output / "full-remapped" / "events.json"),
        "segment_state_sha256": digest(output / "segment" / "state.npz"),
        "segment_events_sha256": digest(output / "segment" / "events.json"),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--allow-unlocked-source",
        action="store_true",
        help="accept a newly solved source pack while still recording all input hashes",
    )
    parser.add_argument("--start", type=float, default=START_S)
    parser.add_argument("--end", type=float, default=END_S)
    args = parser.parse_args()
    expected = None if args.allow_unlocked_source else EXPECTED_SOURCE
    print(
        json.dumps(
            build(args.source, args.output, expected, args.start, args.end),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
