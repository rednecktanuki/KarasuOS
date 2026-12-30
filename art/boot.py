#!/usr/bin/env python3
"""Draws KarasuOS's boot art: background, glass orb, light ring, wordmark. Needs numpy, scipy and Pillow."""
import subprocess, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
R=Path(__file__).resolve().parent.parent
P=R/'overlay/usr/share/plymouth/themes/karasuos'; G=R/'boot/grub'; S=R/'overlay/usr/share/karasuos'
rng=np.random.default_rng(7)
def font(style): return subprocess.run(['fc-match','-f','%{file}|%{index}',style],capture_output=True,text=True).stdout.split('|')
def load(style,size):
    f,i=font(style); f=ImageFont.truetype(f,size,index=int(i)&0xffff)
    return f
def background(w,h):
    y,x=np.mgrid[0:h,0:w]; u=x/w; v=y/h
    top=np.array([5,9,28.]); mid=np.array([13,27,72.]); low=np.array([9,14,44.])
    t=np.clip(v/.62,0,1)[...,None]; b=np.clip((v-.62)/.38,0,1)[...,None]
    c=top*(1-t)+mid*t; c=c*(1-b)+low*b
    glow=np.exp(-(((u-.5)/.42)**2+((v-.36)/.42)**2))[...,None]; c=c+glow*np.array([14,34,78.])
    # two soft bands of light, like distant northern lights
    for amp,pos,wid,col,ph in ((.05,.70,.055,(34,82,150),.4),(.035,.78,.04,(70,58,150),2.1)):
        line=pos+amp*np.sin(u*3.1*1.4+ph)-.05*(u-.5); d=(v-line)/wid
        band=np.where(d<0,np.exp(-(d*1.1)**2),np.exp(-(d*3.2)**2))*(.35+.65*np.sin(np.pi*u)**2)
        c=c+(band[...,None]*.42)*np.array(col,float)
    c=c+rng.uniform(-.5,.5,(h,w,1))
    return Image.fromarray(np.clip(c,0,255).round().astype('uint8'))
def orb(n):
    k=3; N=n*k; y,x=np.mgrid[0:N,0:N]; X=(x-N/2+.5)/(N/2*.96); Y=(y-N/2+.5)/(N/2*.96); r=np.hypot(X,Y)
    inside=np.clip((1-r)*N/2*.96,0,1); z=np.sqrt(np.clip(1-r*r,0,1))
    lerp=lambda a,b,t:np.array(a,float)*(1-t[...,None])+np.array(b,float)*t[...,None]
    c=lerp((16,26,92),(46,132,226),np.clip((Y+.75)/1.7,0,1)**1.5)
    c+= (np.exp(-((X+.05)**2+(Y-.95)**2)/.30)[...,None])*np.array([120,190,170.])
    c+= (np.exp(-((X-.55)**2+(Y+.35)**2)/.22)[...,None])*np.array([92,52,150.])
    # the mark: two overlapping panes of glass, the same shape as the logo on the website
    def pane(cx,cy,hw,hh):
        u=(X-cx)+(Y-cy)*.30; v=(Y-cy)+(X-cx)*.16; q=np.maximum(np.abs(u)/hw,np.abs(v)/hh)
        return np.clip((1-q)*hw*N/2.2,0,1),np.clip((1-q)*hw*N/2.2,0,1)*np.clip((q-.90)*hw*N/2.2,0,1)
    f1,e1=pane(-.13,-.10,.34,.32); f2,e2=pane(.15,.13,.34,.32); edge=np.clip(e1+e2,0,1)
    fill=np.clip(f1*.62+f2*.30,0,1)*(1-edge); m=np.clip(fill+edge,0,1); blur=nd.gaussian_filter(m,N*.03); c+=blur[...,None]*np.array([80,130,190.])*.5
    c=c*(1-m[...,None]*.92)+np.array([236,246,255.])*m[...,None]*.92
    c*= (0.62+.38*z)[...,None]
    c+= (np.clip((r-.86)/.14,0,1)**2)[...,None]*np.array([120,170,235.])*.75*np.clip(.55-Y*.6,.15,1)[...,None]
    g=np.clip(1-((X/.74)**2+((Y+.50)/.40)**2),0,1); gloss=np.clip(g*6,0,1)*np.clip((-.12-Y)/.8,0,1)*.62
    c=c*(1-gloss[...,None])+255*gloss[...,None]
    im=Image.fromarray(np.dstack([np.clip(c,0,255),inside*255]).round().astype('uint8'),'RGBA')
    return im.resize((n,n),Image.LANCZOS)
