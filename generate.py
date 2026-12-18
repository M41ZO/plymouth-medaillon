#!/usr/bin/env python3
"""Génère les images du thème Plymouth « medaillon » à partir d'un PNG transparent.

Usage :  python3 generate.py [logo.png] [dossier_du_theme]
Défauts : source/logo.png  ->  theme/medaillon/

Produit dans le dossier du thème :
  logo-<k>.png   médaillon pré-incliné (balancier), k = 0..GEN_LOGO_COUNT-1
  shine-<i>.png  reflet pré-masqué, recadré sur la bande, i = 0..GEN_SHINE_FRAMES-1
  shadow.png     ombre portée floutée
  entry.png, dot.png, bar.png   éléments d'interface (mot de passe, progression)
Met aussi à jour le bloc « GENERATED » de medaillon.script s'il est présent.
Dépendances : python3-pil, python3-numpy  (sudo apt install python3-pil python3-numpy)
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "source" / "logo.png"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "theme" / "medaillon"

# ---------------------------------------------------------------- Réglages ---
BASE_HEIGHT = 480        # hauteur du médaillon (px) dans les images de base
PADDING = 0.07           # marge transparente autour, en fraction de BASE_HEIGHT
SWING_MAX_DEG = 2.0      # inclinaison max pré-rendue (le script peut en utiliser moins)
SWING_STEP_DEG = 0.25    # pas angulaire entre deux images du balancier
SHINE_FRAMES = 60        # images pour un passage du reflet (60-90)
SHINE_TILT_DEG = 25      # inclinaison de la bande de reflet / verticale
SHINE_CORE = 0.05        # demi-largeur du cœur lumineux (fraction de hauteur)
SHINE_SOFT = 0.11        # largeur du dégradé de bord (fraction de hauteur)
SHINE_SECOND = 0.45      # intensité d'un 2e filet plus fin (0 = aucun)
BEVEL = 0.30             # liseré « métal » sur le bord, éclairé en haut à gauche (0 = aucun)
SHADOW_BLUR = 0.045      # flou de l'ombre (fraction de hauteur)
SHADOW_OPACITY = 0.70    # opacité max de l'ombre
SHADOW_OFFSET = 0.045    # décalage vertical de l'ombre (fraction de hauteur)
SHADOW_SHRINK = 0.94     # l'ombre est un peu plus petite que le médaillon
# -----------------------------------------------------------------------------


def premul_resize(im, size):
    """Redimensionne en alpha prémultiplié (évite les franges sombres)."""
    return im.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")


def premul_rotate(im, deg):
    """Rotation autour du centre, sens trigonométrique (anti-horaire) pour deg > 0."""
    return im.convert("RGBa").rotate(deg, resample=Image.BICUBIC).convert("RGBA")


def blur_array(a, sigma):
    """Flou gaussien séparable d'un tableau float (numpy pur)."""
    r = int(math.ceil(3 * sigma))
    x = np.arange(-r, r + 1, dtype=np.float32)
    w = np.exp(-0.5 * (x / sigma) ** 2)
    w /= w.sum()
    out = np.asarray(a, np.float32)
    for axis in (0, 1):
        p = np.pad(out, [(r, r) if ax == axis else (0, 0) for ax in (0, 1)], mode="edge")
        n = out.shape[axis]
        out = sum(wk * np.take(p, range(k, k + n), axis=axis) for k, wk in enumerate(w))
    return out


