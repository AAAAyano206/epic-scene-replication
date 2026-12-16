#!/usr/bin/env python3
"""Build the self-contained continuity storyboard viewer."""

from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path
import subprocess
from typing import Any


HERE = Path(__file__).resolve().parent
VEHICLES = {
    "R": "红车 · Ferrari F40",
    "B": "蓝车 · Porsche 911",
    "Y": "黄车 · Lamborghini Aventador",
    "G": "灰车 · McLaren 720S",
    "A": "白条 · 黑甲",
    "D": "双灯 · 黑乙",
}
REQUIRED = {
    "n",
    "start",
    "end",
    "act",
    "title",
    "action",
    "camera",
    "sound",
    "cut",
    "method",
    "old",
    "visible",
    "before",
    "after",
    "prop",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="把 shots.json 和旧版证据图打包为单文件离线分镜浏览器。"
    )
    parser.add_argument("--input", type=Path, default=HERE / "shots.json")
    parser.add_argument("--evidence", type=Path, default=HERE / "evidence")
    parser.add_argument("--output", type=Path, default=HERE / "board.html")
    parser.add_argument(
        "--audio",
        type=Path,
        default=HERE / "outputs" / "readthrough.m4a",
        help="可选的 300 秒配乐试读音轨。文件存在时嵌入离线页面。",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="即使默认音轨存在，也生成无声分镜浏览器。",
    )
    parser.add_argument(
        "--count",
        type=int,
        help="可选的镜头数断言。默认接受任意非空连续镜头表。",
    )
    parser.add_argument("--duration", type=float, default=300.0)
    parser.add_argument(
        "--allow-missing-evidence",
        action="store_true",
        help="只用于界面开发。正式交付不应启用。",
    )
    return parser.parse_args()


def finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate(
    shots: Any, expected_count: int | None, duration: float
) -> list[dict[str, Any]]:
    if not isinstance(shots, list):
        raise ValueError("shots.json 顶层必须是数组")
    if not shots:
        raise ValueError("shots.json 不能为空")
    if expected_count is not None and len(shots) != expected_count:
        raise ValueError(f"应有 {expected_count} 镜，实际为 {len(shots)} 镜")

    previous_end = 0.0
    acts: list[str] = []
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            raise ValueError(f"第 {index} 项必须是对象")
        missing = REQUIRED - shot.keys()
        extra = shot.keys() - REQUIRED
        if missing or extra:
            raise ValueError(
                f"第 {index} 镜字段不符，缺少 {sorted(missing)}，多出 {sorted(extra)}"
            )
        if shot["n"] != index:
            raise ValueError(f"第 {index} 项的 n 应为 {index}")
        if not finite_number(shot["start"]) or not finite_number(shot["end"]):
            raise ValueError(f"第 {index} 镜 start 和 end 必须是有限数字")
        start, end = float(shot["start"]), float(shot["end"])
        if abs(start - previous_end) > 0.001:
            raise ValueError(
                f"第 {index} 镜从 {start:.3f} 秒开始，上镜在 {previous_end:.3f} 秒结束"
            )
        if end <= start:
            raise ValueError(f"第 {index} 镜结束时间必须晚于开始时间")
        previous_end = end

        for field in (
            "act",
            "title",
            "action",
            "camera",
            "sound",
            "cut",
            "method",
            "visible",
            "prop",
        ):
            if not isinstance(shot[field], str):
                raise ValueError(f"第 {index} 镜 {field} 必须是字符串")
        for field in ("act", "title", "action", "camera", "sound", "cut", "method"):
            if not shot[field].strip():
                raise ValueError(f"第 {index} 镜 {field} 不能为空")
        if not isinstance(shot["old"], list) or any(
            not isinstance(item, int) or isinstance(item, bool) or not 1 <= item <= 74
            for item in shot["old"]
        ):
            raise ValueError(f"第 {index} 镜 old 只能包含 1 至 74 的整数")
        if len(set(shot["old"])) != len(shot["old"]):
            raise ValueError(f"第 {index} 镜 old 不应有重复编号")
        visible = shot["visible"]
        if len(set(visible)) != len(visible) or any(code not in VEHICLES for code in visible):
            raise ValueError(f"第 {index} 镜 visible 只能使用不重复的 {''.join(VEHICLES)}")
        for field in ("before", "after"):
            state = shot[field]
            if not isinstance(state, dict) or set(state) != set(VEHICLES):
                raise ValueError(f"第 {index} 镜 {field} 必须完整包含 {''.join(VEHICLES)}")
            if any(not isinstance(value, str) or not value.strip() for value in state.values()):
                raise ValueError(f"第 {index} 镜 {field} 的车辆状态都必须是非空字符串")
        if shot["act"] not in acts:
            acts.append(shot["act"])

    if abs(previous_end - duration) > 0.001:
        raise ValueError(f"片尾应为 {duration:.3f} 秒，实际为 {previous_end:.3f} 秒")
    if len(acts) < 2:
        raise ValueError("至少需要两个幕名，才能检查章节转场")
    return shots


