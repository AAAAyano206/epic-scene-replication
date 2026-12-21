#!/usr/bin/env python3
"""Render the Rivet collision as an unlit, texture-free structure guide.

The guide deliberately reuses the authoritative Rivet camera, rigid-body
poses, tyre spin/deformation, Taurus crush field and corrected rope curves.
Only the image formation changes: every surface is assigned a small neutral
grey palette, with no photographs, lights, shadows, reflections or fog.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import cv2 as cv
import moderngl as gl
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
RIVET = ROOT / "research/2026-12-21-rivet"
ASSETS = ROOT / ".runtime/rivet"
RUNTIME = ROOT / ".runtime/fourway/matte"
PUBLIC = ROOT / "research/2026-12-21-fourway/matte"

os.environ.setdefault("RIVET_ASSETS", str(ASSETS))
os.environ.setdefault("TAURUS", "1")
os.environ.setdefault("BUCKLE", "1")
sys.path.insert(0, str(RIVET / "stage"))

import debris  # noqa: E402
import fixtures  # noqa: E402
from blocks import block, traffic  # noqa: E402
from project import camera, car, mat, param, unit, vault  # noqa: E402
from route import HIT  # noqa: E402


WIDTH, HEIGHT, HZ, FRAMES = 1344, 624, 120, 480


FLAT_FRAGMENT = r"""#version 330
in vec3 w,n,local,base;
in vec2 uv;
flat in int mat;
in float broken;
uniform int type,extra;
out vec4 colour;

void main(){
 float value=0.72;
 if(type==0) value=extra>0 ? .64 : .57; // lead pickup / background traffic
 if(type==1) value=.69;                 // second pickup
 if(type==2) value=.45;                 // Taurus cruiser
 if(type==3) value=.36;                 // vault
 if(type==4) value=.79;                 // street and architecture

 // Material IDs are preserved by Rivet's unified Taurus and vehicle meshes.
 // The palette is semantic, not photometric: tyres and glass stay legible
 // without borrowing texture, illumination or colour from the beauty pass.
 if(mat==3) value=.245;                 // glazing
 if(mat==4 || mat==5) value=.115;       // tyre / dark wheel hardware
 if(mat==6 || mat==7 || mat==8) value=min(value,.42);
 if(mat==11 || mat==12) value=min(value,.34);
 if(mat==30 || mat==31) value=.355;     // vault shell / door
 if(mat==34) value=.22;                 // vault frame and edge steel
 if(mat==35) value=.105;                // both steel ropes
 if(mat==25) value=.67;                 // poles and small fixtures
 if(mat==26) value=.74;                 // kerb / concrete
 if(mat==27 || mat==28) value=.61;      // large structural street members
 if(mat>=40) value=.84;                 // building masses

 // A small orientation code separates adjacent faces. It is view-independent
 // and does not model a light, cast a shadow, or reproduce source appearance.
 float orientation=abs(normalize(n).z)-.5;
 value+=.055*orientation;
 value-=.065*clamp(broken,0.,1.);
 colour=vec4(vec3(clamp(value,.08,.92)),1.);
}
"""


GROUND_VERTEX = r"""#version 330
uniform mat4 vp;
in vec3 position;
out vec3 w;
void main(){w=position;gl_Position=vp*vec4(position,1.);}
"""


GROUND_FRAGMENT = r"""#version 330
in vec3 w;
out vec4 colour;

