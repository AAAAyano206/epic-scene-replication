"""Fetch the CC BY 4.0 car mesh and its licence. Refuse silently changed content."""

import hashlib
from pathlib import Path

import requests

folder = Path(__file__).resolve().parents[2] / ".runtime/harbor-vehicles"
folder.mkdir(parents=True, exist_ok=True)
root = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CarConcept/"
for name, key, expected in [
    (
        "CarConcept.glb",
        "glTF-Binary/CarConcept.glb",
        "c272098089d78c5cd9fd9f24ff50ee8acf8d932c55f2d55fc10adb6c8998966b",
    ),
    (
        "CarConcept-LICENSE.md",
        "LICENSE.md",
        "e11477f29eab33d1a5c9fc8534f931556faeb2e11a7fee9e4723d917fcfaee50",
    ),
]:
    file = folder / name
    if file.is_file():
        data = file.read_bytes()
    else:
        res = requests.get(root + key, timeout=60)
        res.raise_for_status()
        data = res.content
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError("Review updated upstream file before reuse: " + key)
    if not file.exists():
        file.write_bytes(data)
    print(name, expected)
