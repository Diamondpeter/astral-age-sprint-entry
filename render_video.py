#!/usr/bin/env python3
"""Astral Age Sprint — render the pilot video end to end.

Paints 8 vertical scenes (1080x1920) with Pillow/NumPy, animates each with a
slow zoom, crossfades them into one 60-second vertical video, synthesises an
original synth-pad soundtrack from scratch, and rebuilds keyframes.jpg with
the kit's exact commands. Everything is procedural and original: no borrowed
clips, art, music or people.

Run from the repository root:  python3 render_video.py
Outputs: video.mp4, keyframes.jpg (repo root); intermediates in ../build/
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 1080, 1920
FPS = 24
SHOT = 8.0          # seconds per shot
XFADE = 0.6         # crossfade between shots
N_SHOTS = 8
DURATION = N_SHOTS * SHOT - (N_SHOTS - 1) * XFADE   # 59.8 s

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "build")
SCENES = os.path.join(BUILD, "scenes")
SHOTS = os.path.join(BUILD, "shots")


# ---------------------------------------------------------------- helpers

def vgrad(top, mid, horizon):
    """Vertical sky gradient: top -> mid -> bright horizon band low down."""
    t = np.linspace(0, 1, H)[:, None, None]
    top = np.array(top, dtype=float)
    mid = np.array(mid, dtype=float)
    hor = np.array(horizon, dtype=float)
    # top half blends top->mid, lower half mid->horizon, horizon glow near 62%
    upper = top + (mid - top) * np.clip(t * 1.6, 0, 1)
    lower = mid + (hor - mid) * np.clip((t - 0.45) * 2.2, 0, 1)
    # smooth crossfade between the two halves (no hard seam at mid-frame)
    s = np.clip((t - 0.48) / 0.20, 0, 1)
    wgt = s * s * (3 - 2 * s)
    arr = upper * (1 - wgt) + lower * wgt
    return Image.fromarray(arr.astype(np.uint8).repeat(W, axis=1))


def screen(a, b):
    return ImageChops.screen(a.convert("RGB"), b.convert("RGB"))


def nebula(seed, colors, strength=0.85):
    """Soft coloured cloud layer: low-res noise, upscaled and blurred."""
    rng = np.random.RandomState(seed)
    small = rng.rand(64, 36, 1).astype(np.float32)
    img = Image.fromarray((small[:, :, 0] * 255).astype(np.uint8), "L")
    img = img.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(46))
    arr = np.asarray(img, dtype=float) / 255.0
    out = np.zeros((H, W, 3), dtype=float)
    for i, c in enumerate(colors):
        band = np.clip(arr * 1.6 - 0.35 - 0.18 * i, 0, 1)
        out += band[:, :, None] * np.array(c, dtype=float)
    out = np.clip(out * strength, 0, 255)
    return Image.fromarray(out.astype(np.uint8))


def add_stars(img, seed, n=520, ymax=1500):
    rng = np.random.RandomState(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = rng.randint(0, W - 1)
        y = rng.randint(0, ymax)
        b = rng.uniform(90, 255)
        r = rng.choice([1, 1, 1, 2])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(int(b), int(b), 255, 255))
    for _ in range(14):  # bright stars with a sparkle cross
        x = rng.randint(60, W - 60)
        y = rng.randint(60, ymax)
        L = rng.randint(10, 26)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255, 220), width=2)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255, 220), width=2)
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(255, 255, 255, 255))
    return img


def ridge(img, y, color=(10, 6, 20), jag=90):
    """Dark hill ridge across the lower frame, soft edge."""
    rng = np.random.RandomState(7)
    pts = [(0, H), (0, y + rng.randint(-jag, jag))]
    x = 0
    while x < W:
        x += rng.randint(90, 220)
        pts.append((min(x, W), y + rng.randint(-jag, jag)))
    pts += [(W, H)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(6))
    layer = Image.new("RGB", (W, H), color)
    img.paste(layer, (0, 0), mask)
    return img


def traveller(img, cx, base, h, rim=(255, 190, 120), staff=False, orb=False):
    """Hooded traveller silhouette, dark with a lit rim on one side."""
    sil = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(sil)
    sh_y = base - 0.78 * h          # shoulders
    hd_y = base - 0.92 * h          # hood centre
    # cloak: shoulders flare to a wide hem
    d.polygon([(cx - 0.17 * h, sh_y), (cx + 0.17 * h, sh_y),
               (cx + 0.30 * h, base), (cx - 0.30 * h, base)], fill=255)
    # shoulders
    d.ellipse([cx - 0.19 * h, sh_y - 0.10 * h, cx + 0.19 * h, sh_y + 0.10 * h], fill=255)
    # hood
    d.ellipse([cx - 0.15 * h, hd_y - 0.15 * h, cx + 0.15 * h, hd_y + 0.15 * h], fill=255)
    d.polygon([(cx - 0.15 * h, hd_y), (cx + 0.15 * h, hd_y),
               (cx + 0.05 * h, hd_y + 0.16 * h), (cx - 0.05 * h, hd_y + 0.16 * h)], fill=255)
    # face shadow: a darker pocket inside the hood
    face = Image.new("L", (W, H), 0)
    ImageDraw.Draw(face).ellipse(
        [cx - 0.075 * h, hd_y - 0.06 * h, cx + 0.075 * h, hd_y + 0.09 * h], fill=255)
    # rim light: shift the silhouette a few px toward the light, then cover
    rim_layer = Image.new("RGB", (W, H), rim)
    shifted = sil.transform((W, H), Image.AFFINE, (1, 0, -4, 0, 1, -2))
    img.paste(rim_layer, (0, 0), shifted)
    dark = Image.new("RGB", (W, H), (10, 7, 18))
    img.paste(dark, (0, 0), sil)
    img.paste(Image.new("RGB", (W, H), (2, 2, 6)), (0, 0), face)
    if staff:  # a tall staff in the traveller's right hand
        d2 = ImageDraw.Draw(img)
        x0, y0 = cx + 0.24 * h, base - 0.05 * h
        x1, y1 = cx + 0.30 * h, base - 1.05 * h
        d2.line([x0, y0, x1, y1], fill=(16, 12, 26), width=10)
        d2.line([x0, y0, x1, y1], fill=rim, width=2)
        if orb:  # a bright star held on the staff — the ending image
            glow_circle(img, x1, y1, 95, (255, 220, 140), blur=34)
            d2.ellipse([x1 - 30, y1 - 30, x1 + 30, y1 + 30], fill=(255, 244, 200))
            d2.ellipse([x1 - 14, y1 - 14, x1 + 14, y1 + 14], fill=(255, 255, 255))
    return img


def glow_circle(img, cx, cy, r, color, blur=26):
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return screen(img, layer)


def sigil(img, cx, cy, r, color, glow=18):
    """Glowing double ring with tick marks and rune dashes."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for rr, wdt in ((r, 7), (int(r * 0.82), 4), (int(r * 0.55), 3)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=color + (255,), width=wdt)
    for k in range(24):
        a = 2 * math.pi * k / 24
        x0, y0 = cx + math.cos(a) * r * 0.86, cy + math.sin(a) * r * 0.86
        x1, y1 = cx + math.cos(a) * r * 0.97, cy + math.sin(a) * r * 0.97
        d.line([x0, y0, x1, y1], fill=color + (255,), width=4)
    for k in range(8):  # rune dashes on the inner ring
        a = 2 * math.pi * k / 8 + 0.4
        x0, y0 = cx + math.cos(a) * r * 0.60, cy + math.sin(a) * r * 0.60
        x1, y1 = cx + math.cos(a + 0.35) * r * 0.60, cy + math.sin(a + 0.35) * r * 0.60
        d.line([x0, y0, x1, y1], fill=color + (230,), width=6)
    # five-point star
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r * 0.48 if k % 2 == 0 else r * 0.20
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.line(pts + [pts[0]], fill=color + (255,), width=4)
    gl = layer.filter(ImageFilter.GaussianBlur(glow))
    img.paste(Image.alpha_composite(img.convert("RGBA"), gl).convert("RGB"), (0, 0))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))
    return img


