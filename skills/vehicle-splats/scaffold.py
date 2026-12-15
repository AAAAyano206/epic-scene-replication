"""Initialize distinct, editable Gaussian clouds with measured relative depth."""

from field import (
    O,
    L,
    W,
    H,
    F,
    CX,
    CY,
    HEIGHT,
    K0,
    sha,
    log,
    write_ply,
    load_ply,
    camera,
    draw,
    color,
)
import numpy as np
import time, cv2, sys
from PIL import Image

cv2.setNumThreads(2)

# Polylines identify object membership in the source camera only. They are
# never evaluated by the movie renderer. Coordinates refer to 1672 x 941.
CONTOURS = {
    "lead": [
        (23, 517),
        (22, 491),
        (27, 466),
        (31, 457),
        (61, 443),
        (78, 429),
        (97, 417),
        (133, 411),
        (194, 408),
        (223, 416),
        (246, 427),
        (264, 446),
        (268, 440),
        (282, 442),
        (280, 452),
        (293, 455),
        (301, 470),
        (305, 500),
        (302, 523),
        (296, 527),
        (274, 527),
        (263, 538),
        (250, 547),
        (223, 548),
        (210, 539),
        (130, 533),
        (69, 533),
        (62, 545),
        (34, 544),
        (26, 537),
    ],
    "intact": [
        (573, 495),
        (584, 422),
        (590, 403),
        (604, 392),
        (630, 338),
        (648, 315),
        (683, 295),
        (706, 289),
        (726, 291),
        (735, 298),
        (778, 296),
        (886, 297),
        (930, 295),
        (950, 298),
        (966, 312),
        (981, 325),
        (1030, 385),
        (1034, 372),
        (1048, 372),
        (1065, 378),
        (1068, 394),
        (1062, 403),
        (1127, 423),
        (1149, 437),
        (1162, 458),
        (1179, 521),
        (1178, 593),
        (1172, 606),
        (1164, 637),
        (1151, 658),
        (1127, 664),
        (1082, 661),
        (1069, 650),
        (1057, 628),
        (811, 634),
        (805, 658),
        (796, 669),
        (770, 674),
        (730, 671),
        (717, 665),
        (702, 638),
        (696, 595),
        (652, 581),
        (645, 603),
        (629, 615),
        (592, 614),
        (582, 608),
        (575, 575),
    ],
    "wreck": [
        (667, 498),
        (674, 450),
        (703, 340),
        (723, 297),
        (738, 270),
        (760, 258),
        (768, 238),
        (778, 227),
        (792, 223),
        (818, 193),
        (845, 177),
        (874, 166),
        (887, 157),
        (895, 158),
        (903, 166),
        (1018, 188),
        (1116, 211),
        (1162, 220),
        (1186, 240),
        (1211, 290),
        (1234, 340),
        (1237, 324),
        (1252, 326),
        (1272, 338),
        (1268, 353),
        (1258, 355),
        (1297, 378),
        (1314, 392),
        (1364, 348),
        (1409, 326),
        (1427, 321),
        (1482, 322),
        (1594, 337),
        (1658, 349),
        (1671, 353),
        (1671, 689),
        (1654, 705),
        (1625, 730),
        (1586, 737),
        (1530, 729),
        (1488, 721),
        (1399, 716),
        (1351, 712),
        (1288, 710),
        (1255, 697),
        (1170, 690),
        (1155, 673),
        (1124, 622),
        (1082, 607),
        (967, 581),
        (859, 558),
        (844, 594),
        (832, 619),
        (816, 633),
        (793, 634),
        (751, 622),
        (740, 615),
        (734, 599),
        (735, 563),
        (750, 487),
        (742, 485),
        (724, 522),
        (711, 531),
        (677, 522),
        (668, 514),
    ],
}


def membership(name, shape):
    m = np.zeros(shape, "uint8")
    cv2.fillPoly(m, [np.int32(CONTOURS[name])], 1)
    return m.astype(bool)


def depth(name, d):
    y, x = np.indices(d.shape, dtype="f")
    z = cv2.bilateralFilter(d, 7, 0.16, 2.2)
    if name == "viaduct":
        return (
            np.where(
                y >= 584,
                885 * 2.36 / np.maximum(10, y - 510),
                np.clip(50 / np.maximum(0.1, z + 0.21), 25.5, 160),
            )
        ).astype("f")
    if name == "street":
        # Match the road to a plane, retain predicted curbs, shopfronts and sky.
        plane = F * HEIGHT / np.maximum(9, y - CY)
        base = F * HEIGHT / np.maximum(z * 44 + 24, 12)
        ramp = ((y - np.maximum(445, 346 + 0.157 * x)) / 14).clip(0, 1)
        return ramp * plane + (1 - ramp) * base
    if name == "lead":
        prior = np.interp(x, [20, 220, 305], [9.6, 9.62, 11.55])
        return (
            0.68 * prior + 0.32 * (22.8 / np.maximum(1.67, z)).clip(8.9, 12.6)
        ).astype("f")
    if name == "intact":
        side = np.clip((760 - x) / 185, 0, 1)
        front = 5.29 + 0.22 * (x - 728) / 452
        prior = front + 1.65 * side + 1.47 * ((446 - y) / 140).clip(0, 1)
        dv = (29.0 / np.maximum(z, 2.7)).clip(5.02, 7.68)
        a = ((y - 530) / 75).clip(0, 1)
        return 0.41 * (1 - a) * dv + (0.59 + 0.41 * a) * prior
    # The overturned SUV and silver car are a single locked impact assembly.
    near = np.clip((x - 1250) / 180, 0, 1)
    prior = (
        5.14
        + 2.34 * np.clip((830 - x) / 172, 0, 1)
        - 0.86 * near
        + 0.92 * ((330 - y) / 172).clip(0, 1)
    )
    d0 = (22.05 / np.maximum(2.96, z)).clip(4.15, 7.45)
    return 0.63 * prior + 0.37 * d0


