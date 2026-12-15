"""Fetch the two small OpenStreetMap extracts used by geography.py."""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".runtime" / "harbor-map"
CONFIG = {
    "harbor": {
        "center": (55.9765, -3.1690),
        "radius": 700,
        "filename": "harbor-osm.json",
    },
    "market": {
        "center": (51.9083, 4.4420),
        "radius": 720,
        "filename": "market-osm.json",
    },
}
ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)
USER_AGENT = "epic-scene-replication/1.0 research extract"


def query(variant: str) -> str:
    config = CONFIG[variant]
    lat, lon = config["center"]
    radius = config["radius"]
    return (
        f'[out:json][timeout:120];(way["building"](around:{radius},{lat},{lon});'
        f'way["highway"](around:{radius},{lat},{lon}););out tags geom;'
    )


def fetch(variant: str, force: bool = False) -> Path:
    config = CONFIG[variant]
    target = CACHE / config["filename"]
    if target.is_file() and not force:
        json.loads(target.read_text())
        return target
    CACHE.mkdir(parents=True, exist_ok=True)
    body = urllib.parse.urlencode({"data": query(variant)}).encode()
    errors = []
    for endpoint in ENDPOINTS:
        try:
            request = urllib.request.Request(
                endpoint, data=body, headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = response.read()
            data = json.loads(payload)
            if not isinstance(data.get("elements"), list):
                raise ValueError("response has no elements list")
            temporary = target.with_suffix(".json.download")
            temporary.write_bytes(payload)
            os.replace(temporary, target)
            return target
        except Exception as error:  # preserve all endpoint failures in the final error
            errors.append(f"{endpoint}: {type(error).__name__}: {error}")
            time.sleep(2)
    raise RuntimeError("OpenStreetMap extract failed\n" + "\n".join(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=CONFIG)
    parser.add_argument("--force", action="store_true")
    options = parser.parse_args()
    print(fetch(options.variant, options.force))
