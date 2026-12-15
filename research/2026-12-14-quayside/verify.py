"""Offline, repeatable inspection of H3 receipts, the edit and its encoded sound."""
from pathlib import Path
import hashlib
import json
import subprocess as sp
import re
import struct

import cv2
import numpy as np

P = Path(__file__).resolve().parent
OUT, LOG, SHOTS = (P/n for n in ("outputs", "logs", "shots"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(name):
    return json.loads((LOG/name).read_text())


def save(target, obj):
    (LOG/target).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n")


def stills(movie, numbers, columns, width, filename):
    # Extract only unannotated frames from original videos.
    assert not len(numbers) % columns
    expr = '+'.join(f'eq(n,{f})' for f in numbers)
    grid = f"select='{expr}',scale={width}:-2,tile={columns}x{len(numbers)//columns}:padding=2"
    sp.run(["ffmpeg","-v","error","-nostdin","-y","-i",OUT/movie,"-an","-vf",grid,
            "-frames:v","1","-q:v","2","-update","1",SHOTS/filename],check=True)


def stream_data(movie):
    raw = sp.check_output(["ffprobe", "-v", "error", "-show_entries",
                           "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,duration,channels,sample_rate",
                           "-of", "json", movie])
    return {r['codec_type']: r for r in json.loads(raw)['streams']}


def check():
    audit, edit = read("audit.json"), read("cut.json")
    records = {j["name"]: j for j in audit["jobs"]}
    assert len(records) == len(list(LOG.glob("*.jsonl"))) == audit["requests"]
    src_frames = 0
    for j in records.values():
        for item in j['local_inputs']:
            assert sha(OUT/"keyframes"/item["name"]) == item["sha256"]
        r = read(j['name']+"-review.json")
        src_frames += int(r['source']['video']['nb_frames'])
        assert r['source']['sha256'] == sha(OUT/(j['name']+'.mp4'))
    final = OUT/'quayside.mp4'
    assert sha(final) == edit['sha256']
    assert sha(OUT/'review/v1.mp4') == read("cut-v1.json")['sha256']
    assert sha(OUT/'final-mix.wav') == read("mix.json")['output_sha256']
    preview = OUT/'quayside-screen.mp4'
    preview_info = stream_data(preview)
    assert int(preview_info['video']['nb_frames']) == edit['frames']
    assert float(preview_info['audio']['duration']) == edit['duration']
    sp.run(["ffmpeg","-v","error","-nostdin","-xerror","-i",preview,"-f","null","-"],check=True)
    streams = stream_data(final)
    video, sound = streams["video"], streams["audio"]
    assert (video["width"],video["height"],video["avg_frame_rate"]) == (1920,960,"24/1")
    assert int(video["nb_frames"]) == edit["frames"]
    assert sound["channels"] == 2 and sound["sample_rate"] == "48000"
    assert float(sound["duration"]) == float(video["duration"]) == edit["frames"]/24
    # Decode every output frame. Compare the crop in the edit list, not the
    # endpoint-conformed proxies. Normalized luma is insensitive to slight grading.
    cap = cv2.VideoCapture(str(final))
    count, equal, last, checks = 0, [], None, []
    for cut in edit["cuts"]:
        assert count == cut["record_in"]
        src = cv2.VideoCapture(str(OUT/(cut["take"]+".mp4")))
        src.set(cv2.CAP_PROP_POS_FRAMES,cut["source_first"])
        row = []
        for i in range(cut["frames"]):
            ret, img = src.read()
            valid, out = cap.read()
            assert ret and valid
            if last is not None and np.array_equal(last, out):
                equal.append(count)
            last = out
            if count < edit["frames"] - 18:
                def luma(x):
                    return cv2.resize(cv2.cvtColor(x,cv2.COLOR_BGR2GRAY),(168,84),
                                      interpolation=cv2.INTER_AREA).ravel()
                a = luma(img[cut['top']:cut['top']+672])
                row.append(float(np.corrcoef(a,luma(out))[0,1]))
            if cut["source_step"] == 2:
                src.grab()
            count += 1
        src.release()
        checks.append(dict(name=cut["take"], tested=len(row), min_corr=round(min(row),5),
                           median_corr=round(float(np.median(row)),5)))
    assert count == edit["frames"] and not cap.read()[0]
    cap.release()
    assert not equal and min(row["min_corr"] for row in checks) > 0.97, checks
    level = sp.run(["ffmpeg","-nostdin","-hide_banner","-xerror","-i",final,
                    "-af","ebur128=peak=true","-f","null","-"],capture_output=True,text=True,check=True)
    summary = level.stderr.rsplit("Summary:",1)[1]
    metrics = {k:float(re.search(rf"{k}:\s+([\d.-]+)",summary)[1]) for k in ["I","LRA","Peak"]}
    assert metrics["Peak"] < -1
    # Cross-template comparison uses the same text, seed, steps, different still.
    first = read("pursuit.json")
    alt = read("gallery.json")
    assert first["prompt_sha256"] == alt["prompt_sha256"] and first["seed"] == alt["seed"]
    assert records["pursuit"]["steps"] == records["gallery"]["steps"]
    delivery = dict(movie=str(final), sha256=sha(final), bytes=final.stat().st_size,
                    streams=streams, frames=count, identical_consecutive_frames=equal,
                    luma_checks_excluding_final_fade=checks, audio_ebu_r128=metrics,
                    source_frames=src_frames, submitted_seconds=audit['requested_seconds'],
                    source_files=len(records), final_takes=len(checks), original_scene_keyframes=len(list((P/"prompts").glob("art-*.txt"))),
                    preview_sha256=sha(preview), preview_streams=preview_info,
                    tools={"ffmpeg":sp.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
                           "opencv":cv2.__version__, "numpy":np.__version__})
    save("delivery.json", delivery)
    print(count, metrics, src_frames, min(c["min_corr"] for c in checks))
    stills("quayside.mp4", [0,98,122,184,222,263,296,333,369,383,396,432,448,495,532,580],
           4, 452, "film.jpg")
    stills("quayside.mp4", [270,294,308,329,365,389,396,403,419,435,455,486,504,516,531,544],
           4, 408, "chain-reaction.jpg")
    stills("review/v1.mp4",[270,350,385,452,482,525],3,432,"v1.jpg")
    stills("quayside.mp4",[246,354,399,532,562,637],3,432,"v2.jpg")
    stills("quayside.mp4",[333],1,1440,"turn.jpg")
    stills("quayside.mp4",[177],1,1440,"pursuit-film.jpg")
    stills("gallery-wide.mp4",[0,26,50,73,103,143],3,420,"night-review.jpg")
    entries = []
    for path in sorted(list((OUT/"keyframes").glob("*.png"))+list(OUT.glob("*.mp4"))+
                       [OUT/"review"/"v1.mp4",OUT/"final-mix.wav",OUT/"source-aligned.wav"]):
        sp.run(["git","check-ignore","-q",path],check=True,cwd=P)
        entries.append(dict(file=str(path.relative_to(P)),bytes=path.stat().st_size,sha256=sha(path)))
        if path.suffix == ".png":
            entries[-1]["width"],entries[-1]["height"] = struct.unpack(">II",path.read_bytes()[16:24])
    save("media.json", entries)


if __name__ == "__main__":
    check()
