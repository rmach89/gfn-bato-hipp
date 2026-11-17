#!/usr/bin/env python3
"""Draws the carousel background (dark, with a green glow and light streaks).
The logos and icons are cut from the GeForce NOW badge by tools/make-logos.py.
Run it from the repo root:
    python3 tools/make-art.py
"""
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "system", "add-ons", "gfn")
GREEN = (118, 185, 0)
DARK_GREEN = (70, 120, 0)
GREY = (64, 64, 64)


def font(size, bold=True):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def cloud_mask(S):
    """A cloud filling an S x S square (white on black)."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    k = S / 512
    for cx, cy, r in ((150, 300, 105), (255, 225, 140), (370, 290, 105)):
        d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=255)
    d.rounded_rectangle([45 * k, 290 * k, 475 * k, 395 * k], radius=52 * k, fill=255)
    return m


def icon(S=512, play=True):
    """The green cloud with a white play button."""
    big = S * 4
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    mask = cloud_mask(big)
    # a soft vertical shade, lighter at the top
    shade = Image.new("RGBA", (big, big))
    sd = ImageDraw.Draw(shade)
    for y in range(big):
        t = y / big
        sd.line([(0, y), (big, y)], fill=tuple(int(a * (1 - t) + b * t) for a, b in zip((150, 210, 30), DARK_GREEN)) + (255,))
    im.paste(shade, (0, 0), mask)
    if play:
        d = ImageDraw.Draw(im)
        k = big / 512
        cx, cy, r = 258 * k, 292 * k, 62 * k
        d.ellipse([cx - r - 10 * k, cy - r - 10 * k, cx + r + 10 * k, cy + r + 10 * k], fill=(255, 255, 255, 255))
        d.polygon([(cx - 22 * k, cy - 36 * k), (cx - 22 * k, cy + 36 * k), (cx + 38 * k, cy)], fill=GREEN + (255,))
    return im.resize((S, S), Image.Resampling.LANCZOS)


def badge(base, kind):
    """The icon with a round grey badge (gear or cross) in its bottom-right corner."""
    S = base.width
    im = base.copy()
    big = S * 4
    b = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    k = big / 512
    cx, cy, r = 390 * k, 390 * k, 95 * k
    d.ellipse([cx - r - 14 * k, cy - r - 14 * k, cx + r + 14 * k, cy + r + 14 * k], fill=(255, 255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREY + (255,))
    W = (255, 255, 255, 255)
    if kind == "gear":
        import math
        teeth, ro, ri = 8, 66 * k, 50 * k
        pts = []
        for i in range(teeth * 4):
            a = i / (teeth * 4) * 2 * math.pi
            rr = ro if i % 4 in (1, 2) else ri
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=W)
        d.ellipse([cx - 22 * k, cy - 22 * k, cx + 22 * k, cy + 22 * k], fill=GREY + (255,))
    else:
        w = 22 * k
        L = 46 * k
        d.line([(cx - L, cy - L), (cx + L, cy + L)], fill=W, width=int(w))
        d.line([(cx - L, cy + L), (cx + L, cy - L)], fill=W, width=int(w))
    im.alpha_composite(b.resize((S, S), Image.Resampling.LANCZOS))
    return im


def white_icon(S):
    """The cloud in plain white, its play button cut out (for one-colour themes)."""
    big = S * 4
    a = cloud_mask(big)
    d = ImageDraw.Draw(a)
    k = big / 512
    cx, cy, r = 258 * k, 292 * k, 62 * k
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
    d.polygon([(cx - 22 * k, cy - 36 * k), (cx - 22 * k, cy + 36 * k), (cx + 38 * k, cy)], fill=255)
    im = Image.new("RGBA", (big, big), (255, 255, 255, 255))
    im.putalpha(a)
    return im.resize((S, S), Image.Resampling.LANCZOS)


def wordmark(white=False, H=355):
    """The carousel logo: the cloud, then "GEFORCE NOW" in plain bold capitals."""
    f = font(150)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    W = int(H + 30 + probe.textlength("GEFORCE NOW", font=f) + 40)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ic = white_icon(H) if white else icon(H, play=True)
    im.alpha_composite(ic, (0, 0))
    d = ImageDraw.Draw(im)
    x = H + 30
    y = H / 2 + 22
    first, second = "GEFORCE ", "NOW"
    d.text((x, y), first, font=f, fill=(255, 255, 255, 255) if white else (235, 235, 235, 255), anchor="lm",
           stroke_width=0 if white else 3, stroke_fill=(30, 30, 30, 255))
    x += d.textlength(first, font=f)
    d.text((x, y), second, font=f, fill=(255, 255, 255, 255) if white else GREEN + (255,), anchor="lm",
           stroke_width=0 if white else 3, stroke_fill=(30, 50, 0, 255))
    return im.crop(im.getbbox())


def logo_big():
    """The tall-canvas version some themes use (like xcloud1.png): the wordmark centred."""
    im = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    w = wordmark()
    w.thumbnail((1460, 400), Image.Resampling.LANCZOS)
    im.alpha_composite(w, ((1536 - w.width) // 2, (1024 - w.height) // 2))
    return im


def background(W=1920, H=1080):
    im = Image.new("RGB", (W, H), (8, 10, 6))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(10 + 8 * t), int(14 + 16 * t), int(8 + 4 * t)))
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.45, H * 0.15, W * 1.15, H * 1.05], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    im.paste(Image.new("RGB", (W, H), GREEN), (0, 0), glow)
    # faint diagonal light streaks
    streaks = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(streaks)
    for i, x in enumerate(range(-400, W, 140)):
        sd.line([(x, H), (x + 700, 0)], fill=18 if i % 2 else 10, width=40)
    streaks = streaks.filter(ImageFilter.GaussianBlur(20))
    im.paste(Image.new("RGB", (W, H), (180, 230, 90)), (0, 0), streaks)
    return im


if __name__ == "__main__":
    # the logos and icons come from the GeForce NOW badge: tools/make-logos.py
    os.makedirs(OUT, exist_ok=True)
    background().save(os.path.join(OUT, "gfn-background.jpg"), quality=88)
    print("background written to", os.path.normpath(OUT))
