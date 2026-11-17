#!/usr/bin/env python3
"""The carousel logo and icons, cut from the GeForce NOW badge picture in
tools/source/geforce-now-badge.jpg (green panel + black panel with the name).
Run from the repo root after tools/make-art.py (which draws the background):
    python3 tools/make-logos.py [badge picture]
A sharper source picture (same layout) gives sharper logos.
"""
import os, sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "system", "add-ons", "gfn")
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "source", "geforce-now-badge.jpg")
GREEN = (118, 185, 0)
GREY = (64, 64, 64)
GREEN_BADGE = (119, 185, 0)   # the badge's own green
DARK = (28, 28, 28)           # the badge's black panel


def is_green(p):
    r, g, b = p[:3]
    return g > 120 and r < 170 and b < 90 and g - r > 40


def bounds(im):
    """The badge's box: the outermost green pixels (the left panel and the right edge bar)."""
    px = im.load()
    xs, ys = [], []
    for y in range(im.height):
        for x in range(im.width):
            if is_green(px[x, y]):
                xs.append(x); ys.append(y)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def green_panel_right(im):
    """Where the green panel ends (first column, from the left, that's mostly not green)."""
    px = im.load()
    for x in range(im.width):
        col = sum(1 for y in range(im.height) if is_green(px[x, y]))
        if x > 10 and col < im.height * 0.3:
            return x
    return im.width // 3


def eye_mask(icon_path):
    """The eye logo from the app icon (bright green on dark), as a soft mask, trimmed."""
    ic = Image.open(icon_path).convert("RGB")
    g = ic.getchannel("G")
    m = g.point(lambda v: 0 if v < 95 else 255 if v > 140 else int((v - 95) * 255 / 45))
    return m.crop(m.getbbox())


