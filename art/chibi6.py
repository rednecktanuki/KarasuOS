#!/usr/bin/env python3
"""Fits the second set of expressions to the first: chibi6.py FOLDER-WITH-NAME4x.png PACK-FOLDER
Redraws the hair clip, brings the colours closer, drops dust, and puts her boots in the same place."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
src, out = map(Path, sys.argv[1:3])
W, H, FX, FY, TALL = 384, 465, 193, 458, 451
# where the clip's plate is in each picture: top, right, bottom, left, in the 4x pictures
CLIP = {"confused": ((290,55,70,70),((233,32),(365,150),(168,362),(35,235))), "facepalm": ((800,70,80,85),((247,45),(368,155),(165,360),(40,245))),
        "mischievous": ((1320,75,80,85),((240,37),(357,148),(148,357),(33,240))), "relieved": ((305,570,75,70),((232,45),(352,180),(152,338),(32,190))),
        "affectionate": ((810,570,75,75),((222,35),(355,138),(168,345),(38,230))), "focused": ((1325,595,80,80),((238,45),(355,165),(165,378),(45,250)))}
for i, (name, ((cx, cy, cw, ch), pts)) in enumerate(CLIP.items()):
    im = Image.open(src / f"{name}4x.png").convert("RGBA"); a = np.asarray(im).astype(float)
    # colours: a little less saturated, lighter highlights
    hsv = np.asarray(im.convert("RGB").convert("HSV")).astype(float); h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    purple = np.clip(1 - np.abs(h - 200) / 26, 0, 1) ** .5
    s2 = s * (1 - purple * (.20 + .12 * (v > 200))); v2 = np.clip(v * (1 + .05 * purple), 0, 255); h2 = h - purple * 3
    rgb = Image.fromarray(np.stack([h2, s2, v2], -1).clip(0, 255).astype("uint8"), "HSV").convert("RGB")
    # the clip
    ox, oy = (i % 3) * 512, (i // 3) * 511
    q = [((cx + x * cw / 400 - ox) * 4, (cy + y * ch / 400 - oy) * 4) for x, y in pts]
    top, right, bottom, left = map(np.array, q)
    k = 3; big = Image.new("L", (im.width * k // 2, im.height * k // 2)); z = k / 2
    at = lambda u, t: tuple(((1-u)*(1-t)*left + u*(1-t)*top + u*t*right + (1-u)*t*bottom) * z)     # u runs along the long side
    d = ImageDraw.Draw(big); d.polygon([at(0,0), at(1,0), at(1,1), at(0,1)], fill=255)
    dark = Image.new("L", big.size); d = ImageDraw.Draw(dark); m = .035; n1, n2 = 5, 3
    for a1 in range(n1):
        for a2 in range(n2):
            if (a1 + a2) % 2:
                u0, u1, t0, t1 = m+(1-2*m)*a1/n1, m+(1-2*m)*(a1+1)/n1, m*1.5+(1-3*m)*a2/n2, m*1.5+(1-3*m)*(a2+1)/n2
                d.polygon([at(u0,t0), at(u1,t0), at(u1,t1), at(u0,t1)], fill=255)
    plate, dark = big.resize(im.size, 1), dark.resize(im.size, 1)
    shade = np.zeros((im.height, im.width, 3), "uint8"); yy = np.linspace(0, 1, im.height)[:, None]; shade[...] = (250, 248, 253)
    low = Image.new("L", big.size); ImageDraw.Draw(low).polygon([at(0,.955), at(1,.955), at(1,1), at(0,1)], fill=150); low = low.resize(im.size, 1)
    rgb.paste(Image.fromarray(shade), (0, 0), plate); rgb.paste((206, 198, 222), (0, 0), low); rgb.paste((43, 33, 62), (0, 0), dark)
    ln = ImageDraw.Draw(rgb); ln.line([tuple(p) for p in (top, right, bottom, left, top, right)], fill=(22, 14, 34), width=11, joint="curve")
    # cut out: keep her and the solid symbols, drop specks
    al = np.clip((a[..., 3] - 60) / 165, 0, 1); lab, n = nd.label(al > .15); idx = np.arange(1, n + 1); size = nd.sum(np.ones_like(al), lab, idx); solid = nd.mean(al, lab, idx)
    keep = [j for j in idx if size[j-1] > 1500 and solid[j-1] > .6]; al[~np.isin(lab, keep)] = 0
    body = keep[int(np.argmax([size[j-1] for j in keep]))]; ys, xs = np.where((lab == body) & (al > .5)); foot = xs[ys > ys.max() - 110]; mid = (foot.min() + foot.max()) / 2
    f = TALL / (ys.max() - ys.min()); rgb.putalpha(Image.fromarray((al * 255).astype("uint8")))
    p = np.asarray(rgb).astype("f4"); p[..., :3] *= p[..., 3:] / 255                                  # premultiplied, so no light edges
    small = Image.merge("RGBA", [Image.fromarray(c).resize((round(im.width*f), round(im.height*f)), Image.LANCZOS).convert("L") for c in p.transpose(2, 0, 1)])
    p = np.asarray(small).astype("f4"); p[..., :3] = np.where(p[..., 3:] > 0, p[..., :3] * 255 / np.maximum(p[..., 3:], 1), 0)
    done = Image.new("RGBA", (W, H)); done.paste(Image.fromarray(p.clip(0, 255).astype("uint8"), "RGBA"), (round(FX - mid * f), round(FY - ys.max() * f)))
    done.save(out / f"{name}.png", optimize=True); print(name, "pieces", len(keep), "x", round(FX - xs.min()*0 - mid*f + np.where((al > .5).any(0))[0].min()*f), round(FX - mid*f + np.where((al > .5).any(0))[0].max()*f))
