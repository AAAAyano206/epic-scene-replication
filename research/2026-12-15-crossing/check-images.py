"""One row per pair of original setup frames, optional resized previews."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw
w,h=360,206
files=[Path(i) for i in sys.argv[2:] if Path(i).exists()]
if not files:sys.exit(1)
out=Image.new('RGB',(w*3,h*((len(files)+2)//3)))
for i,p in enumerate(files):
    img=Image.open(p).resize((w,h),Image.Resampling.LANCZOS)
    ImageDraw.Draw(img).text((7,7),p.stem,fill='white',stroke_fill='black',stroke_width=2)
    out.paste(img,(i%3*w,i//3*h))
out.save(sys.argv[1],quality=91)
