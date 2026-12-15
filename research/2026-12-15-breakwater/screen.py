from pathlib import Path
from PIL import Image, ImageDraw
import cv2, json, sys

root = Path(__file__).resolve().parent
cv2.setNumThreads(1)
name = sys.argv[1] if len(sys.argv) > 1 else "film"
edits = json.loads((root / "logs" / (name + "-edit.json")).read_text())
cap = cv2.VideoCapture(
    str(root / "outputs" / (name + ".mp4")), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2]
)
W = 292
H = 137
cols = 4
canvas = Image.new("RGB", (W * cols, (H + 17) * len(edits)), (12, 14, 15))
draw = ImageDraw.Draw(canvas)
for j, row in enumerate(edits):
    ix = [1, round(row["frames"] * 0.36), round(row["frames"] * 0.66), row["frames"] - 2]
    for f in range(row["frames"]):
        assert cap.grab()
        if f not in ix:
            continue
        _, v = cap.retrieve()
        pic = Image.fromarray(cv2.resize(v, (W, H), interpolation=cv2.INTER_AREA)[:, :, ::-1])
        x, y = ix.index(f) * W, j * (H + 17)
        canvas.paste(pic, (x, y))
        n = f + row["in_frame"]
        draw.text((x + 5, y + H), f"{n / 24:05.2f}   {n:04d}    {row['take']}")
cap.release()
canvas.save(root / "shots" / (name + "-review.jpg"), quality=91)
for i in range(0, len(edits), 8):
    canvas.crop((0, i * (H + 17), W * cols, min(i + 8, len(edits)) * (H + 17))).save(
        root.parents[1] / ".runtime/breakwater" / (name + str(i) + ".jpg"), quality=90
    )
