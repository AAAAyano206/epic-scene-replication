#!/usr/bin/env python3
"""Validate and restore deduplicated film masters from checked pack files."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterable, Iterator


HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]
INDEX = HERE / "index.json"
READ_SIZE = 1024 * 1024
SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
PACK_RE = re.compile(r"pack-[0-9]{3,}\.part\Z")
SAFE_COMPONENT_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*\Z")


class ArchiveError(RuntimeError):
    """Raised when the archive is unsafe, incomplete, or corrupt."""


@dataclass(frozen=True)
class ChunkLocation:
    pack: Path
    offset: int
    length: int


@dataclass(frozen=True)
class Master:
    name: str
    sha256: str
    size: int
    chunks: tuple[str, ...]


@dataclass(frozen=True)
class Archive:
    index_sha256: str
    chunks: dict[str, ChunkLocation]
    masters: dict[str, Master]
    packs: tuple[tuple[Path, str, int, tuple[tuple[str, int, int], ...]], ...]


def fail(message: str) -> ArchiveError:
    return ArchiveError(message)


def require_int(value: object, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise fail(f"{field} must be an integer greater than or equal to {minimum}")
    return value


def require_sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or SHA256_RE.fullmatch(value) is None:
        raise fail(f"{field} must be a lowercase SHA-256 digest")
    return value


def safe_master_name(value: object) -> str:
    if not isinstance(value, str):
        raise fail("master name must be a string")
    path = PurePosixPath(value)
    parts = path.parts
    if (
        path.is_absolute()
        or len(parts) < 4
        or parts[0] != "research"
        or parts[2] != "outputs"
        or path.suffix.lower() != ".mp4"
        or any(part in ("", ".", "..") or SAFE_COMPONENT_RE.fullmatch(part) is None for part in parts)
    ):
        raise fail(f"unsafe master path in index: {value!r}")
    return value


def safe_pack_path(value: object) -> Path:
    if not isinstance(value, str):
        raise fail("pack path must be a string")
    recorded = PurePosixPath(value)
    expected_parent = PurePosixPath("research/2026-12-16-rail/masters")
    if recorded.parent != expected_parent or PACK_RE.fullmatch(recorded.name) is None:
        raise fail(f"unsafe pack path in index: {value!r}")
    candidate = HERE / recorded.name
    if candidate.is_symlink():
        raise fail(f"pack is a symbolic link: {candidate.name}")
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise fail(f"missing pack: {candidate.name}") from exc
    if resolved.parent != HERE or not resolved.is_file():
        raise fail(f"pack leaves the archive directory: {candidate.name}")
    return resolved


def file_sha256(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while data := stream.read(READ_SIZE):
            digest.update(data)
            size += len(data)
    return digest.hexdigest(), size


def load_archive() -> Archive:
    if INDEX.is_symlink():
        raise fail("index.json must not be a symbolic link")
    raw = INDEX.read_bytes()
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise fail(f"invalid index.json: {exc}") from exc
    if not isinstance(data, dict) or set(data) != {"masters", "parts"}:
        raise fail("index.json must contain exactly masters and parts")
    if not isinstance(data["masters"], dict) or not isinstance(data["parts"], dict):
        raise fail("masters and parts must be objects")

    chunks: dict[str, ChunkLocation] = {}
    packs = []
    pack_paths: set[Path] = set()
    for part_key, item in data["parts"].items():
        if not isinstance(part_key, str) or not part_key.isdecimal() or not isinstance(item, dict):
            raise fail(f"invalid part entry {part_key!r}")
        if set(item) != {"path", "sha256", "bytes", "pieces"}:
            raise fail(f"part {part_key} has unexpected fields")
        pack = safe_pack_path(item["path"])
        if pack.name != f"pack-{int(part_key):03d}.part":
            raise fail(f"part {part_key} does not match pack filename {pack.name}")
        if pack in pack_paths:
            raise fail(f"pack is listed more than once: {pack.name}")
        pack_paths.add(pack)
        pack_sha = require_sha256(item["sha256"], f"part {part_key} sha256")
        pack_size = require_int(item["bytes"], f"part {part_key} bytes", minimum=1)
        pieces = item["pieces"]
        if not isinstance(pieces, list) or not pieces:
            raise fail(f"part {part_key} has no pieces")

        parsed_pieces = []
        expected_offset = 0
        for piece_index, piece in enumerate(pieces):
            if not isinstance(piece, list) or len(piece) != 3:
                raise fail(f"part {part_key} piece {piece_index} is invalid")
            chunk_sha = require_sha256(piece[0], f"part {part_key} piece {piece_index} sha256")
            offset = require_int(piece[1], f"part {part_key} piece {piece_index} offset")
            length = require_int(piece[2], f"part {part_key} piece {piece_index} length", minimum=1)
            if offset != expected_offset or offset + length > pack_size:
                raise fail(f"part {part_key} has a gap, overlap, or out-of-range piece")
            location = ChunkLocation(pack, offset, length)
            previous = chunks.get(chunk_sha)
            if previous is not None and previous != location:
                raise fail(f"chunk {chunk_sha} has conflicting locations")
            chunks[chunk_sha] = location
            parsed_pieces.append((chunk_sha, offset, length))
            expected_offset += length
        if expected_offset != pack_size:
            raise fail(f"part {part_key} pieces do not cover the entire pack")
        packs.append((pack, pack_sha, pack_size, tuple(parsed_pieces)))

    masters: dict[str, Master] = {}
    for raw_name, item in data["masters"].items():
        name = safe_master_name(raw_name)
        if not isinstance(item, dict) or set(item) != {"sha256", "bytes", "chunks"}:
            raise fail(f"master {name} has unexpected fields")
        sha256 = require_sha256(item["sha256"], f"master {name} sha256")
        size = require_int(item["bytes"], f"master {name} bytes", minimum=1)
        chunk_list = item["chunks"]
        if not isinstance(chunk_list, list) or not chunk_list:
            raise fail(f"master {name} has no chunks")
        master_chunks = tuple(require_sha256(value, f"master {name} chunk") for value in chunk_list)
        try:
            reconstructed_size = sum(chunks[value].length for value in master_chunks)
        except KeyError as exc:
            raise fail(f"master {name} references missing chunk {exc.args[0]}") from exc
        if reconstructed_size != size:
            raise fail(f"master {name} chunk lengths total {reconstructed_size}, expected {size}")
        masters[name] = Master(name, sha256, size, master_chunks)

    if not masters or not packs:
        raise fail("archive must contain at least one master and one pack")
    return Archive(hashlib.sha256(raw).hexdigest(), chunks, masters, tuple(packs))


def read_chunk(location: ChunkLocation) -> Iterator[bytes]:
    remaining = location.length
    with location.pack.open("rb") as stream:
        stream.seek(location.offset)
        while remaining:
            data = stream.read(min(READ_SIZE, remaining))
            if not data:
                raise fail(f"short read from {location.pack.name} at offset {location.offset}")
            remaining -= len(data)
            yield data


def verify_packs(archive: Archive) -> None:
    for pack, expected_sha, expected_size, pieces in archive.packs:
        actual_sha, actual_size = file_sha256(pack)
        if (actual_sha, actual_size) != (expected_sha, expected_size):
            raise fail(
                f"pack verification failed for {pack.name}: "
                f"got {actual_size} bytes {actual_sha}, expected {expected_size} bytes {expected_sha}"
            )
        with pack.open("rb") as stream:
            for chunk_sha, offset, length in pieces:
                stream.seek(offset)
                digest = hashlib.sha256()
                remaining = length
                while remaining:
                    data = stream.read(min(READ_SIZE, remaining))
                    if not data:
                        raise fail(f"short read from {pack.name} at offset {offset}")
                    digest.update(data)
                    remaining -= len(data)
                if digest.hexdigest() != chunk_sha:
                    raise fail(f"chunk verification failed for {chunk_sha} in {pack.name}")


def selected_masters(archive: Archive, requested: list[str]) -> list[Master]:
    if not requested:
        return list(archive.masters.values())
    unknown = [name for name in requested if name not in archive.masters]
    if unknown:
        raise fail("unknown master: " + ", ".join(unknown))
    return [archive.masters[name] for name in requested]


def source_path(master: Master) -> Path:
    candidate = REPOSITORY.joinpath(*PurePosixPath(master.name).parts)
    current = REPOSITORY
    for component in PurePosixPath(master.name).parts:
        current = current / component
        if current.is_symlink():
            raise fail(f"local source path contains a symbolic link: {master.name}")
    return candidate


def verify_master(archive: Archive, master: Master, compare_source: bool) -> dict[str, object]:
    digest = hashlib.sha256()
    size = 0
    source = source_path(master)
    source_stream: BinaryIO | None = None
    source_state = "absent"
    if compare_source and source.exists():
        if not source.is_file():
            raise fail(f"local source is not a regular file: {master.name}")
        source_stream = source.open("rb")
        source_state = "matched"
    try:
        for chunk_sha in master.chunks:
            for data in read_chunk(archive.chunks[chunk_sha]):
                digest.update(data)
                size += len(data)
                if source_stream is not None and source_stream.read(len(data)) != data:
                    raise fail(f"local source differs from reconstructed bytes: {master.name}")
        if source_stream is not None and source_stream.read(1):
            raise fail(f"local source has trailing bytes: {master.name}")
    finally:
        if source_stream is not None:
            source_stream.close()
    actual_sha = digest.hexdigest()
    if size != master.size or actual_sha != master.sha256:
        raise fail(
            f"master verification failed for {master.name}: "
            f"got {size} bytes {actual_sha}, expected {master.size} bytes {master.sha256}"
        )
    return {
        "path": master.name,
        "bytes": size,
        "sha256": actual_sha,
        "chunks": len(master.chunks),
        "local_source": source_state if compare_source else "not-requested",
    }


def output_path(root: Path, master: Master) -> Path:
    target = root.joinpath(*PurePosixPath(master.name).parts)
    current = root
    for component in PurePosixPath(master.name).parts[:-1]:
        current = current / component
        if current.is_symlink():
            raise fail(f"output path contains a symbolic link: {current}")
        current.mkdir(exist_ok=True)
        if not current.is_dir():
            raise fail(f"output parent is not a directory: {current}")
    if target.is_symlink():
        raise fail(f"output target is a symbolic link: {target}")
    return target


def existing_matches(path: Path, master: Master) -> bool:
    if not path.exists():
        return False
    if not path.is_file():
        raise fail(f"output target is not a regular file: {path}")
    actual_sha, actual_size = file_sha256(path)
    if (actual_sha, actual_size) != (master.sha256, master.size):
        raise fail(f"refusing to overwrite a different existing file: {path}")
    return True


def restore_master(archive: Archive, master: Master, root: Path) -> dict[str, object]:
    target = output_path(root, master)
    if existing_matches(target, master):
        return {"path": str(target), "bytes": master.size, "sha256": master.sha256, "status": "existing"}

    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent, delete=False) as output:
            temporary_name = output.name
            digest = hashlib.sha256()
            size = 0
            for chunk_sha in master.chunks:
                for data in read_chunk(archive.chunks[chunk_sha]):
                    output.write(data)
                    digest.update(data)
                    size += len(data)
            output.flush()
            os.fsync(output.fileno())
        if size != master.size or digest.hexdigest() != master.sha256:
            raise fail(f"restored bytes failed verification for {master.name}")
        try:
            os.link(temporary_name, target)
        except FileExistsError:
            if not existing_matches(target, master):
                raise
        return {"path": str(target), "bytes": size, "sha256": digest.hexdigest(), "status": "restored"}
    finally:
        if temporary_name is not None:
            Path(temporary_name).unlink(missing_ok=True)


def prepare_output_root(value: str) -> Path:
    requested = Path(value).expanduser()
    if requested.exists() and requested.is_symlink():
        raise fail(f"output directory is a symbolic link: {requested}")
    requested.mkdir(parents=True, exist_ok=True)
    if not requested.is_dir():
        raise fail(f"output directory is not a directory: {requested}")
    return requested.resolve(strict=True)


def write_report(path_value: str, report: dict[str, object]) -> None:
    recorded = PurePosixPath(path_value)
    if recorded.parent != PurePosixPath(".") or not recorded.name.endswith(".json"):
        raise fail("report must be a JSON filename inside the masters directory")
    if SAFE_COMPONENT_RE.fullmatch(recorded.name) is None:
        raise fail("unsafe report filename")
    target = HERE / recorded.name
    if target.is_symlink():
        raise fail(f"report is a symbolic link: {target}")
    payload = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
    with tempfile.NamedTemporaryFile(prefix=f".{target.name}.", suffix=".tmp", dir=HERE, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="校验或还原去重分卷中的影片母版。未指定母版路径时处理索引中的全部母版。"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="列出母版，不读取分卷内容")
    mode.add_argument("--check-only", action="store_true", help="流式校验分卷和重组结果，不写影片")
    parser.add_argument("--output-dir", metavar="DIR", help="还原目标目录。写入模式必须指定")
    parser.add_argument("--report", metavar="FILE", help="把 --check-only 结果写入母版目录内的 JSON 文件")
    parser.add_argument("masters", nargs="*", metavar="MASTER", help="index.json 中的完整母版路径")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list and (args.output_dir or args.report or args.masters):
        raise fail("--list cannot be combined with output, report, or master selection")
    if args.check_only and args.output_dir:
        raise fail("--check-only cannot be combined with --output-dir")
    if args.report and not args.check_only:
        raise fail("--report requires --check-only")
    if not args.list and not args.check_only and not args.output_dir:
        raise fail("write mode requires --output-dir")

    archive = load_archive()
    if args.list:
        for master in archive.masters.values():
            print(f"{master.size:12d}  {master.sha256}  {master.name}")
        return 0

    masters = selected_masters(archive, args.masters)
    verify_packs(archive)
    if args.check_only:
        checked = [verify_master(archive, master, compare_source=True) for master in masters]
        report = {
            "schema": "deduplicated-master-verification-v1",
            "verified_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
            "index_sha256": archive.index_sha256,
            "pack_count": len(archive.packs),
            "packed_bytes": sum(item[2] for item in archive.packs),
            "master_count": len(checked),
            "masters": checked,
            "result": "passed",
        }
        if args.report:
            write_report(args.report, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    root = prepare_output_root(args.output_dir)
    restored = [restore_master(archive, master, root) for master in masters]
    print(json.dumps({"output_root": str(root), "masters": restored}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ArchiveError, OSError) as exc:
        print(f"restore.py: {exc}", file=sys.stderr)
        raise SystemExit(2)
