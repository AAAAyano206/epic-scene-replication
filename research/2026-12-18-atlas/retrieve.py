"""Resume individual image downloads using the completed operation, without resubmission."""

import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import cv2

from atlas import RUN, cli


def fetch(tag):
    os.umask(0o077)
    target = RUN / (tag + "-rgb")
    target.mkdir(exist_ok=True)
    receipt = json.loads((RUN / (tag + ".receipt.json")).read_text())
    result = json.loads((RUN / (tag + ".result.json")).read_text())

    def get(pair):
        i, frame = pair
        item = frame["imageAsset"]
        p = target / f"frames_{i:02d}_image.jpg"
        if p.exists() and cv2.imread(str(p)) is not None:
            return
        tmp = p.with_suffix(".part")
        url = item["url"]
        if (
            urlsplit(url).hostname != "storage.googleapis.com"
            or not url.startswith("https://")
            or any(ch in url for ch in '"\r\n')
        ):
            raise ValueError("Check storage origin")
        proc = subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--max-time",
                "40",
                "--retry",
                "3",
                "--retry-all-errors",
                "--config",
                "-",
                "-o",
                str(tmp),
            ],
            input=f'url = "{url}"\n',
            text=True,
            check=False,
        )
        if proc.returncode:
            tmp.unlink(missing_ok=True)
            cli("assets", "download", item["assetId"], "--out", str(tmp))
        pixels = cv2.imread(str(tmp))
        if pixels is None or pixels.shape != (720, 1280, 3):
            raise ValueError(f"Bad image {i}")
        tmp.replace(p)

    print("Downloading images for", receipt["operation"], flush=True)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(get, enumerate(result["frames"])))
    print("Frames", len(result["frames"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "tag",
        choices=["chisel", "windows-chisel", "path", "windows-path", "witness-path"],
    )
    fetch(parser.parse_args().tag)