float ramp(float x){float z=clamp(x,0.,1.);return z*z*(3.-2.*z);}
float route(float s){
 return (15.*sin(s/97.)+8.*cos(s/73.)+23.*sin(s/199.)
       +28.*sin(s/85.)*ramp((s+4600.)/500.)*ramp((-s-2450.)/500.))
       *ramp((-s-175.)/420.);
}
void main(){
 float lateral=w.x-route(w.y);
 float road=1.-smoothstep(12.92,13.12,abs(lateral));
 float value=mix(.88,.745,road);
 float edge=1.-smoothstep(.07,.16,abs(abs(lateral)-11.15));
 float centre=(1.-smoothstep(.055,.135,abs(lateral)))*step(.52,fract(w.y/5.8));
 float lane=1.-smoothstep(.045,.115,min(abs(lateral-4.5),abs(lateral+4.5)));
 value=mix(value,.875,max(edge,max(centre,.52*lane))*road);
 colour=vec4(vec3(value),1.);
}
"""


def make_vao(ctx: gl.Context, program: gl.Program, vertices: np.ndarray) -> tuple[gl.Buffer, gl.VertexArray]:
    if vertices.shape[1] == 12:
        vertices = np.pad(vertices, ((0, 0), (0, 4)))
    vertices = np.ascontiguousarray(vertices, dtype="f4")
    buffer = ctx.buffer(vertices)
    vao = ctx.vertex_array(
        program,
        [(buffer, "3f 3f 2f 1f 3f 4f", "pos", "norm", "tex", "indexM", "pigment", "structure")],
    )
    return buffer, vao


class MatteScene:
    def __init__(self) -> None:
        self.ctx = gl.create_standalone_context(require=330)
        self.ctx.gc_mode = "auto"
        self.ctx.enable(gl.DEPTH_TEST)
        vertex = (RIVET / "stage/camera.vert").read_text()
        self.program = self.ctx.program(vertex_shader=vertex, fragment_shader=FLAT_FRAGMENT)
        self.ground_program = self.ctx.program(vertex_shader=GROUND_VERTEX, fragment_shader=GROUND_FRAGMENT)
        self.target = self.ctx.simple_framebuffer((WIDTH, HEIGHT), components=3)

        self.cell = self.ctx.texture3d((24, 52, 18), 3, dtype="f2")
        self.cell.filter = (gl.LINEAR, gl.LINEAR)
        self.cell.use(17)
        param(self.program, "cellField", 17)
        self.buckle = np.load(ASSETS / "taurus/buckle.npz")["offset"]
        self.frame_state = np.load(ASSETS / "structure.npz")["state"]

        pickup = car("pickup")
        taurus = car("police")
        safe = vault()
        self.body_buffers = []
        self.bodies = []
        for geometry in (pickup, taurus, safe):
            buffer, vao = make_vao(self.ctx, self.program, geometry)
            self.body_buffers.append(buffer)
            self.bodies.append(vao)
        del pickup, taurus, safe

        drum_buffer, self.drum = make_vao(self.ctx, self.program, fixtures.drum())
        self.body_buffers.append(drum_buffer)
        fleet = np.load(ASSETS / "fleet/cache.npz")
        self.fleet = []
        for name in ("van", "city_taxi", "yellow_taxi"):
            buffer, vao = make_vao(self.ctx, self.program, fleet[name])
            self.body_buffers.append(buffer)
            self.fleet.append(vao)

        floor = np.float32(
            [[-250, -8500, 0], [250, -8500, 0], [250, 1300, 0],
             [-250, -8500, 0], [250, 1300, 0], [-250, 1300, 0]]
        )
        self.floor_buffer = self.ctx.buffer(floor)
        self.floor = self.ctx.simple_vertex_array(self.ground_program, self.floor_buffer, "position")
        self.blocks: dict[int, tuple[gl.Buffer, gl.VertexArray]] = {}
        self.drums = None

    def rope(self, state: dict[str, np.ndarray], index: int) -> tuple[gl.Buffer, gl.VertexArray] | None:
        if "hooks" not in state:
            return None
        pieces = []
        for j, line in enumerate(state["hooks"][index]):
            curve = state["rope_points"][index, j]
            segments = len(curve) - 1
            direction = unit(line[1] - line[0])
            axis_x = unit(np.cross(direction, [0, 0, 1]))
            axis_y = np.cross(axis_x, direction)
            phase = np.arange(9) * np.pi * .25
            normals = axis_x * np.cos(phase[:, None]) + axis_y * np.sin(phase[:, None])
            ring = curve[:, None, :] + .034 * normals[None]
            cells = np.column_stack((np.repeat(np.arange(segments), 8), np.tile(np.arange(8), segments)))
            x = cells[:, 0, None] + [0, 0, 1, 0, 1, 1]
            y = cells[:, 1, None] + [0, 1, 1, 0, 1, 0]
            points = ring[x, y].reshape(-1, 3)
            pieces.append(
                np.column_stack(
                    (points, normals[y].reshape(-1, 3), np.tile([0, 0, 35, .17, .17, .163], (len(points), 1)))
                )
            )
        return make_vao(self.ctx, self.program, np.vstack(pieces).astype("f4"))

    def render(self, state: dict[str, np.ndarray], index: int) -> np.ndarray:
        p = self.program
        eye = state["eye"][index].astype(float)
        aim = state["aim"][index].astype(float)
        lens = float(state["lens"][index])
        projection = camera(eye, aim, lens, WIDTH / HEIGHT)
        relative = index - HIT
        positions = state["pos"][index]
        rotations = state["rot"][index]
        crush = state["crush"][index]
        body_frame = min(max(0, relative), len(self.frame_state) - 1)

        active = 0 <= relative <= 1120
        if active:
            self.cell.write(self.buckle[min(relative, 689)].tobytes())
            self.cell.use(17)
        param(p, "deflect", active)
        mat(p, "vp", projection)
        param(p, "time", relative / HZ)
        param(p, "extra", 0)

        self.target.use()
        self.target.clear(.93, .93, .93)
        self.ctx.enable(gl.DEPTH_TEST)

        mat(self.ground_program, "vp", projection)
        self.floor.render()

        tiles = set(range(int(eye[1] // 128) - 2, int(eye[1] // 128) + 3))
        for tile in set(self.blocks) - tiles:
            buffer, vao = self.blocks.pop(tile)
            vao.release()
            buffer.release()
        for tile in sorted(tiles - set(self.blocks)):
            self.blocks[tile] = make_vao(self.ctx, p, block(tile))
        param(p, "type", 4)
        mat(p, "ori", np.eye(3))
        p["centre"] = (0., 0., 0.)
        for tile in sorted(self.blocks):
            self.blocks[tile][1].render()

        rope = self.rope(state, index)
        if rope is not None:
            param(p, "type", 4)
            mat(p, "ori", np.eye(3))
            p["centre"] = (0., 0., 0.)
            rope[1].render()

        failure = float(np.clip((max(crush) - .012) / .046, 0., 1.))
        failure = failure * failure * (3. - 2. * failure)
        param(p, "bar", tuple(positions[3] + rotations[3] @ np.array([0., -.233, .84 - max(crush) - .14 * failure])))
        param(p, "lit", max(0., 1. - max(crush) * 12) * (1. - failure))
        param(p, "police", tuple(positions[3]))
        param(p, "vaultbox", tuple([*positions[2, :2], *rotations[2, 0, :2]]))
        param(p, "sidewear", float(state["wear"][index]))

        # Body order and type IDs exactly match Rivet's production pass.
        for body_index, geometry_index in enumerate((0, 0, 2, 1)):
            param(p, "type", (0, 1, 3, 2)[body_index])
            mat(p, "ori", rotations[body_index])
            p["centre"] = tuple(positions[body_index])
            param(p, "spin", float(state["spin"][index, body_index]))
            param(p, "crush", tuple(crush))
            param(p, "damage", float(state["damage"][index]) if body_index == 3 else 0.)
            param(p, "structureLeft", tuple(self.frame_state[body_frame, 0]))
            param(p, "structureRight", tuple(self.frame_state[body_frame, 1]))
            self.bodies[geometry_index].render()

        if self.drums is None:
            self.drums = fixtures.collisions(state)
        for location, orientation in fixtures.objects(self.drums, index):
            param(p, "type", 4)
            mat(p, "ori", orientation)
            p["centre"] = tuple(location)
            self.drum.render()

        for asset, location, orientation, spin in traffic(state, index):
            if np.linalg.norm(location - eye) > 116:
                continue
            param(p, "extra", asset + 1)
            param(p, "type", 0)
            mat(p, "ori", orientation)
            p["centre"] = tuple(location)
            param(p, "spin", float(spin))
            self.fleet[asset].render()
        param(p, "extra", 0)

        fragments = None
        if "events" in state:
            fragments = debris.batch(state["events"], index, state["camvel"][index])
        fragment_vao = None
        if fragments is not None:
            fragment_vao = make_vao(self.ctx, p, fragments)
            param(p, "type", 4)
            mat(p, "ori", np.eye(3))
            p["centre"] = (0., 0., 0.)
            fragment_vao[1].render()

        raw = self.target.read(components=3, alignment=1)
        frame = np.frombuffer(raw, np.uint8).reshape(HEIGHT, WIDTH, 3)[::-1].copy()
        if rope is not None:
            rope[1].release()
            rope[0].release()
        if fragment_vao is not None:
            fragment_vao[1].release()
            fragment_vao[0].release()
        return frame


def encoder(path: Path, fps: int) -> subprocess.Popen:
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast",
        "-crf", "10", "-pix_fmt", "yuv420p", "-bf", "0", "-g", str(fps),
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-video_track_timescale", "24000", "-movflags", "+faststart", str(path),
    ]
    return subprocess.Popen(command, stdin=subprocess.PIPE)


def probe(path: Path) -> dict:
    command = [
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_read_frames,duration",
        "-of", "json", str(path),
    ]
    return json.loads(subprocess.check_output(command, text=True))["streams"][0]


def main() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    state = dict(np.load(ASSETS / "path.npz"))
    state.update(dict(np.load(ASSETS / "camera.npz")))
    scene = MatteScene()
    full_path = RUNTIME / "guide.mp4"
    sample_path = PUBLIC / "guide.mp4"
    full = encoder(full_path, HZ)
    sample = encoder(sample_path, 24)
    hashes = []
    started = time.monotonic()
    try:
        assert full.stdin is not None and sample.stdin is not None
        for relative in range(FRAMES):
            frame = scene.render(state, HIT + relative)
            payload = frame.tobytes()
            full.stdin.write(payload)
            if relative % 5 == 0:
                sample.stdin.write(payload)
                hashes.append({"source_frame": relative, "sha256_rgb": hashlib.sha256(payload).hexdigest()})
            if relative % 60 == 59:
                print(f"rendered {relative + 1}/{FRAMES}", flush=True)
    finally:
        if full.stdin is not None:
            full.stdin.close()
        if sample.stdin is not None:
            sample.stdin.close()
    if full.wait() or sample.wait():
        raise RuntimeError("ffmpeg encoder failed")

    manifest = {
        "question": "Can a minimal unlit matte preserve Rivet Taurus geometry and camera motion?",
        "source": {
            "path": ".runtime/rivet/path.npz",
            "camera": ".runtime/rivet/camera.npz",
            "taurus_buckle": ".runtime/rivet/taurus/buckle.npz",
            "absolute_frame_range": [HIT, HIT + FRAMES - 1],
            "relative_frame_range": [0, FRAMES - 1],
        },
        "render": {
            "width": WIDTH,
            "height": HEIGHT,
            "fps": HZ,
            "frames": FRAMES,
            "seconds": FRAMES / HZ,
            "textures": False,
            "lights": False,
            "shadows": False,
            "reflections": False,
            "fog": False,
            "palette": "neutral semantic greys",
        },
        "outputs": {
            str(full_path.relative_to(ROOT)): probe(full_path),
            str(sample_path.relative_to(ROOT)): probe(sample_path),
        },
        "sample_policy": "24 fps contains source frames 0,5,...,475; no interpolation or blending",
        "sample_frame_hashes": hashes,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (PUBLIC / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["outputs"], indent=2), flush=True)


if __name__ == "__main__":
    main()
