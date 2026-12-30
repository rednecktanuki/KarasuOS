#!/usr/bin/env python3
"""Makes every KarasuOS sound from scratch: soft bells, glass and air."""
import wave
from pathlib import Path
import numpy as np
S=Path(__file__).resolve().parent.parent/'overlay/usr/share/karasuos/sounds'; S.mkdir(exist_ok=True); r=44100
rng=np.random.default_rng(3); N=lambda n:440*2**((n-69)/12)
def bell(n,d=1.0,g=.3,soft=.004,k=5):
    f=N(n);t=np.arange(int(r*d))/r
    return g*(np.sin(2*np.pi*f*t)*np.exp(-k*t)+.45*np.sin(2*np.pi*2*f*t)*np.exp(-k*1.7*t)+.18*np.sin(2*np.pi*3.01*f*t)*np.exp(-k*3*t)+.09*np.sin(2*np.pi*5.4*f*t)*np.exp(-k*6*t))*np.minimum(1,t/soft)
def pad(ns,d,g=.09):
    t=np.arange(int(r*d))/r; e=np.sin(np.pi*np.minimum(1,t/d))**1.4; return g*e*sum(np.sin(2*np.pi*N(n)*t+i)+.5*np.sin(2*np.pi*N(n)*1.003*t) for i,n in enumerate(ns))
def air(d,lo,hi,g=.1):
    x=rng.normal(size=int(r*d)); X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/r); X*=np.exp(-((f-(lo+hi)/2)/((hi-lo)/2))**2); y=np.fft.irfft(X,len(x)); y/=abs(y).max(); t=np.arange(len(x))/len(x); return g*y*np.sin(np.pi*t)**2
def slide(a,b,d,g=.2):
    t=np.arange(int(r*d))/r; f=N(a)*(N(b)/N(a))**(t/d); return g*np.sin(2*np.pi*np.cumsum(f)/r)*np.sin(np.pi*t/d)
def save(name,total,*ev,peak=.42,echo=.22):
    o=np.zeros(int(r*total))
    for at,x in ev: i=int(at*r); n=min(len(x),len(o)-i); o[i:i+n]+=x[:n]
    for d,g in((.09,echo),(.17,echo*.5),(.29,echo*.25)): k=int(d*r); e=np.zeros_like(o); e[k:]=o[:-k]*g; o=o+e
    n=int(.06*r); o[-n:]*=np.linspace(1,0,n); o*=peak/abs(o).max()
    with wave.open(str(S/f'{name}.wav'),'wb') as w: w.setnchannels(1);w.setsampwidth(2);w.setframerate(r);w.writeframes((o*32767).astype('<i2').tobytes())
save('login',2.4,(0,pad((57,64,69,73),2.2)),(0,air(1.2,900,4200,.05)),(.10,bell(69,1.6)),(.28,bell(76,1.6)),(.46,bell(73,1.5)),(.70,bell(81,1.6,k=3)))
save('notification',.8,(0,bell(76,.6,k=8)),(.10,bell(83,.7,k=7)))
save('warning',.9,(0,bell(71,.5,k=8)),(.15,bell(68,.7,k=7)))
save('error',.9,(0,bell(64,.5,k=9)),(.12,bell(60,.7,k=7)))
save('critical',1.3,(0,bell(67,.4,k=9)),(.14,bell(61,.4,k=9)),(.42,bell(67,.4,k=9)),(.56,bell(61,.7,k=7)))
save('success',1.2,(0,bell(72,.6)),(.09,bell(76,.6)),(.18,bell(79,.7)),(.30,bell(84,.9,k=4)))
save('device-added',.6,(0,bell(69,.4,k=10)),(.09,bell(76,.5,k=9)))
save('device-removed',.6,(0,bell(76,.4,k=10)),(.09,bell(69,.5,k=9)))
save('screenshot',.35,(0,air(.07,2500,8000,.5)),(.08,air(.10,1500,5000,.35)),(.02,bell(88,.2,.05,k=22)),echo=.05,peak=.3)
save('trash',.7,(0,air(.55,700,3800,.4)),(.05,slide(70,55,.45,.10)),echo=.1,peak=.3)
save('battery-low',1.1,(0,bell(69,.5,k=8)),(.20,bell(66,.5,k=8)),(.40,bell(62,.7,k=6)))
save('karasu-appear',.6,(0,slide(76,88,.16,.2)),(.10,bell(88,.4,k=11)),(.17,bell(91,.4,k=11)),peak=.3)
save('karasu-speak',.16,(0,bell(79,.13,.2,k=26)),echo=.05,peak=.16)
save('karasu-poke',.2,(0,slide(72,81,.09,.25)),echo=.08,peak=.26)
