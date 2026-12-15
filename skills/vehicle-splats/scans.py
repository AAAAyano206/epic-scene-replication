from field import D, load_ply, draw
import numpy as np
import cv2
from scipy.spatial.transform import Rotation

LENGTH = {"chevy": 5.40, "toyota-camry": 4.81, "dodge-durango": 5.11}


def get_car(name):
    a = load_ply(D / (name + ".ply"))
    lo, hi = np.percentile(a[:, :3], [0.1, 99.9], axis=0)
    center = (lo + hi) * 0.5
    center[1] = 0
    scale = LENGTH[name] / (hi[2] - lo[2])
    a[:, :3] = (a[:, :3] - center) * scale
    a[:, 4:7] *= scale
    return a


def orbit(angle, width=600, height=320, distance=7.0, alt=2.18, lens=0.99, look=0.73):
    eye = np.array([distance * np.sin(angle), alt, distance * np.cos(angle)])
    f = np.array([0.0, look, 0.0]) - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1.0, 0])
    r /= np.linalg.norm(r)
    d = np.cross(f, r)
    m = np.stack([r, d, f])
    return np.array(
        [
            *np.c_[m, -m @ eye].ravel(),
            width * lens,
            width * lens,
            width / 2,
            height / 2,
            0.08,
            70.0,
        ],
        "f",
    )


def sample():
    rows = []
    for n in LENGTH:
        v = get_car(n)
        images = []
        for a in [0.63, 2.24, 3.90, 5.52]:
            out = draw(v, 504, 288, orbit(a, 504, 288, 6.8))
            im = out[:, :, :3] + 0.25 * (1 - out[:, :, 3:4])
            images.append(im)
        rows.append(np.hstack(images))
    cv2.imwrite(
        str(D / "cars.jpg"), np.uint8(np.vstack(rows)[:, :, ::-1].clip(0, 1) * 255)
    )


if __name__ == "__main__":
    sample()


def bake(a, eye):
    import ctypes as c

    fp = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    lib = c.CDLL(str(D / "render.dylib"))
    fn = lib.resolve3
    fn.argtypes = [c.c_int, fp, fp, fp]
    fn.restype = c.c_int
    assert a.shape[1] == 59
    b = np.zeros((len(a), 14), "f")
    assert fn(len(a), a, np.ascontiguousarray(eye, dtype="f"), b) == 0
    return b


def place(a, eye, origin, yaw=0, pitch=0, roll=0):
    from field import rigid

    # Input Y up, nose -Z. Rz(pi) converts to image-down space.
    rot = Rotation.from_euler("yxz", [yaw, pitch, roll]) * Rotation.from_euler(
        "z", np.pi
    )
    rel = rot.inv().apply(np.array(eye) - origin)
    v = rigid(
        bake(a, rel),
        origin,
        rotation=rot.as_quat(scalar_first=True).astype("f"),
        pivot=np.zeros(3, "f"),
    )
    return v
