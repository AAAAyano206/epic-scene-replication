"""Rasterize Blender's triangles and baked transforms with an offscreen OpenGL 4.1 context."""

import argparse
import json
import time
from pathlib import Path

import cv2
import moderngl as gl
import numpy as np
from layout import H, N, W

VS = """#version 330
uniform mat4 model;
uniform mat4 camera;
uniform mat4 light;
in vec3 pos;
in vec3 normal;
in vec3 albedo;
in vec4 params;
out vec3 P;
out vec3 N;
out vec3 base;
out vec4 prop;
out vec4 shadowPos;
void main(){
 vec4 v=model*vec4(pos,1.);P=v.xyz;N=mat3(model)*normal;
 gl_Position=camera*v;shadowPos=light*v;base=albedo;prop=params;
}
"""
SKY = """#version 330
uniform mat4 invert;
uniform vec3 eye;
in vec2 uv;
layout(location=0) out vec4 beauty;
layout(location=1) out float label;
layout(location=2) out float depth;
void main(){
 vec4 p=invert*vec4(uv,1.,1.);
 vec3 ray=normalize(p.xyz/p.w-eye);
 float t=smoothstep(.0,.43,ray.z);
 vec3 rgb=mix(vec3(.888,.922,.939),vec3(.30,.61,.86),pow(t,.45));
 beauty=vec4(rgb,1.);label=0.;depth=0.;
}
"""


def mat(m):
    return np.ascontiguousarray(m.T, dtype="f").tobytes()


def light_matrix(center, radius):
    sun = np.array([0.615, 0.388, 0.686])
    sun /= np.linalg.norm(sun)
    x = np.cross([0, 0, 1], sun)
    x /= np.linalg.norm(x)
    y = np.cross(sun, x)
    a = np.eye(4)
    a[:3, :3] = np.array([x / radius, y / radius, -sun / 108])
    a[:3, 3] = -a[:3, :3] @ center
    return a


class Draw:
    def __init__(self, data, count, scale):
        self.data = data
        self.scale = scale
        self.count = count
        self.size = (int(W * scale), int(H * scale))
        self.ctx = c = gl.create_standalone_context(require=330)
        self.info = {
            "gl": c.info["GL_VERSION"],
            "device": c.info["GL_RENDERER"],
            "moderngl": gl.__version__,
        }
        self.final = c.program(
            vertex_shader=VS,
            fragment_shader=Path(__file__).with_name("shade.frag").read_text(),
        )
        self.shadow = c.program(
            vertex_shader=VS, fragment_shader="#version 330\nvoid main(){}"
        )
        self.sky = c.program(
            vertex_shader="""#version 330
        out vec2 uv;
        void main(){uv=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2))*2.-1.;gl_Position=vec4(uv,0.,1.);}""",
            fragment_shader=SKY,
        )
        self.skyvao = c.vertex_array(self.sky, [])
        self.depth = c.depth_texture((2048, 2048))
        self.depth.compare_func = ""
        self.depth.filter = (gl.NEAREST, gl.NEAREST)
        self.depth.repeat_x = False
        self.depth.repeat_y = False
        self.zbuf = c.framebuffer(depth_attachment=self.depth)
        self.fb = c.framebuffer(
            [
                c.texture(self.size, 4),
                c.texture(self.size, 1),
                c.texture(self.size, 1, dtype="f4"),
            ],
            c.depth_renderbuffer(self.size),
        )
        self.units = []
        for i, idx in enumerate(data["ids"]):
            if idx > count:
                continue
            buf = c.buffer(data[f"mesh{i}"].tobytes())
            self.units.append(
                (
                    i,
                    int(idx),
                    c.vertex_array(
                        self.final,
                        [(buf, "3f 3f 3f 4f", "pos", "normal", "albedo", "params")],
                    ),
                    c.vertex_array(self.shadow, [(buf, "3f 40x", "pos")]),
                )
            )
        self.eyes = data["eyes"]
        self.views = data["views"]
        self.models = data["transforms"]

    def frame(self, i):
        c = self.ctx
        center = self.models[i, 6, :3, 3].copy()
        wide = self.eyes[i, 2] > 10
        if wide:
            center[1] -= 16.0
        light = light_matrix(center, 61.0 if wide else 44.0)
        self.zbuf.use()
        self.zbuf.clear(depth=1.0)
        c.enable(gl.DEPTH_TEST)
        self.shadow["camera"].write(mat(light))
        for k, idx, _, v in self.units:
            self.shadow["model"].write(mat(self.models[i, k]))
            v.render()
        self.fb.use()
        self.fb.clear(depth=1.0)
        c.disable(gl.DEPTH_TEST)
        self.sky["invert"].write(mat(np.linalg.inv(self.views[i])))
        self.sky["eye"].value = tuple(self.eyes[i])
        self.skyvao.render(vertices=3)
        c.enable(gl.DEPTH_TEST)
        self.depth.use(0)
        self.final["shadowMap"].value = 0
        self.final["camera"].write(mat(self.views[i]))
        self.final["light"].write(mat(light))
        self.final["eye"].value = tuple(self.eyes[i])
        for k, idx, v, _ in self.units:
            self.final["model"].write(mat(self.models[i, k]))
            self.final["instance"].value = float(idx)
            v.render()
        w, h = self.size
        rgb = np.frombuffer(self.fb.read(components=4, attachment=0), np.uint8).reshape(
            h, w, 4
        )[::-1, :, :3]
        ids = np.frombuffer(
            self.fb.read(components=1, attachment=1, alignment=1), np.uint8
        ).reshape(h, w)[::-1]
        depth = np.frombuffer(
            self.fb.read(components=1, attachment=2, dtype="f4"), np.float32
        ).reshape(h, w)[::-1]
        if self.scale != 1:
            rgb = cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA)
            ids = cv2.resize(ids, (W, H), interpolation=cv2.INTER_NEAREST)
            depth = cv2.resize(depth, (W, H), interpolation=cv2.INTER_NEAREST)
        return rgb, ids, depth


