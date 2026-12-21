"""Bind the wide camera's 60 original shutter instants to the additional 240."""
from pathlib import Path
from printlab import Q
import os
def link():
    for part in ['','depth']:
        (Q/'square'/part).mkdir(exist_ok=True,parents=True)
    for i in range(6720,7020,5):
        for p in [f'{i}.jpg',f'depth/z{i}.png']:
            src=Q/'witness'/p
            dst=Q/'square'/p
            if dst.exists():assert dst.samefile(src)
            else:os.link(src,dst)
if __name__=='__main__':link()
