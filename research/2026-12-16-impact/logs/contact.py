"""Review just the generated first frames before queueing expensive motion takes."""
from pathlib import Path
from PIL import Image,ImageDraw
import sys
files=Path(sys.argv[1]+'.list').read_text().strip().splitlines()
w=352;h=202;out=Image.new('RGB',(w*3,((len(files)+2)//3)*h)); pen=ImageDraw.Draw(out)
for i,line in enumerate(files):
 name=line.split()[0];p=Path(name+'.png');x=i%3*w;y=i//3*h
 if p.exists():
  try:out.paste(Image.open(p).convert('RGB').resize((w,h)),(x,y))
  except OSError:pass
 pen.rectangle((x,y,x+77,y+19),fill=(0,0,0));pen.text((x+4,y+1),name)
out.save(sys.argv[1]+'.jpg',quality=91)