def halo(im,pad,col=(70,130,230),strength=.55):
    n=im.size[0]+2*pad; o=Image.new('RGBA',(n,n)); y,x=np.mgrid[0:n,0:n]; r=np.hypot(x-n/2,y-n/2); R0=im.size[0]/2*.95
    a=np.where(r<R0,1,np.clip(1-(r-R0)/pad,0,1)**2.2)*strength*255
    h=np.zeros((n,n,4),'uint8'); h[...,:3]=col; h[...,3]=a; o=Image.fromarray(h,'RGBA'); o.alpha_composite(im,(pad,pad)); return o
def ring(n,phase):
    k=2;N=n*k;y,x=np.mgrid[0:N,0:N];X=x-N/2+.5;Y=y-N/2+.5;r=np.hypot(X,Y);R0=N*.455
    a=((np.arctan2(Y,X)-phase)/(2*np.pi))%1       # 0 just behind the head, 1 all the way round
    tail=np.where(a>.40,((a-.40)/.60)**2.4,0); core=np.exp(-((r-R0)/(N*.0065))**2); soft=np.exp(-((r-R0)/(N*.022))**2)*.38
    al=np.clip((core+soft)*tail+core*.10,0,1); w=np.clip(tail*core,0,1)[...,None]
    c=np.array([110,176,255.])*(1-w)+np.array([240,250,255.])*w
    hx,hy=R0*np.cos(phase),R0*np.sin(phase); head=np.exp(-((X-hx)**2+(Y-hy)**2)/(N*.018)**2); al=np.clip(al+head,0,1); c=c*(1-head[...,None])+255*head[...,None]
    return Image.fromarray(np.dstack([c,al*255]).round().astype('uint8'),'RGBA').resize((n,n),Image.LANCZOS)
def word(text,size,style='Inter Display:light',col=(236,243,255),spacing=.04):
    k=4;f=load(style,size*k);wid=sum(f.getlength(ch)+size*k*spacing for ch in text);im=Image.new('RGBA',(int(wid+size*k*.6),int(size*k*1.7)));d=ImageDraw.Draw(im);x=size*k*.3
    for ch in text: d.text((x,size*k*.2),ch,font=f,fill=col+(255,)); x+=f.getlength(ch)+size*k*spacing
    sh=Image.new('RGBA',im.size,(4,10,40,0));sh.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(size*k*.12)).point(lambda v:int(v*.7)));sh.alpha_composite(im)
    return sh.resize((im.size[0]//k,im.size[1]//k),Image.LANCZOS)
if __name__=='__main__':
    for d in(P,G): d.mkdir(parents=True,exist_ok=True)
    background(1024,768).save(P/'background.png',optimize=True); background(1024,768).save(G/'background.png',optimize=True)
    o=orb(148); halo(o,46).save(P/'orb.png',optimize=True); halo(o,46).save(G/'orb.png',optimize=True)
    for i in range(30): ring(196,2*np.pi*i/30-np.pi/2).save(P/f'ring-{i}.png',optimize=True)
    word('KarasuOS',34).save(P/'wordmark.png',optimize=True); word('KarasuOS',34).save(G/'wordmark.png',optimize=True)
    # password box for encrypted disks, used later
    im=Image.new('RGBA',(320*3,44*3));ImageDraw.Draw(im).rounded_rectangle((3,3,320*3-4,44*3-4),24,fill=(10,18,54,190),outline=(120,170,240,200),width=4);im.resize((320,44),Image.LANCZOS).save(P/'entry.png')
    im=Image.new('RGBA',(40,40));ImageDraw.Draw(im).ellipse((4,4,35,35),fill=(225,238,255,255));im.resize((10,10),Image.LANCZOS).save(P/'bullet.png')
    # menu highlight, cut in three so it can stretch
    im=Image.new('RGBA',(120*4,34*4));d=ImageDraw.Draw(im);d.rounded_rectangle((2,2,477,133),28,fill=(84,140,226,74),outline=(170,206,255,150),width=4)
    g=Image.new('RGBA',im.size);ImageDraw.Draw(g).rounded_rectangle((8,8,471,66),22,fill=(255,255,255,34));im.alpha_composite(g);im=im.resize((120,34),Image.LANCZOS)
    im.crop((0,0,10,34)).save(G/'select_w.png');im.crop((10,0,18,34)).save(G/'select_c.png');im.crop((110,0,120,34)).save(G/'select_e.png')
    bg=background(640,480); h=halo(orb(110),34); bg.paste(h,(320-h.size[0]//2,96-h.size[1]//2+16),h); w=word('KarasuOS',24); bg.paste(w,(320-w.size[0]//2,176),w); bg.save(R/'boot/splash.png',optimize=True)
    (S/'icons').mkdir(exist_ok=True); orb(256).save(S/'icons/karasuos.png',optimize=True)
