"""Resolve exactly one scenario variable. Refuse to silently change an existing prompt."""

import argparse
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent
scenes = json.loads((root / "scenes.json").read_text())
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("folder", type=Path)
p.add_argument("scene", choices=scenes)
p.add_argument("--template", choices=["wide", "endpoints", "front"], default="wide")
p.add_argument("--name")
a = p.parse_args()
name = a.name or a.scene
if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
    p.error("Invalid take name")
body = (root / (a.template + ".txt")).read_text()
if body.count("{{setting}}") != 1:
    p.error("Invalid template")
f = a.folder / "prompts" / (name + ".txt")
f.parent.mkdir(exist_ok=True, parents=True)
rendered = body.replace("{{setting}}", scenes[a.scene])
if f.exists() and f.read_text() != rendered:
    p.error("Prompt snapshot already exists and differs")
if not f.exists():
    f.write_text(rendered)
