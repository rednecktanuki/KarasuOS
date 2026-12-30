#!/usr/bin/env python3
"""Cuts 2x2 expression sheets into one aligned set.  chibi.py OUT sheet.png:idle,talk,giggle,annoyed ..."""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
FEET_X, FEET_Y, W, H = 258, 612, 512, 620     # where her boots go in every picture
for arg in sys.argv[2:]:
    sheet,names=arg.split(':'); a=np.asarray(Image.open(sheet).convert('RGBA')).astype(float); hh,ww=a.shape[0]//2,a.shape[1]//2
    for k,name in enumerate(names.split(',')):
        c=a[(k//2)*hh:(k//2+1)*hh,(k%2)*ww:(k%2+1)*ww].copy(); al=np.clip((c[...,3]-40)/185,0,1)
        lab,n=nd.label(al>0); idx=range(1,n+1); size=nd.sum(np.ones_like(al),lab,idx); solid=nd.mean(al,lab,idx)
        keep=[i for i in idx if size[i-1]>140 and solid[i-1]>.5]; al[~np.isin(lab,keep)]=0      # drop faint dust, keep sweat drops and sparkles
        body=keep[int(np.argmax([size[i-1] for i in keep]))]; ys,xs=np.where((lab==body)&(al>.5)); bottom=ys.max(); boots=xs[ys>bottom-30]; cx=(boots.min()+boots.max())//2
        c[...,3]=al*255; o=np.zeros((H,W,4)); dx,dy=FEET_X-cx,FEET_Y-bottom
        yy,xx=np.where(al>0); ok=(yy+dy>=0)&(yy+dy<H)&(xx+dx>=0)&(xx+dx<W); lost=(~ok).sum(); o[yy[ok]+dy,xx[ok]+dx]=c[yy[ok],xx[ok]]
        Image.fromarray(o.round().astype('uint8'),'RGBA').resize((W*3//4,H*3//4),Image.LANCZOS).save(out/f'{name}.png',optimize=True)
        print(f'{name:12} moved {dx:+d},{dy:+d}  height {bottom-ys.min()+1}  pieces {len(keep)}  lost pixels {lost}')