def clean_panel(big, icon_path):
    """The badge's green panel without the NVIDIA lettering: plain green, with
    the eye logo (drawn dark, as on the badge) in its middle."""
    right = green_panel_right(big)
    out = big.copy()
    d = ImageDraw.Draw(out)
    green = GREEN_BADGE
    d.rectangle([0, 0, right - 1, big.height - 1], fill=green + (255,))
    eye = eye_mask(icon_path)
    # with a margin all round: at most half the panel's height, 64% of its width
    k = min(big.height * 0.50 / eye.height, right * 0.64 / eye.width)
    eye = eye.resize((round(eye.width * k), round(eye.height * k)), Image.Resampling.LANCZOS)
    dark = Image.new("RGBA", eye.size, DARK + (255,))
    out.paste(dark, ((right - eye.width) // 2, (big.height - eye.height) // 2), eye)
    return out


def hippos_version(big, icon_path):
    """One colour (HippOS's theme tints it): the eye and the name, nothing
    else (no filled panel, no edge bar), in white on see-through."""
    right = green_panel_right(big)
    # the name: the white lettering on the badge's black panel
    px = big.load()
    text = Image.new("L", big.size, 0)
    tp = text.load()
    for y in range(big.height):
        for x in range(right, big.width):
            r, g, b = px[x, y][:3]
            if r > 150 and g > 150 and b > 150 and abs(r - g) < 40:
                tp[x, y] = min(255, (min(r, g, b) - 150) * 3)
    text = text.crop(text.getbbox())
    eye = eye_mask(icon_path)
    k = text.height * 0.95 / eye.height
    eye = eye.resize((round(eye.width * k), round(eye.height * k)), Image.Resampling.LANCZOS)
    gap = round(text.height * 0.28)
    W, H = eye.width + gap + text.width, max(eye.height, text.height)
    a = Image.new("L", (W, H), 0)
    a.paste(eye, (0, (H - eye.height) // 2))
    a.paste(text, (eye.width + gap, (H - text.height) // 2))
    out = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    out.putalpha(a)
    return out


def colour_version(big, icon_path):
    """The carousel logo for Batocera, in the same clean style as HippOS's:
    the eye in NVIDIA green (from the app icon) and the name in white, with a
    soft shadow so it reads on light backgrounds too."""
    shape = hippos_version(big, icon_path)              # the eye and the name, in white
    W, H = shape.size
    a = shape.getchannel("A")
    # where the eye ends: the first fully empty column after it
    cols = [any(a.getpixel((x, y)) > 20 for y in range(0, H, 2)) for x in range(W)]
    x = 0
    while x < W and cols[x]:
        x += 1
    eye_w = x
    # the eye: NVIDIA's green, light at the top to deeper at the bottom
    green = Image.new("RGBA", (W, H))
    gd = ImageDraw.Draw(green)
    for y in range(H):
        t = y / max(1, H - 1)
        c = tuple(int(u * (1 - t) + v * t) for u, v in zip((150, 222, 0), (110, 178, 0)))
        gd.line([(0, y), (W, y)], fill=c + (255,))
    body = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    body.paste(green.crop((0, 0, eye_w, H)), (0, 0))
    body.putalpha(a)
    # a thin dark outline round the white name, so it reads on light carousels too
    from PIL import ImageFilter
    text_a = a.copy()
    text_a.paste(0, (0, 0, eye_w, H))
    ring = max(3, round(H * 0.022)) * 2 + 1
    outline = text_a.filter(ImageFilter.MaxFilter(ring)).filter(ImageFilter.GaussianBlur(1))
    # the shadow, then the outline and the logo, on a canvas with room for it
    pad = round(H * 0.08)
    canvas = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("L", canvas.size, 0)
    sh.paste(a, (pad + round(pad * 0.25), pad + round(pad * 0.35)))
    sh = sh.filter(ImageFilter.GaussianBlur(pad * 0.45)).point(lambda v: int(v * 0.6))
    canvas.paste((0, 0, 0, 255), (0, 0), sh)
    ol = Image.new("RGBA", (W, H), (24, 24, 24, 255))
    ol.putalpha(outline)
    canvas.alpha_composite(ol, (pad, pad))
    canvas.alpha_composite(body, (pad, pad))
    return canvas.crop(canvas.getbbox())


def white_version(badge):
    """One colour (for HippOS's tinted theme): the green panel filled (its eye
    and lettering cut out) and the white name; the black panel see-through."""
    out = Image.new("RGBA", badge.size, (255, 255, 255, 0))
    src = badge.load(); dst = out.load()
    for y in range(badge.height):
        for x in range(badge.width):
            r, g, b = src[x, y][:3]
            if is_green((r, g, b)) or (r > 170 and g > 170 and b > 170):
                dst[x, y] = (255, 255, 255, 255)
    return out


def square(panel, S=512):
    """The green panel on its own, centred on a green square."""
    im = Image.new("RGBA", (S, S), GREEN + (255,))
    p = panel.copy()
    p.thumbnail((int(S * 0.92), int(S * 0.92)), Image.Resampling.LANCZOS)
    im.paste(p, ((S - p.width) // 2, (S - p.height) // 2))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=S // 9, fill=255)
    im.putalpha(m)
    return im


def badge_icon(base, kind):
    import math
    S = base.width; big = S * 4; k = big / 512
    b = Image.new("RGBA", (big, big), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    cx, cy, r = 390 * k, 390 * k, 95 * k
    d.ellipse([cx - r - 14 * k, cy - r - 14 * k, cx + r + 14 * k, cy + r + 14 * k], fill=(255, 255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREY + (255,))
    W = (255, 255, 255, 255)
    if kind == "gear":
        pts = []
        for i in range(32):
            a = i / 32 * 2 * math.pi
            rr = 66 * k if i % 4 in (1, 2) else 50 * k
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=W)
        d.ellipse([cx - 22 * k, cy - 22 * k, cx + 22 * k, cy + 22 * k], fill=GREY + (255,))
    else:
        L = 46 * k
        d.line([(cx - L, cy - L), (cx + L, cy + L)], fill=W, width=int(22 * k))
        d.line([(cx - L, cy + L), (cx + L, cy - L)], fill=W, width=int(22 * k))
    im = base.copy()
    im.alpha_composite(b.resize((S, S), Image.Resampling.LANCZOS))
    return im


if __name__ == "__main__":
    src = Image.open(SRC).convert("RGB")
    box = bounds(src)
    badge = src.crop(box)
    scale = 1500 / badge.width                      # the carousel logo, about as wide as the Xbox one
    big = badge.resize((1500, round(badge.height * scale)), Image.Resampling.LANCZOS).convert("RGBA")
    icon_src = os.path.join(HERE, "source", "geforce-now-icon.png")
    if os.path.exists(icon_src):
        big = clean_panel(big, icon_src)   # no NVIDIA lettering, the eye centred
    # the badge itself is kept too (gfn-badge.png), for themes or people who prefer it
    big.save(os.path.join(OUT, "gfn-badge.png"), optimize=True)
    logo = colour_version(big, icon_src) if os.path.exists(icon_src) else big
    logo.save(os.path.join(OUT, "gfn.png"), optimize=True)
    if os.path.exists(icon_src):
        hippos_version(big, icon_src).save(os.path.join(OUT, "gfn-hippos.png"), optimize=True)
    else:
        white_version(big).save(os.path.join(OUT, "gfn-hippos.png"), optimize=True)
    canvas = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    b2 = logo.copy(); b2.thumbnail((1400, 600), Image.Resampling.LANCZOS)
    canvas.alpha_composite(b2, ((1536 - b2.width) // 2, (1024 - b2.height) // 2))
    canvas.save(os.path.join(OUT, "gfn1.png"), optimize=True)
    # the app icon: GeForce NOW's own (tools/source/geforce-now-icon.png) when
    # it's there, else the badge's green panel on a green square
    icon_src = os.path.join(HERE, "source", "geforce-now-icon.png")
    if os.path.exists(icon_src):
        ic = Image.open(icon_src).convert("RGBA").resize((512, 512), Image.Resampling.LANCZOS)
    else:
        panel = badge.crop((3, 3, green_panel_right(badge) - 4, badge.height - 3))   # inset: no dark seam
        panel = panel.resize((panel.width * 3, panel.height * 3), Image.Resampling.LANCZOS)
        ic = square(panel)
    ic.save(os.path.join(OUT, "gfn-icon.png"), optimize=True)
    badge_icon(ic, "gear").save(os.path.join(OUT, "gfn-settings-icon.png"), optimize=True)
    badge_icon(ic, "cross").save(os.path.join(OUT, "gfn-uninstall-icon.png"), optimize=True)
    print("logos written from", SRC)
