#!/usr/bin/env python3
"""Aperçu hors Plymouth : rejoue la logique de medaillon.script en Python.

Usage : python3 preview.py [LARGEURxHAUTEUR] [secondes]
Sortie : preview/preview.gif (moitié de la résolution) et quelques PNG.
Sert à régler l'effet sans redémarrer ; le rendu final reste celui de Plymouth.
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
THEME = HERE / "theme" / "medaillon"
OUTD = HERE / "preview"
SW, SH = map(int, (sys.argv[1] if len(sys.argv) > 1 else "1920x1080").split("x"))
DURATION = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
FPS = 20

# Lit les réglages numériques du script (NOM = valeur;)
src = (THEME / "medaillon.script").read_text(encoding="utf-8")
V = {m[0]: float(m[1]) for m in re.findall(r"^\s*([A-Z_]+)\s*=\s*(-?[\d.]+);", src, re.M)}
for m in re.findall(r"([A-Z_]+_[RGB]) = (-?[\d.]+);", src):
    V[m[0]] = float(m[1])
STYLE = re.search(r'PROGRESS_STYLE\s*=\s*"(\w+)"', src).group(1)


def ifloor(v):
    return math.floor(v)


def iround(v):
    return math.floor(v + 0.5)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smooth(v):
    x = clamp(v, 0, 1)
    return x * x * (3 - 2 * x)


def load(name, size=None):
    im = Image.open(THEME / name).convert("RGBA")
    return im.resize(size, Image.BILINEAR) if size else im


BASE_W, BASE_H = load("logo-0.png").size
SHINE_W = load("shine-0.png").width
N, NL = int(V["GEN_SHINE_FRAMES"]), int(V["GEN_LOGO_COUNT"])
UI = clamp(SH / 1080, 0.7, 2.5)
ch = SH * V["MEDALLION_HEIGHT"]
if V["MEDALLION_MAX_PX"] > 0:
    ch = min(ch, V["MEDALLION_MAX_PX"])
K = ch * (1 + 2 * V["GEN_PADDING"]) / BASE_H
LW, LH, SDW = iround(BASE_W * K), iround(BASE_H * K), iround(SHINE_W * K)
CX, CY = SW / 2, SH * V["CENTER_Y"]
LX, LY = iround(CX - LW / 2), iround(CY - LH / 2)
sh_raw = load("shadow.png")
shadow = sh_raw.resize((iround(sh_raw.width * K), iround(sh_raw.height * K)), Image.BILINEAR)
SHX, SHY = iround(CX - shadow.width / 2), iround(CY - shadow.height / 2)
logos = {}
shines = {}
PY = iround(CY + ch / 2 + ch * 0.17)
BW, BH = iround(ch * 0.55), clamp(iround(2 * UI), 1, 6)

ys = np.linspace(0, 1, SH)[:, None, None]
top = np.array([V["BG_TOP_R"], V["BG_TOP_G"], V["BG_TOP_B"]]) * 255
bot = np.array([V["BG_BOT_R"], V["BG_BOT_G"], V["BG_BOT_B"]]) * 255
BG = (top * (1 - ys) + bot * ys) * np.ones((1, SW, 1))


def over(dst, im, x, y, op):
    """Compose im (RGBA) sur dst (float RGB) avec une opacité globale."""
    if op <= 0:
        return
    a = np.asarray(im, np.float32)
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + im.width, SW), min(y + im.height, SH)
    if x1 <= x0 or y1 <= y0:
        return
    a = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = a[..., 3:4] / 255 * op
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - al) + a[..., :3] * al


def frame(t, prog):
    f = smooth(t / V["FADE_IN"]) if V["FADE_IN"] > 0 else 1
    img = BG * f
    tilt = math.sin(2 * math.pi * t / V["SWING_PERIOD"])
    k = clamp(iround((V["SWING_DEG"] * tilt + V["GEN_SWING_MAX_DEG"]) / V["GEN_SWING_STEP_DEG"]), 0, NL - 1)
    dx = iround(V["SWING_PX"] * UI * tilt)
    over(img, shadow, SHX + iround(dx * V["SHADOW_PARALLAX"]), SHY, V["SHADOW_OPACITY"] * f)
    if k not in logos:
        logos[k] = load(f"logo-{k}.png", (LW, LH))
    over(img, logos[k], LX + dx, LY, f)
    ct, op, p = t - V["SHINE_DELAY"], 0, 0
    if ct >= 0:
        period = V["SHINE_DURATION"] + V["SHINE_PAUSE"]
        pt = ct - ifloor(ct / period) * period
        if pt < V["SHINE_DURATION"]:
            p = pt / V["SHINE_DURATION"]
            p = 0.6 * p + 0.4 * smooth(p) + V["SHINE_SYNC"] * tilt
            op = V["SHINE_OPACITY"] * f * (1 + V["SHINE_TILT_GAIN"] * tilt)
    if op > 0:
        pos = clamp(p, 0, 1) * (N - 1)
        i0 = clamp(ifloor(pos), 0, N - 2)
        fr = pos - i0
        for i, o in ((i0, (1 - fr) * op), (i0 + 1, fr * op)):
            if i not in shines:
                shines[i] = load(f"shine-{i}.png", (SDW, LH))
            left = ifloor(-SHINE_W + i * (BASE_W + SHINE_W) / (N - 1))
            over(img, shines[i], LX + dx + iround(left * K), LY, o)
    if STYLE == "bar":
        bar = Image.new("RGBA", (BW, BH), (255, 255, 255, 255))
        over(img, bar, iround(CX - BW / 2), PY, 0.12 * f)
        w = iround(BW * prog)
        if w >= 1:
            over(img, bar.resize((w, BH)), iround(CX - BW / 2), PY, 0.55 * f)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


OUTD.mkdir(exist_ok=True)
frames = []
n = int(DURATION * FPS)
for j in range(n):
    t = j / FPS
    fr = frame(t, min(1, t / DURATION))
    if j in (int(0.25 * FPS), int(2.2 * FPS), int(2.9 * FPS)):
        fr.save(OUTD / f"still-{t:.2f}s.png")
    frames.append(fr.resize((SW // 2, SH // 2), Image.LANCZOS))
frames[0].save(OUTD / "preview.gif", save_all=True, append_images=frames[1:],
               duration=int(1000 / FPS), loop=0)
print(f"{SW}x{SH}: médaillon {LW}x{LH} (K={K:.3f}) -> {OUTD}/preview.gif")
