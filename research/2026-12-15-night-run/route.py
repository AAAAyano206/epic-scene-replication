"""Centreline parameterised by arclength in metres. +d lies left of travel."""
import math
R = 56.0
STRAIGHT = 210.0
HALF = STRAIGHT + R * math.pi
LENGTH = HALF * 2
def frame(s,d=0.0):
    i=math.floor(s/HALF)
    a=s-i*HALF
    if a<=STRAIGHT:
        x,y,theta=a,d,0.
    else:
        theta=(a-STRAIGHT)/R
        x=STRAIGHT+(R-d)*math.sin(theta)
        y=R-(R-d)*math.cos(theta)
    if i%2:x,y=STRAIGHT-x,2*R-y
    return x,y,i*math.pi+theta
def curvature(s):
    return 1/R if s%HALF>STRAIGHT else 0.