def ellipsoids(rgb, z, valid):
    # Estimate the local surface slope in camera coordinates. Orient the long
    # principal axis along this slope and the short one across the surface.
    y, x = np.nonzero(valid)
    nz = z[y, x]
    p = np.zeros((len(y), 14), "f")
    p[:, 2] = nz
    p[:, 0] = (x + 0.5 - CX) * nz / F
    p[:, 1] = (y + 0.5 - CY) * nz / F
    p[:, 3] = 0.991
    v = cv2.GaussianBlur(z, (5, 5), 0.95)
    dx = cv2.Sobel(v, cv2.CV_32F, 1, 0, scale=0.125)[y, x]
    dy = cv2.Sobel(v, cv2.CV_32F, 0, 1, scale=0.125)[y, x]
    az = np.arctan2(dy, dx)
    slope = np.minimum(1.65, F * np.hypot(dx, dy) / nz)
    angle = np.arctan(slope)
    c, s = np.cos(az / 2), np.sin(az / 2)
    a, b = np.cos(angle / 2), -np.sin(angle / 2)
    p[:, 7] = c * a
    p[:, 8] = -s * b
    p[:, 9] = b * c
    p[:, 10] = s * a
    width = nz / F
    # Limit the footprint at discontinuities. This is a full-rank 3D kernel.
    factor = np.maximum(
        0.68,
        abs(
            1
            - (x + 0.5 - CX) / F * np.cos(az) * slope
            - (y + 0.5 - CY) / F * np.sin(az) * slope
        ),
    )
    p[:, 4] = width * 0.67 * np.sqrt(1 + slope**2) / factor
    p[:, 5] = width * 0.66
    p[:, 6] = width * 0.22
    p[:, 11:] = (rgb[y, x] - 0.5) / K0
    return p, y, x


def build(name, steps=2):
    start = time.monotonic()
    src = {
        "viaduct": "viaduct",
        "street": "clear",
        "intact": "approach",
        "wreck": "junction",
        "lead": "junction",
    }[name]
    rgb = (
        np.asarray(Image.open(O / f"inputs/{src}.png").convert("RGB"), dtype="f") / 255
    )
    d = np.load(O / f"{src}-disparity.npy")
    assert d.shape == (H, W)
    z = depth(name, d)
    valid = (
        np.ones(d.shape, bool)
        if name in ("street", "viaduct")
        else membership(name, d.shape)
    )
    p, y, x = ellipsoids(rgb, z, valid)
    if name == "viaduct":
        p[:, 0] = (x + 0.5 - CX) * p[:, 2] / 885
        p[:, 1] = (y + 0.5 - 510) * p[:, 2] / 885
        p[:, 4:7] *= F / 885
    target = rgb[y, x]
    fit = []
    cam = camera(W, H)
    if name == "viaduct":
        cam[12:16] = [885.0, 885.0, CX, 510.0]
    for i in range(steps + 1):
        # Iterative backprojection of appearance residuals through the reference
        # camera; geometry stays fixed. Loss on this view is NOT a held-out metric.
        pixels = draw(p, W, H, cam)
        residual = target - color(pixels)[y, x]
        mse = float(np.mean(residual**2))
        fit.append(dict(round=i, mse=mse, psnr=-10 * np.log10(mse)))
        print(name, len(p), fit[-1], flush=True)
        if i < steps:
            dc = p[:, 11:] * K0 + 0.5
            p[:, 11:] = ((dc + 0.76 * residual).clip(0.001, 0.999) - 0.5) / K0
    out = O / (name + ".ply")
    write_ply(out, p)
    new = load_ply(out)
    assert np.max(np.abs(new - p)) < 0.0001
    log(
        L / (name + "-fit.json"),
        dict(
            source=src,
            source_hash=sha(O / f"inputs/{src}.png"),
            count=len(p),
            fit=fit,
            sha256=sha(out),
            seconds=time.monotonic() - start,
            z_percentiles=np.percentile(p[:, 2], [1, 25, 50, 75, 99]),
            bounds=[p[:, :3].min(0), p[:, :3].max(0)],
            ref_camera=cam,
        ),
    )


if __name__ == "__main__":
    for name in sys.argv[1:]:
        build(name)
