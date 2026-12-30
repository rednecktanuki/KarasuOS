#!/usr/bin/env python3
"""Cuts the default wallpaper for each screen shape so Karasu is never cropped. Argument: the original picture."""
import sys
from pathlib import Path
from PIL import Image
B=Path(__file__).resolve().parent.parent/'overlay/usr/share/backgrounds/karasuos'
im=Image.open(sys.argv[1]).convert('RGB'); w,h=im.size
# name, shape, size, how far to the right the cut sits (1 = right edge)
for name,ratio,size,right in(('karasu-wide',16/9,(1920,1080),.5),('karasu-16x10',16/10,(1680,1050),1),('karasu-classic',4/3,(1400,1050),.94)):
    cw=min(w,round(h*ratio)); ch=min(h,round(cw/ratio)); x=round((w-cw)*right); y=(h-ch)//2
    im.crop((x,y,x+cw,y+ch)).resize(size,Image.LANCZOS).save(B/f'{name}.jpg',quality=92,optimize=True)