def encode_evidence(
    evidence_dir: Path, allow_missing: bool
) -> tuple[dict[str, str], list[int]]:
    images: dict[str, str] = {}
    missing: list[int] = []
    for number in range(1, 75):
        path = evidence_dir / f"{number:02d}.jpg"
        if not path.is_file():
            missing.append(number)
            continue
        data = path.read_bytes()
        if not data.startswith(b"\xff\xd8"):
            raise ValueError(f"{path} 不是 JPEG 文件")
        dimensions = jpeg_dimensions(data)
        if dimensions != (1152, 180):
            raise ValueError(f"{path} 应为 1152×180，实际为 {dimensions[0]}×{dimensions[1]}")
        images[str(number)] = "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
    if missing and not allow_missing:
        raise FileNotFoundError(
            "缺少旧版证据图 " + ", ".join(f"{number:02d}.jpg" for number in missing)
        )
    return images, missing


def script_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Read JPEG dimensions without adding an image-library dependency."""
    offset = 2
    while offset + 9 < len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        marker = data[offset + 1]
        offset += 2
        if marker in {0xD8, 0xD9}:
            continue
        if offset + 2 > len(data):
            break
        size = int.from_bytes(data[offset : offset + 2], "big")
        if size < 2 or offset + size > len(data):
            break
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            height = int.from_bytes(data[offset + 3 : offset + 5], "big")
            width = int.from_bytes(data[offset + 5 : offset + 7], "big")
            return width, height
        offset += size
    raise ValueError("无法读取 JPEG 尺寸")


def encode_audio(path: Path, duration: float) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    mime_types = {
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".aac": "audio/aac",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".ogg": "audio/ogg",
        ".opus": "audio/ogg",
    }
    mime = mime_types.get(path.suffix.lower())
    if mime is None:
        raise ValueError(f"不支持的试读音轨格式 {path.suffix}")
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        audio_duration = float(result.stdout.strip())
    except (FileNotFoundError, subprocess.CalledProcessError, ValueError) as error:
        raise ValueError(f"无法核对试读音轨 {path}") from error
    if abs(audio_duration - duration) > 0.5:
        raise ValueError(
            f"试读音轨应约为 {duration:.3f} 秒，实际为 {audio_duration:.3f} 秒"
        )
    data = path.read_bytes()
    return {
        "name": path.name,
        "duration": audio_duration,
        "bytes": len(data),
        "src": f"data:{mime};base64," + base64.b64encode(data).decode("ascii"),
    }


def main() -> None:
    args = parse_args()
    shots = validate(json.loads(args.input.read_text(encoding="utf-8")), args.count, args.duration)
    evidence, missing = encode_evidence(args.evidence, args.allow_missing_evidence)
    audio = None if args.no_audio else encode_audio(args.audio, args.duration)
    meta = {
        "duration": args.duration,
        "count": len(shots),
        "missingEvidence": missing,
        "vehicles": VEHICLES,
        "audio": audio,
    }
    meta["maps"] = {slug: "data:image/svg+xml;base64," + base64.b64encode(
        (HERE/"maps"/(slug+".svg")).read_bytes()).decode("ascii")
        for slug in ("pass","rail","impact","bridge")}
    html = TEMPLATE.replace("__SHOTS__", script_json(shots))
    html = html.replace("__EVIDENCE__", script_json(evidence))
    html = html.replace("__META__", script_json(meta))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    size_mib = args.output.stat().st_size / 1024 / 1024
    print(
        f"写入 {args.output}，{len(shots)} 镜，嵌入 {len(evidence)} 张旧版证据图，"
        f"试读音轨 {'已嵌入' if audio else '未嵌入'}，{size_mib:.2f} MiB"
    )


TEMPLATE = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>《潮汐线》第二稿 · 导演分镜</title>
<style>
:root{--ink:#f5f4ef;--muted:#aaaeb7;--line:#30343d;--panel:#16191f;--panel2:#1c2028;--accent:#f5b747;--blue:#60a5fa;--red:#ef6461;--green:#5ec39a;--gray:#7d8491;--shadow:0 14px 42px rgba(0,0,0,.24)}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#0d0f13;color:var(--ink);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Noto Sans CJK SC",sans-serif}button{font:inherit}button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--accent);outline-offset:2px}.shell{max-width:1500px;margin:auto;padding:22px}.top{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:20px;align-items:end;margin-bottom:18px}.eyebrow{color:var(--accent);font-weight:750;letter-spacing:.12em}.top h1{font-size:clamp(28px,4vw,52px);line-height:1.05;margin:7px 0 8px;letter-spacing:-.04em}.top p{margin:0;color:var(--muted);max-width:850px}.count{text-align:right;color:var(--muted)}.count strong{display:block;color:var(--ink);font-size:30px;line-height:1}
.player{position:sticky;top:0;z-index:10;background:rgba(13,15,19,.94);backdrop-filter:blur(18px);padding:12px 0 10px;border-bottom:1px solid #242832}.controls{display:grid;grid-template-columns:auto auto auto auto minmax(80px,1fr) auto;gap:8px;align-items:center}.btn{border:1px solid var(--line);background:var(--panel2);color:var(--ink);border-radius:9px;padding:8px 11px;cursor:pointer}.btn:hover{border-color:#5a616d}.btn:disabled{opacity:.45;cursor:default}.play{background:var(--accent);color:#17120a;border-color:var(--accent);font-weight:800;min-width:82px}.clock{font-variant-numeric:tabular-nums;font-weight:750;min-width:112px;text-align:right}.scrub{width:100%;accent-color:var(--accent)}.acts{display:flex;gap:6px;overflow:auto;padding:9px 0 0;scrollbar-width:thin}.act{white-space:nowrap;border:1px solid var(--line);border-radius:999px;padding:5px 10px;background:transparent;color:var(--muted);cursor:pointer}.act.active{color:#121212;background:var(--accent);border-color:var(--accent)}
.timeline{position:relative;display:flex;height:64px;margin:15px 0 22px;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#101217}.segment{min-width:3px;border:0;border-right:1px solid rgba(255,255,255,.09);padding:0;background:#242934;cursor:pointer;position:relative}.segment:nth-child(4n+2){background:#292e3a}.segment:hover,.segment.active{background:var(--accent)}.segment span{position:absolute;inset:0;display:grid;place-items:center;color:#d8dbe2;font-size:10px;overflow:hidden}.segment.active span{color:#17120a;font-weight:800}.playhead{position:absolute;z-index:3;top:0;bottom:0;width:2px;background:#fff;pointer-events:none;box-shadow:0 0 9px rgba(255,255,255,.8)}
.layout{display:grid;grid-template-columns:minmax(0,1.28fr) minmax(390px,.72fr);gap:18px}.card{background:var(--panel);border:1px solid var(--line);border-radius:15px;box-shadow:var(--shadow)}.main{padding:20px}.shot-head{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;border-bottom:1px solid var(--line);padding-bottom:15px}.shot-no{color:var(--accent);font-weight:850;font-size:13px;letter-spacing:.08em}.shot-title{font-size:clamp(23px,3vw,38px);line-height:1.15;margin:4px 0 0}.time{text-align:right;font-variant-numeric:tabular-nums;color:var(--muted);white-space:nowrap}.time strong{color:var(--ink);display:block;font-size:18px}.badges{display:flex;flex-wrap:wrap;gap:7px;margin:15px 0}.badge{border:1px solid var(--line);border-radius:999px;padding:4px 9px;color:#d9dbe0}.badge.method{font-weight:750}.badge.method.reshoot{border-color:#8d4f39;background:#381e16;color:#ffb49a}.badge.method.recut{border-color:#7a5928;background:#342714;color:#ffd998}.badge.method.retain{border-color:#327159;background:#152c23;color:#9ce6c3}.badge.method.other{border-color:#5a5f6a;background:#252831;color:#d7d9df}.badge.act{border-color:#35587a;background:#172738;color:#a8d5ff}.section{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}.label{color:var(--muted);font-size:11px;letter-spacing:.12em;font-weight:800;margin-bottom:5px}.copy{font-size:16px;margin:0;white-space:pre-wrap}.director{display:grid;grid-template-columns:1fr 1fr;gap:14px}.director>div{background:#11141a;border-radius:10px;padding:12px}.cut{color:#ffd78d}.sound{color:#c9e6ff}.prop{border-left:3px solid var(--green);padding:9px 12px;background:#10201a;border-radius:0 9px 9px 0}
.reference{margin-top:18px}.reference-head{display:flex;align-items:end;justify-content:space-between;gap:12px;margin-bottom:8px}.reference-head small{color:var(--muted)}.ref-tabs{display:flex;gap:5px;flex-wrap:wrap}.ref-tab{border:1px solid var(--line);background:#101319;color:var(--muted);border-radius:7px;padding:3px 7px;cursor:pointer}.ref-tab.active{color:#16110a;background:var(--accent);border-color:var(--accent)}.ref-frame{aspect-ratio:6.4/1;background:#0a0c0f;border:1px solid var(--line);border-radius:10px;overflow:hidden;display:grid;place-items:center;color:var(--muted)}.ref-frame img{display:block;width:100%;height:100%;object-fit:contain}.ref-note{margin-top:7px;color:#aeb2bc;font-size:12px}.empty{padding:25px;text-align:center}
.side{padding:17px;align-self:start;position:sticky;top:132px}.side h2{font-size:17px;margin:0 0 13px}.visible-row{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}.car-chip{border:1px solid var(--line);color:#777d88;border-radius:8px;padding:6px 8px}.car-chip.seen{color:#fff;border-color:#57606e;background:#272c35}.car-chip[data-code=R].seen{border-color:#a94b4b}.car-chip[data-code=B].seen{border-color:#3f70a5}.car-chip[data-code=Y].seen{border-color:#997427}.car-chip[data-code=G].seen{border-color:#67607e}.car-chip[data-code=A].seen,.car-chip[data-code=D].seen{border-color:#8a8d94}.state-head,.state-row{display:grid;grid-template-columns:70px 1fr 20px 1fr;gap:8px;align-items:start}.state-head{font-size:11px;color:var(--muted);font-weight:800;padding:0 8px 7px}.state-row{padding:9px 8px;border-top:1px solid #282c34}.state-row.changed{background:#1b1f27}.car-name{font-weight:800}.arrow{color:#666;text-align:center}.state{color:#c7cad1;font-size:13px}.state strong{display:none}.help{margin-top:15px;padding-top:13px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}.warning{background:#30200f;border:1px solid #6e4d24;color:#ffd28a;padding:10px;border-radius:9px;margin-bottom:14px}
@media(max-width:960px){.layout{grid-template-columns:1fr}.side{position:static}.top{grid-template-columns:1fr}.count{text-align:left}.count strong{display:inline;margin-right:7px}.player{top:0}.timeline{height:54px}}@media(max-width:600px){.shell{padding:14px}.main{padding:15px}.controls{grid-template-columns:repeat(4,auto)}.scrub{grid-column:1/-1;grid-row:2}.clock{grid-column:1/-1;grid-row:3;text-align:left}.director{grid-template-columns:1fr}.state-head,.state-row{grid-template-columns:58px 1fr}.state-head span:nth-child(3),.state-head span:nth-child(4),.arrow{display:none}.state:nth-child(4){grid-column:2}.state strong{display:block;color:var(--muted);font-size:10px}.shot-head{display:block}.time{text-align:left;margin-top:8px}.top h1{font-size:34px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
.timeline-wrap{overflow-x:auto;scrollbar-width:thin;scrollbar-color:#4d535d #12151a}.timeline{min-width:1530px;height:48px;margin:8px 0 12px}.timeline-wrap{margin-bottom:10px}.segment span{font-size:11px}.help{line-height:1.6}
@media (max-width:960px){.timeline{min-width:2460px;height:40px}.acts{padding-bottom:5px}.segment span{font-size:12px}}
</style>
</head>
<body>
<div class="shell">
  <header class="top">
    <div><div class="eyebrow">CONTINUITY BOARD · V2</div><h1>《潮汐线》第二稿</h1><p>逐镜导演稿与车辆连续性检查。证据图来自第一版成片，只用来说明修改依据，不代表第二稿已经拍摄。</p></div>
    <div class="count"><strong id="shot-count">74</strong>镜 · <span id="total-time">05:00</span></div>
  </header>
  <section class="player" aria-label="分镜播放控制">
    <div class="controls">
      <button class="btn" id="prev" aria-label="上一镜">←</button>
      <button class="btn play" id="play">播放</button>
      <button class="btn" id="mute" aria-label="静音">静音</button>
      <button class="btn" id="next" aria-label="下一镜">→</button>
      <input class="scrub" id="scrub" type="range" min="0" max="300" step="0.04" value="0" aria-label="全片时间">
      <div class="clock"><span id="now">00:00.00</span> / <span id="duration">05:00.00</span></div>
    </div>
    <nav class="acts" id="acts" aria-label="章节"></nav>
  </section>
  <div class="timeline-wrap"><div class="timeline" id="timeline" aria-label="全片镜头时间线"><i class="playhead" id="playhead"></i></div></div>
  <div class="layout">
    <main class="card main">
      <div class="shot-head">
        <div><div class="shot-no" id="shot-no">镜头 01</div><h2 class="shot-title" id="title"></h2></div>
        <div class="time"><strong id="range"></strong><span id="length"></span></div>
      </div>
      <div class="badges"><span class="badge" id="act"></span><span class="badge method" id="method"></span><span class="badge" id="old"></span></div>
      <section><div class="label">画面动作</div><p class="copy" id="action"></p></section>
      <section class="section director"><div><div class="label">摄影机与调度</div><p class="copy" id="camera"></p></div><div><div class="label">声音</div><p class="copy sound" id="sound"></p></div></section>
      <section class="section"><div class="label">切镜条件</div><p class="copy cut" id="cut"></p></section>
      <section class="section"><div class="label">证据与道具</div><p class="copy prop" id="prop"></p></section>
      <section class="section" id="blocking" hidden><div class="label">第二稿调度图　·　从左向右行驶　·　点图放大</div>
          <button id="expand" style="cursor:zoom-in;background:none;border:0;padding:0;width:100%"><img id="map" alt="关键车序变化" style="width:100%;display:block;border-radius:8px"></button>
        </section>
        <section class="reference">
        <div class="reference-head"><div><div class="label">第一版对应证据</div><small>每张依次为旧镜头的首帧、中帧、末帧</small></div><div class="ref-tabs" id="ref-tabs"></div></div>
        <div class="ref-frame" id="ref-frame"></div>
        <div class="ref-note">旧片证据只回答“原来剪了什么”。第二稿里标为补拍的镜头目前没有新画面。</div>
      </section>
    </main>
    <aside class="card side">
      <div class="warning" id="warning" hidden></div>
      <h2>本镜车辆</h2>
      <div class="visible-row" id="visible"></div>
      <div class="state-head"><span>车辆</span><span>切入前</span><span></span><span>切出后</span></div>
      <div id="states"></div>
      <div class="help">键盘 ← → 切镜，空格播放或暂停。播放会按试读时间翻页。停在一镜可细看调度图和原版抽帧。</div>
    </aside>
  </div>
</div>
<dialog id="zoom" style="padding:0;border:0;background:#0d0f13;color:white;max-width:96vw;max-height:94vh"><button id="close" class="btn" style="float:right">关闭</button><img id="enlarged" alt="全幅车序图" style="display:block;max-width:95vw;max-height:84vh"></dialog>
<audio id="audio-track" preload="auto" hidden></audio>
<script type="application/json" id="shots-data">__SHOTS__</script>
<script type="application/json" id="evidence-data">__EVIDENCE__</script>
<script type="application/json" id="meta-data">__META__</script>
<script>
(()=>{
const shots=JSON.parse(document.getElementById('shots-data').textContent);
const evidence=JSON.parse(document.getElementById('evidence-data').textContent);
const meta=JSON.parse(document.getElementById('meta-data').textContent);
const $=id=>document.getElementById(id);
const vehicles=meta.vehicles;
const audio=$('audio-track');
let audioAvailable=Boolean(meta.audio&&meta.audio.src),audioClock=audioAvailable;
let index=0,time=0,playing=false,last=0,refNumber=null,pendingAudioTime=0;
if(audioAvailable){audio.src=meta.audio.src;audio.title=meta.audio.name;$('mute').title=meta.audio.name}else{$('mute').textContent='无音轨';$('mute').disabled=true}
const fmt=(seconds,frames=false)=>{const minutes=Math.floor(seconds/60),rest=seconds-minutes*60;return String(minutes).padStart(2,'0')+':'+rest.toFixed(frames?2:0).padStart(frames?5:2,'0')};
const methodKind=value=>value.includes('补拍')?'reshoot':value.includes('改剪')?'recut':(value.includes('保留')||value.includes('原片'))?'retain':'other';
const acts=[];
shots.forEach((shot,i)=>{let act=acts.find(item=>item.name===shot.act);if(!act){act={name:shot.act,index:i,start:shot.start,end:shot.end};acts.push(act)}else act.end=shot.end});
$('shot-count').textContent=shots.length;$('total-time').textContent=fmt(meta.duration);$('duration').textContent=fmt(meta.duration,true);$('scrub').max=meta.duration;
const actColors=['#f5b747','#60a5fa','#5ec39a','#ef7f79','#ae8dd8','#74c9cc'];
acts.forEach((item,i)=>{const b=document.createElement('button');b.className='act';b.textContent=item.name;b.onclick=()=>seek(item.start);b.dataset.index=i;$('acts').append(b)});
shots.forEach((shot,i)=>{const b=document.createElement('button');b.className='segment '+methodKind(shot.method);b.style.flex=String(shot.end-shot.start);b.title=`${String(shot.n).padStart(2,'0')} · ${shot.title} · ${fmt(shot.start,true)} · ${shot.method}`;const span=document.createElement('span');span.textContent=(shot.end-shot.start)>2.2?shot.n:'';b.append(span);b.onclick=()=>seek(shot.start);b.dataset.index=i;$('timeline').insertBefore(b,$('playhead'))});
Object.entries(vehicles).forEach(([code,name])=>{const el=document.createElement('span');el.className='car-chip';el.dataset.code=code;el.textContent=code+' · '+name.split(' · ')[0];$('visible').append(el)});
function shotAt(t){let lo=0,hi=shots.length-1;while(lo<=hi){const mid=(lo+hi)>>1,s=shots[mid];if(t<s.start)hi=mid-1;else if(t>=s.end)lo=mid+1;else return mid}return Math.min(shots.length-1,Math.max(0,lo))}
function renderReference(shot){$('ref-tabs').replaceChildren();const old=shot.old;refNumber=old.includes(refNumber)?refNumber:(old[0]??null);if(!old.length){$('ref-frame').innerHTML='<div class="empty">第二稿新增镜头，没有可直接对应的旧版镜头</div>';return}old.forEach(number=>{const b=document.createElement('button');b.className='ref-tab'+(number===refNumber?' active':'');b.textContent='旧 '+String(number).padStart(2,'0');b.onclick=()=>{refNumber=number;renderReference(shot)};$('ref-tabs').append(b)});const src=evidence[String(refNumber)];$('ref-frame').replaceChildren();if(src){const img=new Image();img.src=src;img.alt=`第一版定剪第 ${refNumber} 镜的首帧、中帧和末帧`;img.loading='eager';$('ref-frame').append(img)}else $('ref-frame').innerHTML='<div class="empty">这张旧版证据图尚未生成</div>'}
$('expand').onclick=()=>{if(playing)toggle();$('enlarged').src=$('map').src;$('zoom').showModal()};
$('close').onclick=()=> $('zoom').close();
function renderShot(nextIndex){index=nextIndex;const shot=shots[index];
  const n=shot.n, key=n>=14&&n<=23?'pass':n>=26&&n<=30?'rail':n>=45&&n<=53?'impact':n>=54&&n<=64?'bridge':'';
  $('blocking').hidden=!key;if(key)$('map').src=meta.maps[key];
  $('shot-no').textContent='镜头 '+String(shot.n).padStart(2,'0');$('title').textContent=shot.title;$('act').textContent=shot.act;$('method').textContent=shot.method;$('method').className='badge method '+methodKind(shot.method);$('old').textContent=shot.old.length?'参考旧版 '+shot.old.map(n=>String(n).padStart(2,'0')).join('、'):'第二稿新增';
  $('range').textContent=fmt(shot.start,true)+' – '+fmt(shot.end,true);$('length').textContent=(shot.end-shot.start).toFixed(2)+' 秒';
  ['action','camera','sound','cut','prop'].forEach(field=>$(field).textContent=shot[field]);
  document.querySelectorAll('.car-chip').forEach(el=>el.classList.toggle('seen',shot.visible.includes(el.dataset.code)));
  $('states').replaceChildren();Object.entries(vehicles).forEach(([code,name])=>{const row=document.createElement('div');row.className='state-row'+(shot.before[code]!==shot.after[code]?' changed':'');const car=document.createElement('div');car.className='car-name';car.textContent=code+' · '+name.split(' · ')[0];const before=document.createElement('div');before.className='state';const beforeLabel=document.createElement('strong');beforeLabel.textContent='切入前';before.append(beforeLabel,document.createTextNode(shot.before[code]));const arrow=document.createElement('div');arrow.className='arrow';arrow.textContent='→';const after=document.createElement('div');after.className='state';const afterLabel=document.createElement('strong');afterLabel.textContent='切出后';after.append(afterLabel,document.createTextNode(shot.after[code]));row.append(car,before,arrow,after);$('states').append(row)});
  document.querySelectorAll('.segment').forEach((el,i)=>el.classList.toggle('active',i===index));
  document.querySelectorAll('#acts .act').forEach((el,i)=>el.classList.toggle('active',acts[i].name===shot.act));renderReference(shot);
  for(const [group,target] of [['.timeline-wrap','.segment.active'],['#acts','#acts .act.active']]){
    const rail=document.querySelector(group),el=document.querySelector(target);if(!rail||!el)continue;
    const a=rail.getBoundingClientRect(),b=el.getBoundingClientRect();
    if(b.left<a.left||b.right>a.right)rail.scrollLeft+=b.left-a.left-(a.width-b.width)/2;
  }
}
function update(t,force=false){time=Math.max(0,Math.min(meta.duration,t));const next=shotAt(time);if(force||next!==index)renderShot(next);$('now').textContent=fmt(time,true);$('scrub').value=time;$('playhead').style.left=(time/meta.duration*100)+'%'}
function warn(text){const box=$('warning');box.hidden=false;box.textContent=box.textContent?box.textContent+' '+text:text}
function setPlaying(value){playing=value;$('play').textContent=playing?'暂停':'播放';$('play').setAttribute('aria-label',playing?'暂停分镜':'播放分镜')}
function syncAudioTime(){pendingAudioTime=time;if(audioClock&&audio.readyState>0){try{audio.currentTime=pendingAudioTime}catch(_error){warn('音频暂时无法定位，加载完成后会再次同步。')}}}
function seek(t){update(t,true);syncAudioTime()}
async function toggle(){
  if(playing){setPlaying(false);if(audioAvailable)audio.pause();return}
  if(time>=meta.duration)seek(0);setPlaying(true);last=performance.now();
  if(audioClock){try{syncAudioTime();await audio.play()}catch(_error){audioClock=false;warn('浏览器没有启动试读音轨，已改用无声分镜计时。')}}
  if(!playing){if(audioAvailable)audio.pause();return}last=performance.now();requestAnimationFrame(tick)
}
function tick(now){if(!playing)return;const delta=(now-last)/1000;last=now;update(audioClock?audio.currentTime:time+delta);if(time>=meta.duration||(audioClock&&audio.ended)){setPlaying(false);return}requestAnimationFrame(tick)}
$('play').onclick=toggle;$('prev').onclick=()=>seek(shots[Math.max(0,index-1)].start);$('next').onclick=()=>seek(shots[Math.min(shots.length-1,index+1)].start);$('scrub').oninput=e=>seek(Number(e.target.value));
$('mute').onclick=()=>{if(!audioAvailable)return;audio.muted=!audio.muted;$('mute').textContent=audio.muted?'恢复声音':'静音';$('mute').setAttribute('aria-label',audio.muted?'恢复声音':'静音')};
audio.addEventListener('loadedmetadata',()=>{if(!audioClock)return;try{audio.currentTime=pendingAudioTime}catch(_error){audioClock=false;warn('音频无法定位，已改用无声分镜计时。')}});
audio.addEventListener('ended',()=>{update(meta.duration,true);setPlaying(false)});
audio.addEventListener('error',()=>{if(!audioAvailable)return;audioAvailable=false;audioClock=false;$('mute').textContent='音轨错误';$('mute').disabled=true;last=performance.now();warn('试读音轨读取失败，已改用无声分镜计时。')});
document.addEventListener('keydown',e=>{if(e.target.matches('input')||$('zoom').open)return;if(e.code==='Space'){if(e.target.matches('button') && e.target.id==='play')return;e.preventDefault();toggle()}else if(e.key==='ArrowLeft')seek(shots[Math.max(0,index-1)].start);else if(e.key==='ArrowRight')seek(shots[Math.min(shots.length-1,index+1)].start)});
if(meta.missingEvidence.length)warn('开发预览缺少 '+meta.missingEvidence.length+' 张旧版证据图。正式版生成器会拒绝这种输入。');
function jumpToHash(){const match=location.hash.match(/^#(?:shot-)?(\d+)$/);if(match){const n=Number(match[1]);if(n>0&&n<=shots.length)seek(shots[n-1].start);}}
renderShot(0);update(0);jumpToHash();window.addEventListener('hashchange',jumpToHash);
})();
</script>
</body>
</html>'''


if __name__ == "__main__":
    main()
