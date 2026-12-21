"""Re-run the four-way boundary diagnostic on native decoded images."""
import sys
from pathlib import Path
import cv2 as cv
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base.parent/'2026-12-21-ratchet/track'))
import compare
compare.TRACK=base/'evidence'
compare.VIDEOS['ratchet']=base.parent/'2026-12-21-ratchet/outputs/ratchet.mp4'
compare.VIDEOS['coupled']=base/'suspension/coupled.mp4'
for name in sys.argv[1:]:compare.VIDEOS[name]=base/'outputs'/(name+'.mp4')
compare.main()
