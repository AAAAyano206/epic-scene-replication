"""Physical-vehicle capture asset checker for the CAPTURE-ASSET JSON record.

JSON interface
==============

``check(record, root)`` takes one decoded JSON object and the directory that
must contain every file it references.  All file paths are relative,
POSIX-style paths.  Absolute paths, empty or ``.``/``..`` components,
backslashes, drive/colon prefixes and symlinks resolving outside ``root`` are
rejected.  Every referenced file must be a non-empty regular file inside the
root and its SHA-256 must equal the declared digest.  No network or outside
state is used.

Record shape::

    {
      "capture_id": "CAP-0001",
      "scans": {
        "exterior": {
          "capture_id": "CAP-0001",
          "kind": "measured_scan",
          "path": "scans/exterior.ply",
          "sha256": "<64 hex digits>",
          "source": {"kind": "physical_capture", "record": "field-run-001"}
        },
        "cabin": {
          "capture_id": "CAP-0001",
          "kind": "measured_scan",
          "path": "scans/cabin.ply",
          "sha256": "<64 hex digits>",
          "source": {"kind": "physical_capture", "record": "field-run-001"}
        },
        "underbody": {
          "capture_id": "CAP-0001",
          "kind": "measured_scan",
          "path": "scans/underbody.ply",
          "sha256": "<64 hex digits>",
          "source": {"kind": "physical_capture", "record": "field-run-001"}
        }
      },
      "photos": [
        {
          "capture_id": "CAP-0001",
          "path": "photos/front.png",
          "sha256": "<64 hex digits>",
          "coverage": ["exterior"],
          "camera": {
            "calibrated": true,
            "calibration_id": "cam-cal-001",
            "record": {
              "path": "calibration/cam-cal-001.json",
              "sha256": "<64 hex digits>"
            }
          },
          "source": {"kind": "physical_capture", "record": "field-run-001"},
          "license": {"id": "CC-BY-4.0", "usable": true}
        }
      ]
    }

Required values and rules
-------------------------

* ``capture_id`` is required at the record, each scan and each photo.  It must
  be 3-128 ASCII characters from ``A-Z a-z 0-9 . _ : -`` starting with an
  alphanumeric character, and must not be a placeholder such as ``unknown``.
  All of them must match exactly.  Brand and model fields are never used for
  identity; no scouting of other captures or directories is performed.
* ``scans`` must contain exactly the three supported keys ``exterior``,
  ``cabin`` and ``underbody`` (extra keys are ignored).  Each value needs
  ``kind == "measured_scan"``, a valid file reference and a source.  Model,
  mesh, render, webpage or other non-measured kinds are rejected, as is any
  source whose ``kind`` is not ``"physical_capture"``.  A scan source also
  needs a non-empty string ``record`` naming its capture event/record.  The
  three scans must use distinct file paths and distinct digests.
* Each photo needs a valid file reference, the same capture id, a valid
  source, and a camera object with boolean ``calibrated == true``, a non-empty
  string ``calibration_id``, and a file reference named ``record`` for the
  camera calibration record.  Source and camera rules are the same as above.
* Each photo needs ``coverage``: a non-empty array containing only
  ``"exterior"``, ``"cabin"``, ``"underbody"``.  The union over completely
  valid, non-duplicate photos must contain all three areas; otherwise those
  areas appear in ``missing``.  Duplicate photo paths or digests are errors.
* Each photo needs ``license`` as an object with ``usable`` exactly ``true``
  and an ``id`` in this fixed allowlist: ``CC0-1.0``, ``CC-BY-4.0``,
  ``CC-BY-SA-4.0``, ``owner-authorized-capture``.  The allowlist is a local
  policy; it is not a legal review.  Licenses outside it are not usable here.
* Extra keys not described above are ignored.  Source ``record`` values and
  calibration ids are provenance labels, not paths.

Return value
------------

The result is a plain JSON-serialisable dict::

    {
      "ok": true,
      "capture_id": "CAP-0001",
      "files": [
        {"field": "scans.exterior", "path": "scans/exterior.ply",
         "sha256": "<actual digest>", "bytes": 123}
      ],
      "missing": ["field.name", "..."],
      "errors": [{"field": "field.name", "code": "code.name",
                  "message": "human-readable explanation"}]
    }

``ok`` is true only when both ``missing`` and ``errors`` are empty.  Missing
required keys get no entry in ``errors``: they are listed in ``missing``;
absent referenced files are likewise listed there and also get a
``file.missing`` error.  Each successfully checked file reference contributes
one ``files`` entry (file fields use the scan field or the photo's
``record`` field).  ``capture_id`` is the valid top-level id, or null when
that field is absent/invalid; ``ok`` remains false on any mismatch.  An empty
record therefore returns ``ok: false`` with the required scans, photos and
coverage areas explicitly listed in ``missing``.  There are no fallback
assets: this function does not read manifests, caches, or previous vehicles.

Stable error codes include ``root.invalid``, ``record.not_object``,
``capture_id.invalid``, ``capture_id.mismatch``, ``scan.not_measured``,
``source.not_physical``, ``path.unsafe``, ``path.escape``, ``file.missing``,
``file.empty``, ``file.sha256_mismatch``, ``camera.not_calibrated``,
``license.not_usable``, and ``coverage.invalid``.

Limits: this is an offline evidence gate, not forensic authentication.  A
matching digest proves that the bytes equal the manifest, not that the
manifest was truthful or that a scan is physically accurate.  Calibration
records are checked as files but not interpreted, and hardware measurements,
capture provenance, license authority and capture-id uniqueness are asserted
by the record's owner.  A fabricated record that asserts physical provenance
can pass these structural checks.  Keep a human review step before use.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

__all__ = ["check"]

_REQUIRED_REGIONS = ("exterior", "cabin", "underbody")
_REQUIRED_COVERAGE = ("exterior", "cabin", "underbody")
_SOURCE_KIND = "physical_capture"
_SCAN_KIND = "measured_scan"
_CHUNK_SIZE = 1024 * 1024
_USABLE_LICENSES = frozenset(
    {
        "CC0-1.0",
        "CC-BY-4.0",
        "CC-BY-SA-4.0",
        "owner-authorized-capture",
    }
)
_CAPTURE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{2,127}")
_SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
_PLACEHOLDER_IDS = frozenset(
    {
        "unknown",
        "none",
        "null",
        "n/a",
        "na",
        "tbd",
        "todo",
        "placeholder",
        "sample",
        "test",
        "untitled",
        "vehicle",
        "car",
        "generic",
    }
)


class _Report:
    """Collects all findings so one call can report every missing or bad item."""

    def __init__(self):
        self.errors = []
        self.missing_fields = []
        self._missing_seen = set()
        self.files = []

    def error(self, field, code, message):
        self.errors.append({"field": field, "code": code, "message": message})

    def missing(self, field):
        if field not in self._missing_seen:
            self._missing_seen.add(field)
            self.missing_fields.append(field)

    def add_file(self, field, path, digest, size):
        self.files.append(
            {"field": field, "path": path, "sha256": digest, "bytes": size}
        )

    def result(self, capture_id):
        return {
            "ok": not self.errors and not self.missing_fields,
            "capture_id": capture_id,
            "files": list(self.files),
            "missing": list(self.missing_fields),
            "errors": list(self.errors),
        }


def _root_directory(root, report):
    """Resolve the supplied root once; never fall back to another directory."""
    try:
        candidate = Path(root)
    except (TypeError, ValueError):
        report.error("$root", "root.invalid", "root must be a directory path")
        return None
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        report.error("$root", "root.invalid", "root directory does not exist")
        return None
    except (OSError, RuntimeError):
        report.error("$root", "root.invalid", "root directory cannot be resolved")
        return None
    try:
        is_directory = resolved.is_dir()
    except OSError:
        is_directory = False
    if not is_directory:
        report.error("$root", "root.invalid", "root must resolve to a directory")
        return None
    return resolved


def _capture_id(value, field, report):
    if value is None:
        report.missing(field)
        return None
    if not isinstance(value, str):
        report.error(
            field, "capture_id.invalid", "capture_id must be a string identifier"
        )
        return None
    if (
        not _CAPTURE_ID_RE.fullmatch(value)
        or value.casefold() in _PLACEHOLDER_IDS
    ):
        report.error(
            field,
            "capture_id.invalid",
            "capture_id must be a non-placeholder identifier of 3-128 allowed characters",
        )
        return None
    return value


def _source(value, field, report):
    """Accept only an explicit field/physical capture source with a record label."""
    if value is None:
        report.missing(field)
        return
    if not isinstance(value, dict):
        report.error(field, "source.invalid", "source must be an object")
        return
    kind = value.get("kind")
    if kind is None:
        report.missing(field + ".kind")
    elif kind != _SOURCE_KIND:
        report.error(
            field + ".kind",
            "source.not_physical",
            "source.kind must be physical_capture; model and web sources are rejected",
        )
    record = value.get("record")
    if record is None:
        report.missing(field + ".record")
    elif not isinstance(record, str) or not record.strip():
        report.error(
            field + ".record",
            "source.record_invalid",
            "source.record must be a non-empty provenance label",
        )


def _relative_parts(value):
    """Return path components only for a safe, normalized relative POSIX path."""
    if not isinstance(value, str) or not value:
        return None
    if value != value.strip() or "\\" in value or ":" in value:
        return None
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        return None
    try:
        if PurePosixPath(value).is_absolute() or Path(value).is_absolute():
            return None
    except (TypeError, ValueError):
        return None
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    try:
        if PurePosixPath(value).as_posix() != value:
            return None
    except ValueError:
        return None
    return parts


def _file_ref(reference, field, root, report):
    """Check one {path, sha256} reference and return its facts only if complete."""
    if not isinstance(reference, dict):
        report.error(field, "file_ref.invalid", "file reference must be an object")
        return None

    raw_path = reference.get("path")
    parts = None
    if raw_path is None:
        report.missing(field + ".path")
    else:
        parts = _relative_parts(raw_path)
        if parts is None:
            report.error(
                field + ".path",
                "path.unsafe",
                "path must be a normalized relative POSIX path without traversal or drive prefixes",
            )

    raw_digest = reference.get("sha256")
    expected = None
    if raw_digest is None:
        report.missing(field + ".sha256")
    elif (
        not isinstance(raw_digest, str)
        or not _SHA256_RE.fullmatch(raw_digest)
    ):
        report.error(
            field + ".sha256",
            "sha256.invalid",
            "sha256 must contain exactly 64 hexadecimal digits",
        )
    else:
        expected = raw_digest.lower()

    if root is None or parts is None or expected is None:
        return None

    canonical = "/".join(parts)
    candidate = root.joinpath(*parts)
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        report.error(
            field + ".path", "file.missing", "referenced file does not exist"
        )
        report.missing(field + ".path")
        return None
    except (OSError, RuntimeError):
        report.error(
            field + ".path", "file.unreadable", "referenced file cannot be resolved"
        )
        return None

    try:
        resolved.relative_to(root)
    except ValueError:
        report.error(
            field + ".path",
            "path.escape",
            "referenced file resolves outside the specified root",
        )
        return None

    try:
        is_file = resolved.is_file()
    except OSError:
        is_file = False
    if not is_file:
        report.error(
            field + ".path",
            "file.not_regular",
            "referenced path is not a regular file",
        )
        return None

    try:
        size = resolved.stat().st_size
    except OSError:
        report.error(
            field + ".path", "file.unreadable", "referenced file cannot be inspected"
        )
        return None
    if size == 0:
        report.error(
            field + ".path", "file.empty", "referenced file must not be empty"
        )
        return None

    digest = hashlib.sha256()
    try:
        with resolved.open("rb") as handle:
            while True:
                chunk = handle.read(_CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        report.error(
            field + ".path", "file.unreadable", "referenced file cannot be read"
        )
        return None

    actual = digest.hexdigest()
    if actual != expected:
        report.error(
            field + ".sha256",
            "file.sha256_mismatch",
            "file sha256 does not match the declared digest",
        )
        return None

    report.add_file(field, canonical, actual, size)
    return {"path": canonical, "sha256": actual, "bytes": size}


def _scan(scan, region, top_id, root, report):
    base = "scans." + region
    scan_id = _capture_id(scan.get("capture_id"), base + ".capture_id", report)
    if scan_id is not None and top_id is not None and scan_id != top_id:
        report.error(
            base + ".capture_id",
            "capture_id.mismatch",
            "scan capture_id must equal the record capture_id",
        )

    kind = scan.get("kind")
    if kind is None:
        report.missing(base + ".kind")
    elif kind != _SCAN_KIND:
        report.error(
            base + ".kind",
            "scan.not_measured",
            "kind must be measured_scan; models, renders and web pages are rejected",
        )

    _source(scan.get("source"), base + ".source", report)
    return _file_ref(scan, base, root, report)


def _camera(camera, field, root, report):
    if camera is None:
        report.missing(field)
        return
    if not isinstance(camera, dict):
        report.error(field, "camera.invalid", "camera must be an object")
        return

    calibrated = camera.get("calibrated")
    if calibrated is None:
        report.missing(field + ".calibrated")
    elif calibrated is not True:
        report.error(
            field + ".calibrated",
            "camera.not_calibrated",
            "camera.calibrated must be true",
        )

    calibration_id = camera.get("calibration_id")
    if calibration_id is None:
        report.missing(field + ".calibration_id")
    elif not isinstance(calibration_id, str) or not calibration_id.strip():
        report.error(
            field + ".calibration_id",
            "camera.calibration_id_invalid",
            "calibration_id must be a non-empty string",
        )

    record = camera.get("record")
    if record is None:
        report.missing(field + ".record")
    elif not isinstance(record, dict):
        report.error(
            field + ".record",
            "camera.record_invalid",
            "camera.record must be a file reference object",
        )
    else:
        _file_ref(record, field + ".record", root, report)


def _license(value, field, report):
    if value is None:
        report.missing(field)
        return
    if not isinstance(value, dict):
        report.error(field, "license.invalid", "license must be an object")
        return

    license_id = value.get("id")
    if license_id is None:
        report.missing(field + ".id")
    elif not isinstance(license_id, str) or license_id not in _USABLE_LICENSES:
        report.error(
            field + ".id",
            "license.not_usable",
            "license.id is not in the usable-license allowlist",
        )

    usable = value.get("usable")
    if usable is None:
        report.missing(field + ".usable")
    elif usable is not True:
        report.error(
            field + ".usable",
            "license.not_usable",
            "license.usable must be true",
        )


def _coverage(value, field, report):
    if value is None:
        report.missing(field)
        return None
    if not isinstance(value, list):
        report.error(field, "coverage.invalid", "coverage must be an array")
        return None
    if not value:
        report.error(
            field,
            "coverage.invalid",
            "coverage must name at least one required area",
        )
        return None

    valid = True
    for index, item in enumerate(value):
        if not isinstance(item, str) or item not in _REQUIRED_COVERAGE:
            report.error(
                "{}[{}]".format(field, index),
                "coverage.invalid",
                "coverage entries must be exterior, cabin, or underbody",
            )
            valid = False
    return set(value) if valid else None


def _photo(photo, index, top_id, root, report):
    field = "photos[{}]".format(index)
    if not isinstance(photo, dict):
        report.error(field, "photo.invalid", "photo must be an object")
        return None

    errors_before = len(report.errors)
    missing_before = len(report.missing_fields)

    photo_id = _capture_id(photo.get("capture_id"), field + ".capture_id", report)
    if photo_id is not None and top_id is not None and photo_id != top_id:
        report.error(
            field + ".capture_id",
            "capture_id.mismatch",
            "photo capture_id must equal the record capture_id",
        )

    info = _file_ref(photo, field, root, report)
    _camera(photo.get("camera"), field + ".camera", root, report)
    _source(photo.get("source"), field + ".source", report)
    _license(photo.get("license"), field + ".license", report)
    coverage = _coverage(photo.get("coverage"), field + ".coverage", report)

    if (
        coverage is None
        or info is None
        or len(report.errors) != errors_before
        or len(report.missing_fields) != missing_before
    ):
        return None
    return {"field": field, "info": info, "coverage": coverage}


def check(record, root):
    """Validate one physical-vehicle capture record; see the module docstring.

    Args:
        record: decoded JSON object in the interface documented above.
        root: directory (``pathlib.Path`` or path-like) containing every
            referenced file.

    Returns:
        A JSON-serialisable dict with ``ok``, ``capture_id``, ``files``,
        ``missing`` and ``errors`` as documented in the module docstring.

    The function never mutates ``record`` or any file, never follows a
    reference outside ``root``, and has no old-capture or built-in asset
    fallback.  It collects findings instead of raising on malformed metadata.
    """
    report = _Report()
    resolved_root = _root_directory(root, report)

    if not isinstance(record, dict):
        report.error("$", "record.not_object", "record must be a JSON object")
        report.missing("capture_id")
        report.missing("scans")
        for region in _REQUIRED_REGIONS:
            report.missing("scans." + region)
        report.missing("photos")
        for area in _REQUIRED_COVERAGE:
            report.missing("photos.coverage." + area)
        return report.result(None)

    top_id = _capture_id(record.get("capture_id"), "capture_id", report)

    scans = record.get("scans")
    scan_infos = []
    if scans is None:
        report.missing("scans")
        for region in _REQUIRED_REGIONS:
            report.missing("scans." + region)
    elif not isinstance(scans, dict):
        report.error("scans", "scans.invalid", "scans must be an object keyed by region")
    else:
        for region in _REQUIRED_REGIONS:
            base = "scans." + region
            scan = scans.get(region)
            if scan is None:
                report.missing(base)
            elif not isinstance(scan, dict):
                report.error(base, "scan.invalid", "scan must be an object")
            else:
                info = _scan(scan, region, top_id, resolved_root, report)
                if info is not None:
                    scan_infos.append((region, info))

    seen_scan_paths = set()
    seen_scan_digests = set()
    for region, info in scan_infos:
        if info["path"] in seen_scan_paths or info["sha256"] in seen_scan_digests:
            report.error(
                "scans." + region,
                "scan.duplicate_asset",
                "the three body regions must use distinct scan files and digests",
            )
        seen_scan_paths.add(info["path"])
        seen_scan_digests.add(info["sha256"])

    photos = record.get("photos")
    coverage_found = set()
    if photos is None:
        report.missing("photos")
    elif not isinstance(photos, list):
        report.error("photos", "photos.invalid", "photos must be an array")
    elif not photos:
        report.error("photos", "photos.empty", "at least one photo is required")
    else:
        accepted_photos = []
        for index, photo in enumerate(photos):
            entry = _photo(photo, index, top_id, resolved_root, report)
            if entry is not None:
                accepted_photos.append(entry)

        seen_photo_paths = set()
        seen_photo_digests = set()
        for entry in accepted_photos:
            info = entry["info"]
            if (
                info["path"] in seen_photo_paths
                or info["sha256"] in seen_photo_digests
            ):
                report.error(
                    entry["field"],
                    "photo.duplicate_file",
                    "each photo must reference a distinct file and digest",
                )
                continue
            seen_photo_paths.add(info["path"])
            seen_photo_digests.add(info["sha256"])
            coverage_found.update(entry["coverage"])

    for area in _REQUIRED_COVERAGE:
        if area not in coverage_found:
            report.missing("photos.coverage." + area)

    return report.result(top_id)


def _self_test():
    """Run synthetic fixtures through check(); writes only inside a temp dir."""
    import tempfile

    with tempfile.TemporaryDirectory(prefix="capture-asset-selftest-") as temp:
        parent = Path(temp)
        root = parent / "capture"
        root.mkdir()

        payloads = {
            "scans/exterior.ply": b"exterior snapshot for asset self-test\n",
            "scans/cabin.ply": b"cabin snapshot for asset self-test\n",
            "scans/underbody.ply": b"underbody snapshot for asset self-test\n",
            "photos/exterior.png": b"synthetic exterior image bytes\n",
            "photos/cabin.png": b"synthetic cabin image bytes\n",
            "photos/underbody.png": b"synthetic underbody image bytes\n",
            "calibration/cam.json": b'{"calibrated":true,"synthetic":true}\n',
        }
        for relative, data in payloads.items():
            target = root.joinpath(*relative.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        digests = {
            relative: hashlib.sha256(data).hexdigest()
            for relative, data in payloads.items()
        }

        capture_id = "CAP-R37-0001"
        calibration = {
            "path": "calibration/cam.json",
            "sha256": digests["calibration/cam.json"],
        }
        source = {"kind": "physical_capture", "record": "self-test-field-event"}

        def make_record():
            scans = {}
            for region in _REQUIRED_REGIONS:
                relative = "scans/" + region + ".ply"
                scans[region] = {
                    "capture_id": capture_id,
                    "kind": "measured_scan",
                    "path": relative,
                    "sha256": digests[relative],
                    "source": dict(source),
                }
            photos = []
            for area in _REQUIRED_COVERAGE:
                relative = "photos/" + area + ".png"
                photos.append(
                    {
                        "capture_id": capture_id,
                        "path": relative,
                        "sha256": digests[relative],
                        "coverage": [area],
                        "camera": {
                            "calibrated": True,
                            "calibration_id": "cam-cal-synthetic",
                            "record": dict(calibration),
                        },
                        "source": dict(source),
                        "license": {"id": "CC-BY-4.0", "usable": True},
                    }
                )
            return {
                "capture_id": capture_id,
                "scans": scans,
                "photos": photos,
            }

        def has_code(result, code):
            return any(error["code"] == code for error in result["errors"])

        empty = check({}, root)
        assert empty["ok"] is False
        for field in (
            "capture_id",
            "scans.exterior",
            "scans.cabin",
            "scans.underbody",
            "photos",
            "photos.coverage.exterior",
            "photos.coverage.cabin",
            "photos.coverage.underbody",
        ):
            assert field in empty["missing"], field

        good = check(make_record(), root)
        assert good["ok"] is True and not good["errors"] and not good["missing"]

        mismatch = make_record()
        mismatch["scans"]["cabin"]["capture_id"] = "CAP-R37-OTHER"
        assert has_code(check(mismatch, root), "capture_id.mismatch")

        traversal = make_record()
        traversal["scans"]["exterior"]["path"] = "../outside.bin"
        assert has_code(check(traversal, root), "path.unsafe")

        bad_digest = make_record()
        bad_digest["scans"]["underbody"]["sha256"] = "0" * 64
        assert has_code(check(bad_digest, root), "file.sha256_mismatch")

        model = make_record()
        model["scans"]["exterior"]["kind"] = "model"
        assert has_code(check(model, root), "scan.not_measured")

        no_underbody = make_record()
        no_underbody["photos"] = [
            photo
            for photo in no_underbody["photos"]
            if "underbody" not in photo["coverage"]
        ]
        result = check(no_underbody, root)
        assert result["ok"] is False
        assert "photos.coverage.underbody" in result["missing"]

        unlicensed = make_record()
        unlicensed["photos"][0]["license"]["usable"] = False
        result = check(unlicensed, root)
        assert has_code(result, "license.not_usable")
        assert "photos.coverage.exterior" in result["missing"]

        uncalibrated = make_record()
        uncalibrated["photos"][0]["camera"]["calibrated"] = False
        assert has_code(check(uncalibrated, root), "camera.not_calibrated")

        absent = make_record()
        absent["photos"][0]["path"] = "photos/absent.png"
        result = check(absent, root)
        assert has_code(result, "file.missing")
        assert "photos[0].path" in result["missing"]

        outside = parent / "outside.png"
        outside_bytes = b"synthetic bytes outside the capture root\n"
        outside.write_bytes(outside_bytes)
        link = root / "photos" / "escape.png"
        try:
            link.symlink_to(outside)
        except OSError:
            pass
        else:
            escape = make_record()
            escape["photos"][0]["path"] = "photos/escape.png"
            escape["photos"][0]["sha256"] = hashlib.sha256(outside_bytes).hexdigest()
            assert has_code(check(escape, root), "path.escape")

    print("asset self-test: ok")


if __name__ == "__main__":
    _self_test()
