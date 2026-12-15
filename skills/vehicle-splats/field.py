"""A small direct 3DGS asset pipeline. OpenCV camera basis (right, down, forward)."""

from pathlib import Path
import ctypes as c, hashlib, json, math
import numpy as np
from plyfile import PlyElement, PlyData
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
B = ROOT / "research/2026-12-14-vehicle-splats"
O = B / "outputs"
L = B / "logs"
S = B / "shots"
D = ROOT / ".runtime/splats"
W, H, F, CX, CY, HEIGHT = 1672, 941, 1200.0, 836.0, 381.0, 1.30
K0 = 0.28209479177387814


def sha(path):
    with open(path, "rb") as h:
        return hashlib.file_digest(h, "sha256").hexdigest()


def log(path, payload):
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=lambda x: x.tolist())
        + "\n"
    )


def read(path):
    return json.loads(path.read_text())


def write_ply(path, v):
    assert np.isfinite(v).all() and (v[:, 4:7] > 0).all()
    names = [
        "x",
        "y",
        "z",
        "nx",
        "ny",
        "nz",
        "f_dc_0",
        "f_dc_1",
        "f_dc_2",
        "opacity",
        "scale_0",
        "scale_1",
        "scale_2",
        "rot_0",
        "rot_1",
        "rot_2",
        "rot_3",
    ]
    a = np.zeros(len(v), dtype=[(n, "<f4") for n in names])
    f = a.view("f").reshape(-1, 17)
    f[:, :3] = v[:, :3]
    f[:, 6:9] = v[:, 11:14]
    p = v[:, 3].clip(0.00005, 0.99995)
    f[:, 9] = np.log(p / (1 - p))
    f[:, 10:13] = np.log(v[:, 4:7])
    f[:, 13:17] = v[:, 7:11]
    PlyData([PlyElement.describe(a, "vertex")], text=False, byte_order="<").write(
        str(path)
    )


def load_ply(path):
    v = PlyData.read(str(path))["vertex"].data
    r = sum(f.startswith("f_rest_") for f in v.dtype.names)
    x = np.empty((len(v), 14 + r), "f")

    def cols(names):
        return np.stack([v[f] for f in names], axis=1)

    x[:, :3] = cols("xyz")
    x[:, 3] = 1 / (1 + np.exp(-np.clip(v["opacity"], -30, 30)))
    x[:, 4:7] = np.exp(cols(["scale_" + str(j) for j in range(3)]))
    x[:, 7:11] = cols(["rot_" + str(j) for j in range(4)])
    x[:, 11:14] = cols(["f_dc_" + str(j) for j in range(3)])
    if r:
        x[:, 14:] = (
            cols(["f_rest_" + str(j) for j in range(r)])
            .reshape(len(v), 3, -1)
            .transpose(0, 2, 1)
            .reshape(len(v), r)
        )
    return x


def draw(v, w, h, cam):
    dll = c.CDLL(str(D / "render.dylib"))
    fp = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    dll.draw.argtypes = [c.c_int, c.c_int, fp, c.c_int, c.c_int, fp, fp]
    dll.draw.restype = c.c_int
    out = np.zeros((h, w, 5), "f")
    cam = np.ascontiguousarray(cam, dtype="f")
    assert cam.shape == (18,) and v.shape[1] in (14, 23, 38, 59)
    r = dll.draw(len(v), v.shape[1], np.ascontiguousarray(v, dtype="f"), w, h, cam, out)
    if r:
        raise ValueError(r)
    assert np.isfinite(out).all()
    return out


def camera(w, h, eye=(0, 0, 0), aim=None, zoom=1, roll=0, principal=(CX, CY)):
    eye = np.array(eye)
    if aim is None:
        rot = np.eye(3)
    else:
        z = np.array(aim) - eye
        z = z / np.linalg.norm(z)
        x = np.cross([0, 1, 0], z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        rot = Rotation.from_euler("z", roll, degrees=True).as_matrix() @ np.stack(
            [x, y, z]
        )
    k = zoom * w / W
    return np.array(
        [
            *np.column_stack([rot, -rot @ eye]).ravel(),
            F * k,
            F * k,
            w / 2 + (principal[0] - W / 2) * k,
            h / 2 + (principal[1] - H / 2) * k,
            0.045,
            300.0,
        ],
        "f",
    )


def color(out):
    p = out[:, :, 3:4]
    return (out[:, :, :3] / np.maximum(p, 0.03)).clip(0, 1)


def axis_quat(x, y, z, a):
    return np.array([math.cos(a / 2), *(math.sin(a / 2) * np.array((x, y, z)))], "f")


def rigid(v, offset, rotation=None, pivot=None):
    b = v.copy()
    if rotation is not None:
        M = Rotation.from_quat(rotation, scalar_first=True).as_matrix().astype("f")
        b[:, :3] = (v[:, :3] - pivot) @ M.T + pivot
        q = v[:, 7:11]
        s = rotation
        b[:, 7] = q[:, 0] * s[0] - q[:, 1:] @ s[1:]
        b[:, 8:11] = q[:, 1:] * s[0] + q[:, 0:1] * s[1:] + np.cross(s[1:], q[:, 1:])
    b[:, :3] += offset
    return b