def chrome_poly(img, pts, seed=3):
    """Polygon filled with a vertical metallic gradient and a bright edge."""
    rng = np.random.RandomState(seed)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    ys = np.linspace(0, 1, H)[:, None]
    grad = np.zeros((H, W, 3))
    stops = [(30, 32, 44), (210, 215, 230), (90, 95, 115), (235, 240, 250), (60, 64, 80)]
    for i, c in enumerate(stops):
        wgt = np.exp(-((ys - i / (len(stops) - 1)) ** 2) / 0.02)
        grad += wgt[:, :, None] * np.array(c)
    grad = np.clip(grad, 0, 255).astype(np.uint8)
    gimg = Image.fromarray(grad)
    img.paste(gimg, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.line(pts + [pts[0]], fill=(255, 255, 255), width=5)
    return img


def spire(img, x, base, hgt, wdt, c1, c2):
    pts = [(x - wdt, base), (x + wdt, base), (x, base - hgt)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    ys = np.linspace(0, 1, H)[:, None]
    grad = np.zeros((H, W, 3))
    for i, c in enumerate([c1, c2, (255, 255, 255), c2]):
        wgt = np.exp(-((ys - i / 3) ** 2) / 0.03)
        grad += wgt[:, :, None] * np.array(c)
    img.paste(Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8)), (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.line([(x - wdt, base), (x, base - hgt)], fill=(255, 255, 255), width=4)
    return img


def comet(img, x0, y0, x1, y1, color=(255, 230, 180)):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.line([x0, y0, x1, y1], fill=color + (255,), width=7)
    d.ellipse([x1 - 12, y1 - 12, x1 + 12, y1 + 12], fill=(255, 255, 255, 255))
    gl = layer.filter(ImageFilter.GaussianBlur(14))
    img.paste(Image.alpha_composite(img.convert("RGBA"), gl).convert("RGB"), (0, 0))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))
    return img


