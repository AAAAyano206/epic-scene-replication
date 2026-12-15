"""Write exact-frame contact sheets without an intermediate video."""

from pathlib import Path
from PIL import Image, ImageDraw
import cv2, sys

cv2.setNumThreads(1)
here = Path(__file__).resolve().parent


def frames(name, indexes, width, cols, target, region=None):
    path = here / "outputs" / "takes" / (name + ".mp4")
    if name.startswith("old-"):
        path = here.parent / "2026-12-14-quayside" / "outputs" / (name[4:] + ".mp4")
    if name.startswith("edit-"):
        path = here / "outputs" / (name[5:] + ".mp4")
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    assert cap.isOpened(), path
    sheet = None
    for f in range(max(indexes) + 1):
        assert cap.grab(), (name, f)
        if f not in indexes:
            continue
        _, im = cap.retrieve()
        if region:
            x, y, w, h = region
            im = im[y : y + h, x : x + w]
        ht = round(width * im.shape[0] / im.shape[1])
        im = Image.fromarray(cv2.resize(im, (width, ht), interpolation=cv2.INTER_AREA)[:, :, ::-1])
        if sheet is None:
            sheet = Image.new(
                "RGB", (width * cols, (ht + 15) * ((len(indexes) + cols - 1) // cols)), (13, 13, 14)
            )
            draw = ImageDraw.Draw(sheet)
        i = indexes.index(f)
        x, y = width * (i % cols), (ht + 15) * (i // cols)
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + ht), f"{name}    {f:04}    {f / 24:.2f}s", fill="white")
    cap.release()
    sheet.save(target, quality=92)


if __name__ == "__main__":
    n, ix, w, c, t, *crop = sys.argv[1:]
    idx = list(range(*map(int, ix.split(":")))) if ":" in ix else list(map(int, ix.split(",")))
    frames(n, idx, int(w), int(c), Path(t), list(map(int, crop)) if crop else None)
