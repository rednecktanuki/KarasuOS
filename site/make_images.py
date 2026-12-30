#!/usr/bin/env python3
"""Makes the website pictures.  make_images.py ART-FOLDER SCREENSHOT-FOLDER NUNITO-SANS.TTF
ART-FOLDER holds scene.png (the sea), karasu.png and peek.png (cut out). Needs Pillow."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
A,S=Path(sys.argv[1]),Path(sys.argv[2]); R=Path(__file__).resolve().parent; O=R/'assets/img'; O.mkdir(parents=True,exist_ok=True)
P=R.parent/'overlay/usr/share/karasuos'; L=Image.LANCZOS
def save(im,name,q=80): im.save(O/f'{name}.webp',quality=q,method=6)
sea=Image.open(A/'scene.png').convert('RGB'); top=sea.crop((0,60,2900,1250))
for w,q in((1920,74),(1280,72)): save(top.resize((w,round(w*1190/2900)),L),f'sea-{w}',q)
save(sea.crop((0,60,900,1410)).resize((640,960),L),'sea-640',70)
k=Image.open(A/'karasu.png')
for w in(1040,620,380): save(k.resize((w,round(k.height*w/k.width)),L),f'karasu-{w}',82)
if (A/'peek.png').exists(): p=Image.open(A/'peek.png'); save(p.resize((360,round(p.height*360/p.width)),L),'peek',82)
for f in (P/'packs/karasu-classic').glob('*.png'): save(Image.open(f).resize((240,291),L),f'chibi-{f.stem}',80)
for f in S.glob('*.png'):
    im=Image.open(f).convert('RGB'); save(im,f'shot-{f.stem}',80); save(im.resize((720,round(im.height*720/im.width)),L),f'shot-{f.stem}-720',76)
B=R.parent/'overlay/usr/share/backgrounds/karasuos'
for n in('karasu-wide','sea','midnight'): save(Image.open(B/f'{n}.jpg').resize((1280,720),L),f'wall-{n}',74)
orb=Image.open(P/'icons/karasuos.png'); save(orb.resize((96,96),L),'orb',88)
import subprocess
svg=(R.parent/'overlay/usr/share/icons/hicolor/scalable/apps/karasuos.svg').read_text(); (O/'logo.svg').write_text(svg)
def font(z,b=900):
    f=ImageFont.truetype(sys.argv[3],z); f.set_variation_by_axes([b]); return f
og=top.resize((1536,630),L).crop((0,0,1200,630)).convert('RGBA'); kk=k.resize((590,round(k.height*590/k.width)),L); og.alpha_composite(kk,(600,630-kk.height+6)); d=ImageDraw.Draw(og)
sh=Image.new('RGBA',og.size); sd=ImageDraw.Draw(sh)
from PIL import ImageFilter
for D,c in((sd,(3,20,90,235)),(d,'white')):
    if D is d: og.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9))); d=ImageDraw.Draw(og); D=d
    D.text((64,200),'KarasuOS',font=font(104),fill=c); D.text((68,330),'Make computing',font=font(46,700),fill=c); D.text((68,386),'personal again.',font=font(46,700),fill=c)
og.convert('RGB').save(O/'social.jpg',quality=84,optimize=True)
subprocess.run(['convert','-background','none','-density','600',str(O/'logo.svg'),'-resize','180x180',str(O/'icon-180.png')],check=True)
subprocess.run(['convert','-background','none','-density','600',str(O/'logo.svg'),'-resize','32x32',str(O/'icon-32.png')],check=True)