def main():
    cv2.setNumThreads(2)
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("name")
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--wide", action="store_true")
    p.add_argument("--sample", type=int, nargs="+")
    p.add_argument("--scale", type=float, default=1.5)
    a = p.parse_args()
    start = time.perf_counter()
    folder = a.folder
    target = folder / "outputs" / a.name
    for sub in ["color", "depth", "id", "edges"]:
        (target / sub).mkdir(exist_ok=True, parents=True)
    data = np.load(folder / "outputs" / ("high.npz" if a.wide else "chase.npz"))
    draw = Draw(data, a.count, a.scale)
    rows = []
    for i in a.sample or range(N):
        rgb, ids, depth = draw.frame(i)
        boxes = []
        for j in range(1, a.count + 1):
            pts = cv2.findNonZero(cv2.compare(ids, j, cv2.CMP_EQ))
            boxes.append([j, *cv2.boundingRect(pts), 0 if pts is None else len(pts)])
        color = np.ascontiguousarray(rgb[:, :, ::-1])
        z = np.rint(np.clip(depth * 100, 0, 65535)).astype(np.uint16)
        edges = cv2.Canny(cv2.cvtColor(color, cv2.COLOR_BGR2GRAY), 65, 134)
        for name, pixels in [
            ("color", color),
            ("depth", z),
            ("id", ids),
            ("edges", edges),
        ]:
            if not cv2.imwrite(
                str(target / name / f"{i:03d}.png"),
                pixels,
                [cv2.IMWRITE_PNG_COMPRESSION, 1],
            ):
                raise OSError(name)
        rows.append({"frame": i, "objects": boxes})
        if i % 24 == 0 or a.sample:
            print(
                i,
                round(time.perf_counter() - start, 2),
                boxes[:3],
                min(x[-1] for x in boxes),
                flush=True,
            )
    stats = dict(
        draw.info,
        scale=a.scale,
        seconds=time.perf_counter() - start,
        count=a.count,
        rows=rows,
    )
    (folder / "logs" / (a.name + "-render.json")).write_text(
        json.dumps(stats, indent=1) + "\n"
    )


if __name__ == "__main__":
    main()
