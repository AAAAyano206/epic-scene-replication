"""Match the body-coloured wheel to the physical truck's gunmetal rim.
The matte follows source pixels only. No rotation, replacement geometry or retiming.
"""
import cv2 as cv,numpy as np
from pathlib import Path
H=Path(__file__).resolve().parents[1]
def correct(image,k):
    cx=np.interp(k,[0,13,26,40,52,67,82,95,106],[820,802,776,755,738,714,694,684,656])
    cy=np.interp(k,[0,13,26,40,52,67,82,95,106],[392,399,399,365,363,375,370,367,364])
    x,y=int(cx),int(cy)
    tile=image[y-162:y+162,x-162:x+162]
    yy,xx=np.mgrid[-162:162,-162:162]
    support=np.clip((154-np.hypot(xx,yy))/16,0,1)
    blue,green,red=cv.split(tile.astype('f'))
    a=support*np.clip((red-blue-4)/41,0,1)*np.clip((green-blue-3)/21,0,1)
    # Preserve neutral light from water on top of the rim.
    neutral=np.maximum(blue*.88,(red*.3+green*.52+blue*.18)*.43)
    target=neutral[:,:,None]*np.array([1.045,1.,.95])
    tile[:]=np.uint8(np.clip(tile*(1-a[:,:,None])+target*a[:,:,None],0,255))
    return image
