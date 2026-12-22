"""Same image-space crop at 1:1 for all 96 frames. Play the source frames at 6 fps."""
import subprocess as sp
import cv2 as cv
import numpy as np
from report import D, video, slate


def main():
    folder = D/'g3'
    caps = [cv.VideoCapture(str(video(folder, key))) for key in ('light', 'g30s')]
    labels = [slate('Light · 外观基准', 832, 42, False), slate('G3 · 接触引导提前一帧', 832, 42, True)]
    dest = folder/'outputs'/'detail-slow.mp4'
    with sp.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-s', '1664x506',
                   '-pix_fmt', 'bgr24', '-r', '6', '-i', '-', '-an', '-threads', '2',
                   '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p',
                   '-movflags', '+faststart', str(dest)], stdin=sp.PIPE) as proc:
        for frame in range(96):
            tiles = []
            for cap, label in zip(caps, labels):
                ok, img = cap.read()
                assert ok and img.shape == (624, 1344, 3)
                tile = np.vstack((label, img[126:590, 166:998]))
                cv.putText(tile, 'F%02d   %.3fs' % (frame, frame/24), (672, 28),
                           0, .56, (198, 224, 232), 1, cv.LINE_AA)
                tiles.append(tile)
            pair = np.hstack(tiles)
            proc.stdin.write(pair.tobytes())
            if frame in (36, 40, 43, 47, 55, 80):
                cv.imwrite(str(folder/'evidence'/f'detail-{frame}.jpg'), pair,
                           [cv.IMWRITE_JPEG_QUALITY, 94])
        proc.stdin.close()
        assert proc.wait() == 0
    for cap in caps:
        cap.release()


if __name__ == '__main__':
    main()
