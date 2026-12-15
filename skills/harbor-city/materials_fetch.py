"""Fetch the CC0 asphalt, pavers and light probes used by the city rig."""

import concurrent.futures
import hashlib
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / ".runtime/harbor-assets"
SPECS = {
    "aerial_asphalt_01": ["Diffuse", "Rough", "Displacement"],
    "pavement_02": ["Diffuse", "Displacement"],
    "kloppenheim_06_puresky": ["hdri"],
    "kloofendal_48d_partly_cloudy_puresky": ["hdri"],
}


def get(key):
    head = {"User-Agent": "HarborCityResearch/1.0 (art reference)"}
    meta = requests.get(
        "https://api.polyhaven.com/files/" + key, headers=head, timeout=22
    )
    meta.raise_for_status()
    items = []
    for typ in SPECS[key]:
        fmt = "hdr" if typ == "hdri" else "jpg"
        rec = meta.json()[typ]["2k"][fmt]
        url = rec["url"]
        dest = DEST / url.split("/")[-1]
        if (
            not dest.is_file()
            or hashlib.md5(dest.read_bytes()).hexdigest() != rec["md5"]
        ):
            for attempt in range(3):
                try:
                    res = requests.get(url, headers=head, timeout=45)
                    res.raise_for_status()
                    if hashlib.md5(res.content).hexdigest() != rec["md5"]:
                        raise ValueError("corrupt " + url)
                    dest.write_bytes(res.content)
                    break
                except Exception:
                    if attempt == 2:
                        raise
        items.append(
            dict(
                asset=key,
                credit="Poly Haven",
                page="https://polyhaven.com/a/" + key,
                license="CC0-1.0",
                url=url,
                sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
            )
        )
        print(dest.name, dest.stat().st_size, flush=True)
    return items


if __name__ == "__main__":
    DEST.mkdir(exist_ok=True, parents=True)
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        result = sum(list(ex.map(get, SPECS)), [])
    (ROOT / "research/2026-12-14-harbor-city/logs/materials.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
