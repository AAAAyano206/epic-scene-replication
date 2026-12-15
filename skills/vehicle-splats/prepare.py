"""Fetch pinned public assets, preserving existing files and checking hashes."""

from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess, sys
from field import D, L, B, S, O, ROOT, sha, log

sys.path.append(str(ROOT / "skills/harbor-impact"))
from sound_mix import SOURCES

CARS = "https://huggingface.co/neelgajera09/beta-splatting-showcase-models/resolve/80ed7909658795dddb702620e45c9c3dcc47e18e/studio/"
DEPTH = "https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf/resolve/5426e4f0f36572d16453bbda7a8389317b1bef99/"


def prepare():
    for folder in (D, L, S, O / "inputs", D / "dav2", ROOT / ".runtime/impact/sound"):
        folder.mkdir(parents=True, exist_ok=True)
    found = []

    def get(path, url, digest):
        if not path.exists():
            with TemporaryDirectory(dir=path.parent) as temp:
                part = Path(temp) / "asset"
                subprocess.run(
                    [
                        "curl",
                        "-fL",
                        "--retry",
                        "3",
                        "--connect-timeout",
                        "20",
                        "-o",
                        str(part),
                        url,
                    ],
                    check=True,
                )
                if sha(part) != digest:
                    raise ValueError("Download failed checksum: " + url)
                part.rename(path)
        if sha(path) != digest:
            raise ValueError("Existing file differs: " + str(path))
        found.append(
            dict(
                path=str(path.relative_to(ROOT)),
                url=url,
                bytes=path.stat().st_size,
                sha256=digest,
            )
        )

    for car, digest in {
        "chevy": "1ceb3f203e39df215d5ebe51014dd1f469c6c028fae8c0e1fd526bf72eb49688",
        "dodge-durango": "4cea8ab848566440c947b71812001e7048c6f1ccf9b74152ffa902b1d82958df",
        "toyota-camry": "be79985176cc736a14228db9c367c30bffd133dde17b3ae50be4ef240c4a5b84",
    }.items():
        get(D / f"{car}.ply", CARS + car + "_3dgs.ply", digest)
    for name, digest in {
        "config.json": "c56698d3643dde1f83ea2212759e6b31a22b8f827246a36dd007ee8a22b3ff75",
        "model.safetensors": "3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70",
        "preprocessor_config.json": "d41175c0d889477ca8fc67191e540faef14baf6275157b3fdecf78469e6bbf84",
    }.items():
        get(D / "dav2" / name, DEPTH + name, digest)
    for key, (_, _, _, url, sig) in SOURCES.items():
        get(ROOT / f".runtime/impact/sound/{key}.mp3", url, sig)
    log(L / "downloads.json", found)
    print("verified", len(found))


def index():
    paths = [
        *sorted(O.glob("*.ply")),
        *sorted(O.glob("*.wav")),
        *sorted(O.glob("*.mp4")),
        *sorted(O.glob("*.html")),
        *sorted(O.glob("*.npy")),
        *sorted((O / "inputs").glob("*.png")),
        B.parent / "2026-12-14-harbor-cascade/logs/pileup.json",
        D / "render.dylib",
        *sorted(Path(__file__).parent.glob("*.py")),
        *sorted(Path(__file__).parent.glob("*.cpp")),
        *sorted(Path(__file__).parent.glob("*.html")),
    ]
    files = [
        dict(path=str(p.relative_to(ROOT)), bytes=p.stat().st_size, sha256=sha(p))
        for p in paths
    ]
    log(L / "files.json", files)
    print("indexed", len(files))


if __name__ == "__main__":
    prepare()
    if "index" in sys.argv:
        index()
