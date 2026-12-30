#!/usr/bin/env python3
"""The default account picture: Karasu in a glass frame."""
from pathlib import Path
from PIL import Image, ImageDraw
R=Path(__file__).resolve().parent.parent/'overlay'
i=Image.open(R/'usr/share/karasuos/packs/karasu-classic/idle.png').convert('RGBA'); w,h=i.size
s=int(w*.78); c=i.crop((int(w*.14),int(h*.03),int(w*.14)+s,int(h*.03)+s)); n=s
bg=Image.new('RGBA',(n,n)); d=ImageDraw.Draw(bg)
for y in range(n): d.line((0,y,n,y),fill=(int(74+90*y/n),int(134+80*y/n),int(226+26*y/n),255))
bg.alpha_composite(c); k=4; m=Image.new('L',(n*k,n*k)); ImageDraw.Draw(m).rounded_rectangle((0,0,n*k-1,n*k-1),n*k//10,fill=255); bg.putalpha(m.resize((n,n)))
g=Image.new('RGBA',(n,n)); ImageDraw.Draw(g).rounded_rectangle((2,2,n-3,n-3),n//10,outline=(255,255,255,235),width=6); bg.alpha_composite(g)
bg.resize((256,256),Image.LANCZOS).save(R/'etc/skel/.face','PNG')
