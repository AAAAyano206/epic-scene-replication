"""Re-run the four-way boundary diagnostic on native decoded images."""
import sys
from pathlib import Path
import cv2 as cv
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'track'))
import compare
compare.TRACK=base/'evidence'
compare.VIDEOS['locked']=base/'lock/locked.mp4'
compare.VIDEOS['curb']=base/'curb/locked.mp4'
compare.VIDEOS['rigid']=base/'rigid/locked.mp4'
for name in sys.argv[1:]:compare.VIDEOS[name]=base/'outputs'/(name+'.mp4')
compare.main()