def load_logo():
    im = Image.open(SRC).convert("RGBA")
    alpha = np.asarray(im)[..., 3]
    if alpha.min() > 250:
        sys.exit("Le PNG n'a pas de transparence : détourez le logo (fond transparent) d'abord.")
    ys, xs = np.where(alpha > 8)
    im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))   # recadrage serré
    w = round(im.width * BASE_HEIGHT / im.height)
    im = premul_resize(im, (w, BASE_HEIGHT))
    pad = round(PADDING * BASE_HEIGHT)
    W, H = w + 2 * pad, BASE_HEIGHT + 2 * pad
    W += W % 2
    H += H % 2                                       # dimensions paires -> centre exact
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.paste(im, ((W - w) // 2, (H - BASE_HEIGHT) // 2))
    return canvas


def add_bevel(im):
    """Liseré clair/sombre le long de la silhouette, effet bord de pièce."""
    if BEVEL <= 0:
        return im
    arr = np.asarray(im).astype(np.float32)
    a = arr[..., 3] / 255.0
    sigma = 0.012 * BASE_HEIGHT
    ab = blur_array(a, sigma)
    gy, gx = np.gradient(ab)
    mag = np.hypot(gx, gy) + 1e-6
    nx, ny = -gx / mag, -gy / mag                    # normale sortante
    lx, ly = -0.6, -0.8                              # lumière en haut à gauche
    edge = np.clip(mag * sigma * 2.5, 0, 1) * a
    shade = (nx * lx + ny * ly) * edge * BEVEL
    rgb = arr[..., :3]
    hi = np.clip(shade, 0, None)[..., None]
    lo = np.clip(-shade, 0, None)[..., None]
    rgb = rgb + hi * (255 - rgb) - lo * rgb * 0.8
    arr[..., :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def band_profile(d, H):
    """Profil de la bande de reflet selon la distance perpendiculaire d (px)."""
    core, soft = SHINE_CORE * H, SHINE_SOFT * H
    s = np.clip(1 - (np.abs(d) - core) / soft, 0, 1)
    p = s * s * (3 - 2 * s)                          # smoothstep : bords doux
    if SHINE_SECOND > 0:                             # filet secondaire, à droite
        c2, s2 = core + soft + 0.05 * H, 0.014 * H
        p = p + SHINE_SECOND * np.exp(-0.5 * ((d - c2) / s2) ** 2)
    return np.clip(p, 0, 1)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in list(OUT.glob("logo-*.png")) + list(OUT.glob("shine-*.png")):
        old.unlink()                                 # purge d'une génération précédente

    base = add_bevel(load_logo())
    W, H = base.size

    # 1) Médaillon pré-incliné : angle_k = -MAX + k * STEP  (k = 0 -> -MAX)
    n_ang = int(round(2 * SWING_MAX_DEG / SWING_STEP_DEG)) + 1
    min_mask = np.ones((H, W), np.float32)
    for k in range(n_ang):
        deg = -SWING_MAX_DEG + k * SWING_STEP_DEG
        rot = premul_rotate(base, deg)
        rot.save(OUT / f"logo-{k}.png", optimize=True)
        min_mask = np.minimum(min_mask, np.asarray(rot)[..., 3] / 255.0)
    # Le reflet n'est pas tourné : on le masque par l'INTERSECTION de toutes les
    # silhouettes inclinées -> il ne déborde jamais, quelle que soit l'inclinaison.

    # 2) Reflet : bande « / » qui balaie de gauche (hors champ) à droite (hors champ).
    th = math.radians(SHINE_TILT_DEG)
    ext = max((SHINE_CORE + SHINE_SOFT) * H, (SHINE_CORE + SHINE_SOFT + 0.05 + 0.045) * H
              if SHINE_SECOND > 0 else 0)
    Wb = int(math.ceil(2 * (ext / math.cos(th) + (H / 2) * math.tan(th)))) + 4
    Wb += Wb % 2
    ys = np.arange(H, dtype=np.float32)[:, None] + 0.5
    for i in range(SHINE_FRAMES):
        # MÊME formule que dans medaillon.script (shine_left) : ne pas modifier seule.
        left = math.floor(-Wb + i * (W + Wb) / (SHINE_FRAMES - 1))
        xc = left + Wb / 2
        xs = np.arange(left, left + Wb, dtype=np.float32)[None, :] + 0.5
        d = (xs - xc - (H / 2 - ys) * math.tan(th)) * math.cos(th)
        alpha = band_profile(d, H)
        inside = (xs >= 0) & (xs < W)
        cols = np.clip(np.arange(left, left + Wb), 0, W - 1)
        alpha = alpha * np.where(inside, min_mask[:, cols], 0)
        frame = np.zeros((H, Wb, 4), np.uint8)
        frame[..., :3] = 255
        frame[..., 3] = np.round(alpha * 255).astype(np.uint8)
        Image.fromarray(frame, "RGBA").save(OUT / f"shine-{i}.png", optimize=True)

    # 3) Ombre portée : silhouette réduite, décalée vers le bas, floutée.
    a = np.asarray(base)[..., 3] / 255.0
    sig = SHADOW_BLUR * BASE_HEIGHT
    off = SHADOW_OFFSET * BASE_HEIGHT
    e = int(math.ceil(3 * sig + off))
    sw, sh = W + 2 * e, H + 2 * e
    small = Image.fromarray((a * 255).astype(np.uint8), "L")
    small = small.resize((round(W * SHADOW_SHRINK), round(H * SHADOW_SHRINK)), Image.LANCZOS)
    sa = Image.new("L", (sw, sh), 0)
    sa.paste(small, ((sw - small.width) // 2, (sh - small.height) // 2 + round(off)))
    sa = sa.filter(ImageFilter.GaussianBlur(sig))
    sa = sa.point(lambda v: round(v * SHADOW_OPACITY))
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 6, 0))
    shadow.putalpha(sa)
    shadow.save(OUT / "shadow.png", optimize=True)     # centré sur le centre du médaillon

    # 4) Interface (dessinée en 2x, le script la réduit selon la résolution).
    ss = 8
    ew, eh = 640, 68
    big = Image.new("RGBA", (ew * ss // 2, eh * ss // 2), (0, 0, 0, 0))
    dr = ImageDraw.Draw(big)
    dr.rounded_rectangle((ss, ss, big.width - ss, big.height - ss), radius=big.height // 2 - ss,
                         fill=(255, 255, 255, 20), outline=(255, 255, 255, 120), width=ss * 2)
    big.resize((ew, eh), Image.LANCZOS).save(OUT / "entry.png", optimize=True)
    big = Image.new("RGBA", (24 * ss, 24 * ss), (0, 0, 0, 0))
    ImageDraw.Draw(big).ellipse((ss, ss, big.width - ss, big.height - ss), fill=(255, 255, 255, 255))
    big.resize((24, 24), Image.LANCZOS).save(OUT / "dot.png", optimize=True)
    Image.new("RGBA", (4, 4), (255, 255, 255, 255)).save(OUT / "bar.png")

    # 5) Reporte les constantes de génération dans le script du thème.
    script = OUT / "medaillon.script"
    block = (
        "# --- BEGIN GENERATED (generate.py) : ne pas éditer à la main ---\n"
        f"GEN_SWING_MAX_DEG  = {SWING_MAX_DEG};\n"
        f"GEN_SWING_STEP_DEG = {SWING_STEP_DEG};\n"
        f"GEN_LOGO_COUNT     = {n_ang};\n"
        f"GEN_SHINE_FRAMES   = {SHINE_FRAMES};\n"
        f"GEN_PADDING        = {PADDING};\n"
        "# --- END GENERATED ---"
    )
    if script.exists():
        txt = script.read_text(encoding="utf-8")
        new, n = re.subn(r"# --- BEGIN GENERATED.*?# --- END GENERATED ---", block, txt, flags=re.S)
        if n:
            script.write_text(new, encoding="utf-8")
            print("medaillon.script : bloc GENERATED mis à jour")
        else:
            print("ATTENTION : bloc GENERATED introuvable dans medaillon.script")
    else:
        print("ATTENTION : medaillon.script absent de", OUT, "- copiez-le puis relancez.")

    total = sum(p.stat().st_size for p in OUT.glob("*.png"))
    print(f"Médaillon {W}x{H}, {n_ang} inclinaisons, {SHINE_FRAMES} reflets {Wb}x{H}, "
          f"PNG total {total / 1e6:.1f} Mo -> {OUT}")


if __name__ == "__main__":
    main()
