"""Submit one depth-conditioned Cosmos job and resume only its saved identifier."""
from pathlib import Path
import hashlib
import json
import sys
import time

import requests


port, name = sys.argv[1:3]
api = f"http://127.0.0.1:{int(port)}/v1/videos"
work = Path(name)
work.mkdir(exist_ok=True)
record = work / "response.json"
movie = work / "result.mp4"
control = (Path("inputs") / f"{name}.mp4").resolve()
prompt = Path("prompt.txt").read_text().strip()
form = {
    "model": "nvidia/Cosmos3-Nano-Sim-Transfer",
    "prompt": prompt,
    "size": "832x480",
    "num_frames": "129",
    "fps": "30",
    "seed": "9652242",
    "control_hint": "depth",
    "control_path": str(control),
    "extra_params": json.dumps({"emphasize_control_in_prompt": False}),
}


def save(info: dict) -> None:
    temporary = record.with_suffix(".tmp")
    temporary.write_text(json.dumps(info, indent=2) + "\n")
    temporary.replace(record)


if record.exists():
    info = json.loads(record.read_text())
    assert "id" in info and info["name"] == name
else:
    info = {
        "name": name,
        "submitted": time.time(),
        "input_sha256": hashlib.sha256(control.read_bytes()).hexdigest(),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "parameters": {key: value for key, value in form.items() if key not in ("prompt", "control_path")},
    }
    save(info)
    response = requests.post(api, files=[(key, (None, value)) for key, value in form.items()], timeout=180)
    response.raise_for_status()
    job = response.json()
    info.update(id=job["id"], status=job["status"])
    save(info)
    print("submitted", name, info["id"], flush=True)

endpoint = f"{api}/{info['id']}"
while time.time() - info["submitted"] < 1600:
    response = requests.get(endpoint, timeout=45)
    response.raise_for_status()
    job = response.json()
    info["status"] = job["status"]
    save(info)
    if info["status"] == "completed":
        break
    if info["status"] in ("failed", "cancelled", "canceled"):
        raise RuntimeError(str(job.get("error"))[:800])
    time.sleep(3)
else:
    raise TimeoutError(name)

response = requests.get(f"{endpoint}/content", timeout=120)
response.raise_for_status()
assert response.content[4:8] == b"ftyp"
movie.write_bytes(response.content)
info["finished"] = time.time()
info["elapsed_s"] = round(info["finished"] - info["submitted"], 2)
info["output_sha256"] = hashlib.sha256(response.content).hexdigest()
save(info)
print(name, len(response.content), info["elapsed_s"], flush=True)
