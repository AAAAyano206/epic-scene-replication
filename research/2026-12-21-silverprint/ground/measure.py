"""Use new visible silhouettes after landing feedback, not the historical D boundary."""
import sys
from pathlib import Path
import cv2 as cv
cv.setNumThreads(1)
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'2026-12-21-ratchet/track'))
import compare
compare.TRACK=here
compare.IDS=here/'ids.npz'
compare.VIDEOS={'guide':here/'guide.mp4','anchor':here.parent/'outputs/anchor.mp4','open':here.parent/'outputs/open.mp4'}
compare.main()