def vignette(img, strength=0.32):
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    r2 = np.clip(dx ** 2 + dy ** 2, 0, 2)
    factor = 1 - strength * np.clip(r2 - 0.55, 0, 1) ** 1.5
    arr = np.asarray(img, dtype=float) * factor[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- the 8 scenes

def scene0():
    """Opening: traveller on a ridge under a violet nebula, ringed planet."""
    img = vgrad((18, 8, 48), (72, 28, 110), (255, 150, 90))
    img = screen(img, nebula(11, [(150, 60, 200), (60, 120, 220), (255, 110, 140)]))
    img = glow_circle(img, 800, 420, 150, (255, 170, 120), blur=60)
    d = ImageDraw.Draw(img)  # ringed planet
    d.ellipse([700, 320, 900, 520], fill=(240, 200, 160))
    d.ellipse([660, 400, 940, 470], outline=(255, 220, 180), width=8)
    img = add_stars(img, 21, 620)
    img = ridge(img, 1420)
    img = traveller(img, 540, 1480, 460, rim=(255, 180, 120), staff=True)
    return vignette(img)


def scene1():
    """Chrome geometry: floating torus and pyramid in a pink sky."""
    img = vgrad((40, 10, 60), (150, 40, 110), (255, 120, 160))
    img = screen(img, nebula(22, [(220, 80, 160), (120, 60, 200)]))
    img = sigil(img, 540, 620, 330, (255, 150, 200), glow=26)
    img = add_stars(img, 32, 500)
    # torus: two concentric ellipses with a chrome band
    d = ImageDraw.Draw(img)
    d.ellipse([330, 420, 750, 820], outline=(225, 228, 240), width=46)
    d.ellipse([330, 420, 750, 820], outline=(255, 255, 255), width=6)
    d.ellipse([430, 520, 650, 720], outline=(40, 42, 60), width=30)
    img = chrome_poly(img, [(540, 950), (760, 1330), (320, 1330)], seed=5)
    img = glow_circle(img, 540, 1150, 120, (255, 140, 190), blur=40)
    img = ridge(img, 1560)
    img = traveller(img, 540, 1620, 300, rim=(255, 150, 200))
    return vignette(img)


def scene2():
    """Nebula tunnel: receding glowing rings, traveller walking in."""
    img = vgrad((6, 20, 40), (20, 80, 110), (80, 220, 200))
    img = screen(img, nebula(33, [(40, 180, 200), (120, 80, 220), (30, 220, 180)]))
    for k, rr in enumerate([560, 430, 320, 220, 140, 80]):
        col = (90, 230, 210) if k % 2 == 0 else (170, 120, 255)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([540 - rr, 800 - rr * 0.8, 540 + rr, 800 + rr * 0.8],
                  outline=col + (200,), width=10)
    img = glow_circle(img, 540, 800, 90, (140, 255, 230), blur=30)
    img = add_stars(img, 44, 700)
    img = ridge(img, 1500)
    img = traveller(img, 540, 1560, 380, rim=(140, 255, 230))
    return vignette(img)


def scene3():
    """The sigil gate: huge golden ring, traveller reaching up."""
    img = vgrad((30, 16, 8), (120, 70, 20), (255, 190, 80))
    img = screen(img, nebula(44, [(255, 170, 60), (200, 110, 40)]))
    img = glow_circle(img, 540, 700, 260, (255, 190, 90), blur=70)
    img = sigil(img, 540, 700, 380, (255, 205, 110), glow=30)
    img = add_stars(img, 55, 480)
    img = ridge(img, 1520)
    img = traveller(img, 540, 1580, 340, rim=(255, 210, 120), staff=True)
    return vignette(img)


def scene4():
    """Starfield: comets and a chrome orb, traveller on an asteroid."""
    img = vgrad((4, 6, 26), (16, 24, 70), (60, 90, 160))
    img = screen(img, nebula(66, [(70, 90, 220), (150, 70, 200)]))
    img = add_stars(img, 77, 1200, )
    img = comet(img, 120, 300, 420, 520)
    img = comet(img, 900, 180, 640, 420)
    img = comet(img, 200, 900, 480, 1080)
    img = glow_circle(img, 540, 640, 150, (160, 190, 255), blur=50)
    d = ImageDraw.Draw(img)
    d.ellipse([390, 490, 690, 790], fill=(200, 205, 220))
    d.ellipse([430, 520, 560, 640], fill=(245, 248, 255))
    d.ellipse([390, 490, 690, 790], outline=(255, 255, 255), width=5)
    img = ridge(img, 1560, color=(8, 8, 18))
    img = traveller(img, 540, 1620, 320, rim=(170, 200, 255))
    return vignette(img)


def scene5():
    """Crystal spires: magenta and cyan, traveller climbing light steps."""
    img = vgrad((30, 6, 50), (120, 20, 110), (60, 220, 220))
    img = screen(img, nebula(88, [(220, 60, 180), (60, 200, 220)]))
    img = add_stars(img, 99, 500)
    img = spire(img, 180, 1500, 900, 110, (200, 40, 160), (80, 220, 230))
    img = spire(img, 900, 1500, 1050, 130, (220, 60, 180), (70, 200, 230))
    img = spire(img, 540, 1500, 620, 90, (160, 50, 200), (90, 220, 220))
    for k in range(5):  # glowing light steps rising to the right
        y = 1380 - k * 90
        x0, x1 = 300 + k * 90, 480 + k * 90
        d = ImageDraw.Draw(img)
        d.rectangle([x0, y, x1, y + 14], fill=(180, 255, 245))
    img = glow_circle(img, 540, 1000, 130, (120, 240, 230), blur=44)
    img = ridge(img, 1500)
    img = traveller(img, 470, 1400, 300, rim=(140, 240, 240))
    return vignette(img)


def scene6():
    """The convergence: sigils spiral into a bright portal."""
    img = vgrad((20, 8, 44), (90, 40, 120), (255, 170, 60))
    img = screen(img, nebula(111, [(180, 90, 240), (255, 160, 80)]))
    img = add_stars(img, 122, 600)
    for k in range(9):  # spiral of small sigils into the portal
        a = k * 0.85
        r = 420 - k * 42
        cx, cy = 540 + math.cos(a) * r, 760 + math.sin(a) * r * 0.8
        img = sigil(img, int(cx), int(cy), max(26, 60 - k * 4),
                    (255, 190, 120), glow=8)
    img = glow_circle(img, 540, 760, 130, (255, 230, 170), blur=36)
    d = ImageDraw.Draw(img)
    d.ellipse([470, 690, 610, 830], fill=(255, 245, 220))
    img = ridge(img, 1520)
    img = traveller(img, 540, 1580, 360, rim=(255, 200, 130), staff=True)
    return vignette(img)


def scene7():
    """Return: golden dawn, traveller holding a glowing star — remembered."""
    img = vgrad((40, 20, 60), (140, 70, 90), (255, 210, 120))
    img = screen(img, nebula(133, [(255, 180, 100), (220, 120, 180)]))
    img = glow_circle(img, 540, 900, 320, (255, 200, 120), blur=80)
    img = add_stars(img, 144, 500)
    d = ImageDraw.Draw(img)
    d.ellipse([430, 240, 650, 460], fill=(255, 225, 170))
    d.ellipse([430, 240, 650, 460], outline=(255, 240, 200), width=6)
    img = ridge(img, 1420)
    img = traveller(img, 540, 1480, 460, rim=(255, 210, 130), staff=True, orb=True)
    return vignette(img)


SCENES_FN = [scene0, scene1, scene2, scene3, scene4, scene5, scene6, scene7]


# ---------------------------------------------------------------- audio

def synth_audio(path, duration):
    """Original synth-pad soundtrack: four slow chords, a pentatonic shimmer
    and a sub bass, all sine/triangle synthesis, no samples."""
    sr = 44100
    n = int(sr * duration)
    t = np.arange(n) / sr
    # chords: Am9, Fmaj7, Cmaj7, G6 — one per quarter of the video
    chords = [
        [110.00, 196.00, 246.94, 261.63, 329.63],
        [87.31, 220.00, 261.63, 329.63],
        [130.81, 164.81, 196.00, 246.94],
        [98.00, 246.94, 293.66, 329.63],
    ]
    mix = np.zeros(n)
    seg = duration / 4
    for ci, freqs in enumerate(chords):
        start = int(ci * seg * sr)
        end = int(min((ci + 1) * seg + 2.0, duration) * sr)
        tt = np.arange(end - start) / sr
        env = np.minimum(1, tt / 3.0) * np.minimum(1, (end - start) / sr - tt / 1.0)
        env = np.clip(env, 0, 1) ** 1.5
        for f in freqs:
            for det in (-1.003, 1.0, 1.004):
                mix[start:end] += 0.05 * env * np.sin(2 * np.pi * f * det * tt)
                mix[start:end] += 0.02 * env * np.sin(2 * np.pi * f * det * 2 * tt)
    # pentatonic shimmer, one soft pluck every 1.5 s
    rng = np.random.RandomState(2026)
    pent = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    for k in range(int(duration / 1.5)):
        f = pent[rng.randint(len(pent))]
        s0 = int(k * 1.5 * sr)
        L = int(1.8 * sr)
        if s0 + L > n:
            break
        tt = np.arange(L) / sr
        pluck = np.exp(-tt * 2.2) * np.sin(2 * np.pi * f * tt)
        mix[s0:s0 + L] += 0.10 * pluck
    # sub bass on each chord root
    for ci, f in enumerate([55.00, 43.65, 65.41, 49.00]):
        s0 = int(ci * seg * sr)
        e0 = int(min((ci + 1) * seg, duration) * sr)
        tt = np.arange(e0 - s0) / sr
        env = np.minimum(1, tt / 2.0)
        mix[s0:e0] += 0.12 * env * np.sin(2 * np.pi * f * tt)
    # fade in/out and normalise
    fade = np.minimum(1, np.arange(n) / sr / 1.0)
    fade *= np.minimum(1, (n - np.arange(n)) / sr / 1.5)
    mix *= fade
    mix /= np.max(np.abs(mix)) + 1e-9
    mix *= 0.85
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- assembly

def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd))
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        sys.exit(1)
    return r


