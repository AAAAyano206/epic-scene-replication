"""Compare the two finishing masters, locked to the first shared corner frame."""
import json
import subprocess as sp
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from verify import base, edit, meta, out, save, sha, shots

old = base.parent / '2026-12-15-redline'
first = next(c for c in json.loads((old / 'edit.json').read_text()) if c['take'] == '17-corner')
second = next(c for c in edit if c['take'] == '17-corner-white-stripe')
sync = max(c['first'] for c in (first, second))
starts = [c['at'] + sync - c['first'] for c in (first, second)]
masters = [old / 'outputs/film.mp4', out / 'tideline-ii.mp4']
video = out / 'compare.mp4'
n = 14 * 24
font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 22)
caps = [cv2.VideoCapture(str(p), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for p in masters]
for start, cap in zip(starts, caps):
    assert cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    assert round(cap.get(cv2.CAP_PROP_POS_FRAMES)) == start and cap.get(cv2.CAP_PROP_FPS) == 24

def header(i, frame):
    bar = Image.new('RGB', (1088, 42), (16, 21, 27))
    pen = ImageDraw.Draw(bar)
    pen.rectangle((0, 0, 7, 41), fill=['#abb8be', '#f8c160'][i])
    pen.text((24, 21), ['第一版', '第二版'][i], font=font, fill='#ffffff', anchor='lm')
    pen.text((1064, 21), f'{frame//1440:02d}:{frame//24%60:02d}  +  {frame%24:02d} f',
             font=font, fill='#c5cfd8', anchor='rm')
    return cv2.cvtColor(np.asarray(bar), cv2.COLOR_RGB2BGR)

cmd = ['ffmpeg', '-loglevel', 'error', '-nostdin', '-y', '-filter_threads', '1', '-f', 'rawvideo',
       '-pix_fmt', 'bgr24', '-s', '1088x1104', '-r', '24', '-i', '-', '-an', '-c:v', 'libx264',
       '-threads', '3', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'veryfast', '-movflags', '+faststart', video]
with sp.Popen(cmd, stdin=sp.PIPE) as enc:
    for frame in range(n):
        lines = []
        for i, cap in enumerate(caps):
            ok, image = cap.read()
            assert ok and image.shape == (900, 1920, 3)
            lines.extend([header(i, starts[i] + frame), cv2.resize(image, (1088, 510), interpolation=cv2.INTER_AREA)])
        enc.stdin.write(np.vstack(lines).tobytes())
    enc.stdin.close()
    assert enc.wait() == 0
for cap in caps:
    cap.release()
m = meta(video)
assert m['frames'] == n and m['seconds'] == 14 and m['audio_seconds'] is None
cap = cv2.VideoCapture(str(video), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
samples = []
for j in range(n):
    ok, image = cap.read()
    assert ok
    if j in (36, 104, 161, 238, 284):
        samples.append(cv2.resize(image, (446, 452), interpolation=cv2.INTER_AREA))
cap.release()
assert cv2.imwrite(str(shots / 'compare.jpg'), np.hstack(samples), [cv2.IMWRITE_JPEG_QUALITY, 94])
save('verify-compare', {**m, 'decoded': n, 'source_frame': sync, 'master_start_frames': starts,
                        'master_sha256': [sha(p) for p in masters]})
print(m)
