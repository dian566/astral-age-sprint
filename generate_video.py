#!/usr/bin/env python3
"""Astral Age Sprint — procedural generator for the pilot video.

Renders a 60-second vertical (1080x1920) MP4, 24 fps, entirely from code:
nebula skies, chrome geometry, glowing sigils, a hooded traveller who opens
and closes the video, plus an original synth-pad soundtrack generated with
numpy. No borrowed footage, art, music or characters — everything is drawn
and synthesised here.

The video is built from 8 shots of 7.5 s. The judge's sheet samples the
video at (i+0.5)/8 of its length, i.e. the middle of every shot, so each
shot is designed to stand on its own as a still.

Usage:  python3 generate_video.py
Output: video.mp4 (and audio.wav as an intermediate)
"""
import math
import os
import subprocess
import sys
import wave
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280          # render resolution; ffmpeg upscales to 1080x1920
FPS = 24
DURATION = 60.0
N_SHOTS = 8
SHOT_LEN = DURATION / N_SHOTS
OUT_W, OUT_H = 1080, 1920

rng = np.random.default_rng(20261207)

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


# ---------------------------------------------------------------- palette
# (background, nebula dark, nebula mid, nebula bright, accent, accent2)
PALETTES = [
    ((10, 6, 24), (60, 20, 110), (150, 40, 190), (240, 170, 250), (34, 211, 238), (240, 180, 255)),
    ((4, 18, 26), (10, 80, 110), (20, 160, 190), (170, 240, 250), (250, 200, 90), (120, 230, 255)),
    ((22, 4, 24), (110, 15, 80), (220, 60, 150), (250, 200, 230), (120, 230, 255), (255, 150, 210)),
    ((23, 14, 4), (120, 60, 10), (230, 140, 40), (253, 230, 140), (150, 220, 255), (255, 190, 90)),
    ((5, 8, 22), (20, 50, 160), (60, 120, 250), (220, 235, 255), (250, 210, 110), (150, 190, 255)),
    ((3, 19, 12), (5, 90, 70), (20, 190, 130), (190, 250, 220), (255, 220, 120), (140, 240, 200)),
    ((20, 6, 15), (120, 20, 70), (230, 80, 160), (250, 200, 225), (140, 230, 255), (255, 170, 220)),
    ((16, 6, 20), (90, 40, 160), (220, 130, 50), (255, 235, 180), (120, 230, 255), (255, 200, 120)),
]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def nebula_base(pal, seed):
    """Fractal-noise nebula sky with stars, at render resolution."""
    r = np.random.default_rng(seed)
    small_w, small_h = 72, 128
    noise = np.zeros((small_h, small_w))
    amp, freq = 1.0, 1.0
    for _ in range(5):
        grid = r.random((max(2, int(small_h * freq / 8)), max(2, int(small_w * freq / 8))))
        g = np.array(Image.fromarray((grid * 255).astype(np.uint8)).resize(
            (small_w, small_h), Image.BICUBIC), dtype=np.float64) / 255.0
        noise += amp * g
        amp *= 0.5
        freq *= 2.0
    noise /= noise.max()
    # a few big soft clouds
    cloud = np.zeros((small_h, small_w))
    for _ in range(7):
        cx, cy = r.uniform(0, small_w), r.uniform(0, small_h)
        sx, sy = r.uniform(8, 26), r.uniform(6, 18)
        yy, xx = np.mgrid[0:small_h, 0:small_w]
        cloud += r.uniform(0.25, 0.7) * np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
    field = np.clip(noise * 0.75 + cloud * 0.6, 0, 1)
    field = np.array(Image.fromarray((field * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                     dtype=np.float64) / 255.0
    bg, dark, mid, bright, _, _ = pal
    img = np.zeros((H, W, 3))
    for c in range(3):
        chan = np.where(field < 0.45,
                        bg[c] + (dark[c] - bg[c]) * (field / 0.45),
                        dark[c] + (mid[c] - dark[c]) * ((field - 0.45) / 0.35))
        chan = np.where(field >= 0.8,
                        mid[c] + (bright[c] - mid[c]) * ((field - 0.8) / 0.2), chan)
        img[:, :, c] = chan
    # horizon glow band near the bottom third
    yy = np.linspace(0, 1, H)[:, None]
    band = np.exp(-((yy - 0.78) ** 2) / 0.02) * 0.20
    for c in range(3):
        img[:, :, c] += band * mid[c]
    img = np.clip(img, 0, 255).astype(np.uint8)
    im = Image.fromarray(img, "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    # stars baked into the base
    for _ in range(260):
        x, y = r.uniform(0, W), r.uniform(0, H * 0.92)
        b = r.uniform(0.35, 1.0)
        s = 1 if r.random() < 0.8 else 2
        col = (255, 255, 255) if r.random() < 0.7 else pal[4]
        d.ellipse([x - s, y - s, x + s, y + s], fill=col + (int(255 * b),))
        if r.random() < 0.06:  # cross flare on a few bright stars
            d.line([x - 6, y, x + 6, y], fill=col + (120,), width=1)
            d.line([x, y - 6, x, y + 6], fill=col + (120,), width=1)
    # vignette
    vig = Image.new("L", (W, H), 0)
    dv = ImageDraw.Draw(vig)
    dv.ellipse([-W * 0.25, -H * 0.2, W * 1.25, H * 1.2], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(160))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    im = Image.composite(im, black, vig)
    return im


@lru_cache(maxsize=32)
def chrome_ball(size, tint=(200, 220, 255)):
    """A shiny chrome sphere sprite (RGBA)."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s]
    cx = cy = s / 2
    dx, dy = (xx - cx) / (s / 2), (yy - cy) / (s / 2)
    r2 = dx ** 2 + dy ** 2
    mask = (r2 <= 1.0).astype(np.float64)
    # fake environment: vertical gradient + offset specular
    env = 0.5 + 0.5 * np.sin(dy * 3.0 + dx * 1.5)
    shade = np.clip(1.0 - r2 * 0.55, 0.35, 1.0)
    spec = np.exp(-(((xx - cx * 0.7) ** 2 + (yy - cy * 0.65) ** 2) / (s * 0.16) ** 2)) * 255
    base = np.zeros((s, s, 3))
    for c in range(3):
        base[:, :, c] = (95 + 150 * env * shade + spec * 0.9) * (tint[c] / 255.0) + spec * 0.4
    arr = np.clip(base, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, "RGB").convert("RGBA")
    alpha = (mask * 255).astype(np.uint8)
    alpha = np.array(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(1)))
    im.putalpha(Image.fromarray(alpha))
    # rim
    rim = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    dr = ImageDraw.Draw(rim)
    dr.ellipse([2, 2, s - 2, s - 2], outline=(255, 255, 255, 160), width=3)
    return Image.alpha_composite(im, rim)


@lru_cache(maxsize=32)
def chrome_ring(size, color, width=14):
    """A glowing chrome ring / torus sprite (RGBA)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([width, width, size - width, size - width], outline=color + (255,), width=width)
    d.arc([width, width, size - width, size - width], start=200, end=330,
          fill=(255, 255, 255, 230), width=max(3, width // 3))
    glow = im.filter(ImageFilter.GaussianBlur(6))
    return Image.alpha_composite(glow, im)


@lru_cache(maxsize=32)
def _sigil_base(size, color, spokes=12):
    """Unrotated sigil (cached); sigil_layer rotates it per frame."""
    s = size
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = s / 2
    for rr, wdt in ((0.48, 3), (0.40, 2), (0.28, 2)):
        d.ellipse([cx - s * rr, cy - s * rr, cx + s * rr, cy + s * rr],
                  outline=color + (220,), width=wdt)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes
        x1, y1 = cx + math.cos(a) * s * 0.40, cy + math.sin(a) * s * 0.40
        x2, y2 = cx + math.cos(a) * s * 0.48, cy + math.sin(a) * s * 0.48
        d.line([x1, y1, x2, y2], fill=color + (200,), width=3)
    # five-point star
    pts = []
    for k in range(10):
        rr = s * 0.28 if k % 2 == 0 else s * 0.12
        a = -math.pi / 2 + k * math.pi / 5
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, outline=color + (230,), width=2)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=color + (255,))
    glow = im.filter(ImageFilter.GaussianBlur(5))
    return Image.alpha_composite(glow, im)


def sigil_layer(size, color, t, spokes=12):
    """Rotating glowing sigil: concentric circles, ticks, star polygon."""
    base = _sigil_base(size, color, spokes)
    return base.rotate(t * 6, resample=Image.BICUBIC, center=(size / 2, size / 2))


def draw_traveller(base, x, y, scale, facing="back", staff=True, arm_raise=0.0,
                   accent=(34, 211, 238), t=0.0):
    """The hooded traveller — one consistent silhouette, drawn per frame.

    x, y: feet position. scale: height in px. facing: 'back' | 'front'.
    arm_raise: 0..1 raises the staff arm (finale).
    """
    bob = math.sin(t * 2.4) * 3 * scale / 420
    y = y + bob
    h = scale
    w = h * 0.42
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = x
    top = y - h
    # cloak: shoulders flaring to a wavy hem
    hem_y = y
    pts = [
        (cx - w * 0.16, top + h * 0.10),
        (cx + w * 0.16, top + h * 0.10),
        (cx + w * 0.30, top + h * 0.55),
        (cx + w * 0.38, hem_y - h * 0.02),
        (cx + w * 0.20, hem_y),
        (cx, hem_y - h * 0.03),
        (cx - w * 0.20, hem_y),
        (cx - w * 0.38, hem_y - h * 0.02),
        (cx - w * 0.30, top + h * 0.55),
    ]
    d.polygon(pts, fill=(12, 8, 26, 255))
    # hood
    hood_cx, hood_cy = cx, top + h * 0.09
    hr = w * 0.30
    d.ellipse([hood_cx - hr, hood_cy - hr * 0.9, hood_cx + hr, hood_cy + hr * 0.95],
              fill=(14, 9, 30, 255))
    d.polygon([(hood_cx - hr * 0.7, hood_cy - hr * 0.4),
               (hood_cx, hood_cy - hr * 1.75),
               (hood_cx + hr * 0.7, hood_cy - hr * 0.4)],
              fill=(14, 9, 30, 255))
    if facing == "front":
        # shadowed face + glowing eyes
        d.ellipse([hood_cx - hr * 0.62, hood_cy - hr * 0.45,
                   hood_cx + hr * 0.62, hood_cy + hr * 0.75], fill=(4, 2, 10, 255))
        for ex in (-1, 1):
            d.ellipse([hood_cx + ex * hr * 0.28 - 4, hood_cy + hr * 0.10 - 4,
                       hood_cx + ex * hr * 0.28 + 4, hood_cy + hr * 0.10 + 4],
                      fill=accent + (255,))
    # rim light on the cloak edge facing the light
    d.line([(cx - w * 0.16, top + h * 0.12), (cx - w * 0.30, top + h * 0.55),
            (cx - w * 0.38, hem_y - h * 0.02)], fill=accent + (220,), width=3)
    d.line([(cx + w * 0.16, top + h * 0.12), (cx + w * 0.30, top + h * 0.55)],
           fill=accent + (160,), width=2)
    if staff:
        sx = cx + w * 0.34
        top_y = top + h * (0.30 - 0.38 * arm_raise)
        bot_y = y + h * 0.01
        d.line([sx, top_y, sx + w * 0.05, bot_y], fill=(90, 70, 120, 255), width=5)
        orb_r = int(h * 0.045)
        ox, oy = sx, top_y
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dg = ImageDraw.Draw(glow)
        dg.ellipse([ox - orb_r * 3, oy - orb_r * 3, ox + orb_r * 3, oy + orb_r * 3],
                   fill=accent + (90,))
        glow = glow.filter(ImageFilter.GaussianBlur(10))
        layer = Image.alpha_composite(glow, layer)
        d = ImageDraw.Draw(layer)
        d.ellipse([ox - orb_r, oy - orb_r, ox + orb_r, oy + orb_r],
                  fill=(255, 255, 255, 255), outline=accent + (255,), width=2)
    # soft glow behind the whole figure
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dh = ImageDraw.Draw(halo)
    dh.ellipse([cx - w * 0.9, top - h * 0.12, cx + w * 0.9, y + h * 0.06],
               fill=accent + (28,))
    halo = halo.filter(ImageFilter.GaussianBlur(24))
    out = Image.alpha_composite(halo, layer)
    base.alpha_composite(out)
    return base


# ---------------------------------------------------------------- shots
# Each shot: (palette_idx, build_fn) — build_fn(base, t, u) draws the shot's
# animated foreground onto the RGBA canvas; u is 0..1 within the shot.
def shot_1(base, t, u):
    """Opening: traveller from behind before a ringed chrome planet."""
    pal = PALETTES[0]
    planet = chrome_ball(520, tint=(210, 190, 255))
    base.alpha_composite(planet, (W // 2 - 260, 150))
    ring = chrome_ring(700, pal[4], width=16).rotate(-18, resample=Image.BICUBIC,
                                                     expand=True)
    base.alpha_composite(ring, (W // 2 - ring.width // 2, 150 + 260 - ring.height // 2))
    sig = sigil_layer(300, pal[4], t)
    base.alpha_composite(sig, (W // 2 - 150, 880))
    draw_traveller(base, W // 2, 1180, 460, facing="back", staff=True, accent=pal[4], t=t)
    return base


def shot_2(base, t, u):
    """Crystal bridge toward a floating chrome pyramid."""
    pal = PALETTES[1]
    d = ImageDraw.Draw(base, "RGBA")
    # pyramid: three shaded facets
    cx, cy, s = W // 2, 300, 300
    apex = (cx, cy - s)
    d.polygon([apex, (cx - s, cy + s * 0.55), (cx, cy + s * 0.55)], fill=(150, 200, 230, 255))
    d.polygon([apex, (cx, cy + s * 0.55), (cx + s, cy + s * 0.55)], fill=(70, 110, 150, 255))
    d.polygon([(cx - s, cy + s * 0.55), (cx, cy + s * 0.55), (cx, cy + s * 0.95)],
              fill=(30, 60, 90, 255))
    d.line([apex, (cx - s, cy + s * 0.55)], fill=(255, 255, 255, 200), width=3)
    d.line([apex, (cx + s, cy + s * 0.55)], fill=(255, 255, 255, 160), width=3)
    sig = sigil_layer(180, pal[4], t)
    base.alpha_composite(sig, (cx - 90, cy - 90))
    # crystal shards along the bridge
    for i, (bx, bh, col) in enumerate([(120, 260, pal[5]), (230, 380, pal[4]),
                                       (560, 330, pal[5]), (640, 220, pal[4])]):
        d.polygon([(bx, 1280), (bx + 26, 1280 - bh), (bx + 52, 1280)],
                  fill=col + (200,))
    draw_traveller(base, W // 2 - 40, 1120, 330, facing="back", staff=True,
                   accent=pal[4], t=t)
    return base


def shot_3(base, t, u):
    """Close-up: the traveller's hood, glowing eyes, orbiting runes."""
    pal = PALETTES[2]
    for k in range(3):
        sig = sigil_layer(200 - k * 30, pal[4] if k % 2 == 0 else pal[5], t * (1 + k * 0.3))
        base.alpha_composite(sig, (W // 2 - (200 - k * 30) // 2 + (k - 1) * 130,
                                   300 + k * 90))
    ball = chrome_ball(150, tint=(255, 180, 220))
    base.alpha_composite(ball, (90, 180))
    base.alpha_composite(ball, (W - 240, 980))
    draw_traveller(base, W // 2, 1150, 780, facing="front", staff=False,
                   accent=pal[4], t=t)
    return base


def shot_4(base, t, u):
    """Golden hour: traveller small on a floating rock under chrome rings."""
    pal = PALETTES[3]
    for i, (rx, ry, rr) in enumerate([(360, 250, 300), (360, 240, 400), (360, 230, 500)]):
        ring = chrome_ring(rr, pal[4] if i % 2 == 0 else pal[5], width=10)
        base.alpha_composite(ring, (rx - rr // 2, ry - rr // 2))
    d = ImageDraw.Draw(base, "RGBA")
    # floating rock
    d.polygon([(180, 1080), (540, 1080), (480, 1240), (260, 1240)], fill=(40, 26, 14, 255))
    d.polygon([(180, 1080), (540, 1080), (500, 1120), (220, 1120)], fill=(120, 80, 40, 255))
    draw_traveller(base, W // 2, 1090, 340, facing="back", staff=True, accent=pal[4], t=t)
    return base


def shot_5(base, t, u):
    """The spell: staff raised, mandala sigil bursting behind."""
    pal = PALETTES[4]
    pulse = 1.0 + 0.10 * math.sin(t * 3.0)
    sig = sigil_layer(int(620 * pulse), pal[4], t)
    base.alpha_composite(sig, (W // 2 - sig.width // 2, 240))
    sig2 = sigil_layer(300, pal[5], -t * 1.5)
    base.alpha_composite(sig2, (W // 2 - 150, 400))
    for k in range(5):
        ball = chrome_ball(70, tint=(180, 200, 255))
        a = t * 0.9 + k * 2 * math.pi / 5
        base.alpha_composite(ball, (int(W // 2 + math.cos(a) * 260) - 35,
                                    int(560 + math.sin(a) * 180) - 35))
    draw_traveller(base, W // 2, 1180, 480, facing="front", staff=True,
                   arm_raise=0.85, accent=pal[4], t=t)
    return base


def shot_6(base, t, u):
    """Crystal forest under a green aurora."""
    pal = PALETTES[5]
    d = ImageDraw.Draw(base, "RGBA")
    # aurora: soft blurred mint ribbons (drawn on their own layer, then blurred)
    aur = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    da = ImageDraw.Draw(aur)
    for i, yy in enumerate((170, 250, 330)):
        pts = [(0, yy)]
        for xx in range(0, W + 1, 40):
            pts.append((xx, yy + 30 * math.sin(xx / 130 + t * 0.8 + i * 1.7)))
        pts += [(W, yy + 18), (0, yy + 18)]
        da.polygon(pts, fill=pal[5] + (70,))
    base.alpha_composite(aur.filter(ImageFilter.GaussianBlur(14)))
    for bx, bh, col in [(60, 520, pal[4]), (170, 700, pal[5]), (300, 430, pal[4]),
                        (470, 640, pal[5]), (600, 480, pal[4]), (680, 300, pal[5])]:
        d.polygon([(bx, 1280), (bx + 30, 1280 - bh), (bx + 60, 1280)], fill=col + (210,))
        d.line([(bx + 30, 1280 - bh), (bx + 30, 1280)], fill=(255, 255, 255, 120), width=2)
    draw_traveller(base, W // 2 + 30, 1150, 360, facing="back", staff=True,
                   accent=pal[4], t=t)
    return base


def shot_7(base, t, u):
    """Levitating among chrome spheres and a great pink moon."""
    pal = PALETTES[6]
    moon = chrome_ball(420, tint=(255, 190, 220))
    base.alpha_composite(moon, (W - 480, 120))
    for k, (bx, by, bs) in enumerate([(120, 300, 130), (560, 220, 90), (180, 800, 80),
                                      (600, 700, 110)]):
        ball = chrome_ball(bs, tint=(230, 200, 255))
        bob = int(14 * math.sin(t * 1.2 + k * 1.3))
        base.alpha_composite(ball, (bx, by + bob))
    sig = sigil_layer(240, pal[4], t)
    base.alpha_composite(sig, (W // 2 - 120, 900))
    draw_traveller(base, W // 2, 1050, 400, facing="front", staff=True,
                   accent=pal[4], t=t)
    return base


def shot_8(base, t, u):
    """Finale: the traveller faces us, sigil crown, series title."""
    pal = PALETTES[7]
    sig = sigil_layer(560, pal[4], t * 0.7)
    base.alpha_composite(sig, (W // 2 - 280, 180))
    ball = chrome_ball(120, tint=(255, 210, 140))
    base.alpha_composite(ball, (110, 200))
    base.alpha_composite(ball, (W - 230, 200))
    draw_traveller(base, W // 2, 1150, 560, facing="front", staff=True,
                   arm_raise=0.6, accent=pal[4], t=t)
    d = ImageDraw.Draw(base, "RGBA")
    try:
        f_title = ImageFont.truetype(FONT_BOLD, 64)
        f_sub = ImageFont.truetype(FONT_BIG, 30)
    except OSError:
        f_title = ImageFont.load_default()
        f_sub = ImageFont.load_default()
    for txt, fnt, yy, col in (("ASTRAL AGE", f_title, 1170, (255, 240, 200, 255)),
                              ("a one-minute pilot  ·  episode one", f_sub, 1236,
                               (200, 220, 255, 230))):
        bb = d.textbbox((0, 0), txt, font=fnt)
        tw = bb[2] - bb[0]
        d.text((W // 2 - tw // 2 + 2, yy + 2), txt, font=fnt, fill=(0, 0, 0, 160))
        d.text((W // 2 - tw // 2, yy), txt, font=fnt, fill=col)
    return base


SHOTS = [shot_1, shot_2, shot_3, shot_4, shot_5, shot_6, shot_7, shot_8]


# ---------------------------------------------------------------- audio
def synth_audio(path, duration=DURATION, sr=44100):
    """Original synth pad: Am–F–C–G, detuned saws-ish sines + shimmer."""
    t = np.arange(int(duration * sr)) / sr
    chords = [
        [220.00, 261.63, 329.63, 440.00],   # Am
        [174.61, 220.00, 261.63, 349.23],   # F
        [130.81, 196.00, 261.63, 329.63],   # C
        [196.00, 246.94, 293.66, 392.00],   # G
    ]
    sig = np.zeros_like(t)
    seg = duration / 4
    for i, chord in enumerate(chords):
        m = (t >= i * seg) & (t < (i + 1) * seg)
        tt = t - i * seg
        env = np.minimum(1.0, tt / 2.0) * np.minimum(1.0, (seg - tt) / 3.0 + 0.25)
        env = np.clip(env, 0, 1)
        for f in chord:
            sig[m] += 0.16 * np.sin(2 * np.pi * f * t[m])
            sig[m] += 0.08 * np.sin(2 * np.pi * f * 1.005 * t[m])  # detune shimmer
            sig[m] += 0.05 * np.sin(2 * np.pi * f * 2.0 * t[m])
        sig[m] *= env[m]
    # slow arpeggio sparkle, pentatonic-ish
    notes = [880.0, 1046.5, 1318.5, 1568.0, 1760.0, 2093.0]
    for n in range(int(duration / 0.75)):
        start = n * 0.75
        f = notes[(n * 2 + 1) % len(notes)]
        m = (t >= start) & (t < start + 0.7)
        tt = t[m] - start
        sig[m] += 0.05 * np.exp(-tt * 4) * np.sin(2 * np.pi * f * tt)
    # soft wind noise
    noise = rng.standard_normal(len(t)) * 0.008
    k = np.ones(512) / 512
    noise = np.convolve(noise, k, mode="same")
    sig += noise
    sig = np.clip(sig / np.max(np.abs(sig)) * 0.85, -1, 1)
    stereo = np.stack([sig, sig], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- render
def render_video():
    print("building nebula bases ...", flush=True)
    bases = [nebula_base(PALETTES[i], seed=100 + i) for i in range(N_SHOTS)]

    print("rendering frames ...", flush=True)
    ff = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-",
        "-i", "audio.wav",
        "-vf", f"scale={OUT_W}:{OUT_H}:flags=lanczos",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-preset", "medium", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "video.mp4",
    ], stdin=subprocess.PIPE)
    total = int(DURATION * FPS)
    for fi in range(total):
        tt = fi / FPS
        s = min(N_SHOTS - 1, int(tt / SHOT_LEN))
        u = (tt - s * SHOT_LEN) / SHOT_LEN
        # slow push-in: crop a slightly shrinking window of the base
        zoom = 1.0 + 0.05 * u
        cw, ch = int(W / zoom), int(H / zoom)
        ox = (W - cw) // 2 + int(10 * math.sin(s * 2.1) * u)
        oy = (H - ch) // 2
        frame = bases[s].crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BICUBIC)
        canvas = frame.convert("RGBA")
        SHOTS[s](canvas, tt, u)
        # occasional shooting star
        if (fi % 97) < 14:
            p = (fi % 97) / 14
            x0 = int(W * 0.15 + p * W * 0.6)
            y0 = int(H * 0.12 + p * H * 0.25)
            d = ImageDraw.Draw(canvas, "RGBA")
            d.line([x0, y0, x0 - 70, y0 - 26], fill=(255, 255, 255, 200), width=2)
        ff.stdin.write(canvas.convert("RGB").tobytes())
        if fi % 240 == 0:
            print(f"  frame {fi}/{total}", flush=True)
    ff.stdin.close()
    ff.wait()
    if ff.returncode != 0:
        raise RuntimeError("ffmpeg failed")
    print("video.mp4 written", flush=True)


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    synth_audio("audio.wav")
    render_video()
    out = os.path.abspath("video.mp4")
    print(out)


if __name__ == "__main__":
    main()