def assemble_video():
    os.makedirs(SCENES, exist_ok=True)
    os.makedirs(SHOTS, exist_ok=True)
    for i, fn in enumerate(SCENES_FN):
        p = os.path.join(SCENES, f"scene-{i}.png")
        fn().save(p)
        print("scene", i, "->", p)
    # one 8 s clip per scene, slow zoom (in on even shots, out on odd)
    clips = []
    for i in range(N_SHOTS):
        src = os.path.join(SCENES, f"scene-{i}.png")
        out = os.path.join(SHOTS, f"shot-{i}.mp4")
        if i % 2 == 0:
            z = "1+0.08*on/191"
        else:
            z = "1.08-0.08*on/191"
        vf = (f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f":d=192:s=1080x1920:fps=24")
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", src,
             "-vf", vf, "-t", "8", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-r", "24", out])
        clips.append(out)
        print("shot", i, "->", out)
    # crossfade chain
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    filt = []
    prev = "0"
    off = SHOT - XFADE
    for i in range(1, N_SHOTS):
        out_lbl = f"x{i}"
        filt.append(f"[{prev}][{i}]xfade=transition=fade:duration={XFADE}"
                    f":offset={off:.1f}[{out_lbl}]")
        prev = out_lbl
        off += SHOT - XFADE
    filt.append(f"[{prev}]format=yuv420p[v]")
    silent = os.path.join(BUILD, "silent.mp4")
    run(["ffmpeg", "-v", "error", "-y"] + inputs +
        ["-filter_complex", ";".join(filt), "-map", "[v]", "-c:v", "libx264",
         "-crf", "19", "-preset", "medium", "-r", "24", silent])
    print("silent video ->", silent)
    # soundtrack, then mux
    audio = os.path.join(BUILD, "audio.wav")
    synth_audio(audio, DURATION)
    video = os.path.join(HERE, "video.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", audio,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", video])
    print("video ->", video)
    return video


def make_keyframes():
    """The kit's exact commands, run in the repo root."""
    here = HERE
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", "video.mp4"], cwd=here)
    d = float(r.stdout.strip())
    for i in range(8):
        t = (i + 0.5) * d / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", "video.mp4",
             "-frames:v", "1", "-vf",
             "scale=248:441:force_original_aspect_ratio=decrease,"
             "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             f"still-{i}.png"], cwd=here)
    run(["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png",
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
         "-q:v", "3", "keyframes.jpg"], cwd=here)
    for i in range(8):
        os.remove(os.path.join(here, f"still-{i}.png"))
    print("keyframes.jpg, duration", d)
    return d


def verify():
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration,size", "-show_entries", "stream=codec_type,codec_name,width,height",
             "-of", "default=noprint_wrappers=1", "video.mp4"], cwd=HERE)
    print(r.stdout)
    kf = os.path.join(HERE, "keyframes.jpg")
    im = Image.open(kf)
    print("keyframes:", im.size, os.path.getsize(kf), "bytes")
    assert im.size == (1004, 886), im.size
    assert os.path.getsize(kf) <= 1048576
    assert os.path.getsize(os.path.join(HERE, "video.mp4")) <= 100 * 1024 * 1024


if __name__ == "__main__":
    assemble_video()
    make_keyframes()
    verify()
    print("DONE")
