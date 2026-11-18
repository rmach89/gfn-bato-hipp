#!/usr/bin/env python3
"""The store badges' icons (white on see-through, square), from the logos in
tools/source (store-steam.jpg, store-epic.png, store-ubisoft.jpg, store-xbox.jpg,
store-battlenet.jpg, store-ea.png, store-gog.jpg), into
system/add-ons/gfn/store-icons/. Run from the repo root:
    python3 tools/make-store-icons.py
Logos drawn dark on light (Steam, Epic) are turned around: the dark shape
becomes white and its light details see-through, so they read on the
badge's dark tile. Ubisoft's (white on black) keeps its swirl only. Xbox's
sphere becomes a white disc with its X cut out. Battle.net's blue becomes
white; GOG's white square keeps its letters cut out, without the stars.
"""
import os
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source")
OUT = os.path.join(HERE, "..", "system", "add-ons", "gfn", "store-icons")
SIZE = 256


def white(alpha):
    im = Image.new("RGBA", alpha.size, (255, 255, 255, 255))
    im.putalpha(alpha)
    return im


def square(im, pad=0.04):
    """Trimmed to the shape, centred on a square canvas with a little room."""
    im = im.crop(im.getchannel("A").getbbox())
    side = round(max(im.size) * (1 + 2 * pad))
    out = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    out.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
    return out.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def dark_shape(path):
    """A dark logo on a light (or see-through) background: alpha from how dark
    each pixel is, and nothing where the picture itself is see-through."""
    src = Image.open(path).convert("RGBA")
    flat = Image.new("RGBA", src.size, (255, 255, 255, 255))
    flat.alpha_composite(src)
    g = ImageOps.grayscale(flat.convert("RGB"))
    a = g.point(lambda v: 0 if v > 200 else 255 if v < 80 else int((200 - v) * 255 / 120))
    return white(a)


def light_shape(path, box=None):
    """A light logo on a dark background: alpha from how light each pixel is."""
    im = Image.open(path).convert("RGB")
    if box:
        im = im.crop(box)
    g = ImageOps.grayscale(im)
    a = g.point(lambda v: 0 if v < 60 else 255 if v > 190 else int((v - 60) * 255 / 130))
    return white(a)


def xbox_disc(path):
    """Xbox's sphere (light grey on white) with its green X: a white disc, the X
    cut out (the same way the Steam badge looks). The disc is found from the
    sphere's outline; the X from how green each pixel is."""
    from PIL import ImageDraw, ImageChops
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    xs, ys = [], []
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            if min(r, g, b) < 236 or g - max(r, b) > 25:
                xs.append(x); ys.append(y)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = 4   # drawn larger, then scaled down: smooth edges
    disc = Image.new("L", (W * k, H * k), 0)
    ImageDraw.Draw(disc).ellipse([x0 * k, y0 * k, (x1 + 1) * k, (y1 + 1) * k], fill=255)
    disc = disc.resize((W, H), Image.Resampling.LANCZOS)
    # the X, found on a 4x enlargement (the picture is small), softened, then
    # brought back down: smooth edges instead of the JPEG's steps
    from PIL import ImageFilter
    big = im.resize((W * k, H * k), Image.Resampling.BICUBIC)
    r, g, b = big.split()
    rb = ImageChops.lighter(r, b)
    v = ImageChops.subtract(g, rb).filter(ImageFilter.GaussianBlur(k * 0.9))
    green = v.point(lambda t: 0 if t < 22 else 255 if t > 48 else int((t - 22) * 255 / 26))
    green = green.resize((W, H), Image.Resampling.LANCZOS)
    return white(ImageChops.subtract(disc, green))


def coloured_shape(path):
    """A coloured logo on white (Battle.net's blue): everything that isn't
    the white background, by how far each pixel is from white."""
    src = Image.open(path).convert("RGBA")
    flat = Image.new("RGBA", src.size, (255, 255, 255, 255))
    flat.alpha_composite(src)
    from PIL import ImageChops
    r, g, b = flat.convert("RGB").split()
    least = ImageChops.darker(ImageChops.darker(r, g), b)        # white has every channel high
    a = least.point(lambda v: 0 if v > 225 else 255 if v < 150 else int((225 - v) * 255 / 75))
    return white(a)


def gog_square(path):
    """GOG's white square (its letters cut out) on a starry background: the
    stars, outside and inside the letters, are cleaned away first."""
    from PIL import ImageFilter
    im = Image.open(path).convert("RGB")
    r, g, b = im.split()
    from PIL import ImageChops
    least = ImageChops.darker(ImageChops.darker(r, g), b)
    a = least.point(lambda v: 0 if v < 170 else 255 if v > 215 else int((v - 170) * 255 / 45))
    # opening (shrink, then grow back): specks a few pixels wide (stars) vanish
    clean = a.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MaxFilter(7))
    box = clean.getbbox()
    # the square's own edges come from the unshrunk mask; specks stay out
    keep = clean.filter(ImageFilter.MaxFilter(5))
    a = ImageChops.darker(a, keep).crop(box)
    return white(a)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    square(dark_shape(os.path.join(SRC, "store-steam.jpg"))).save(os.path.join(OUT, "steam.png"), optimize=True)
    square(dark_shape(os.path.join(SRC, "store-epic.png")), pad=0.02).save(os.path.join(OUT, "epic.png"), optimize=True)
    ub = Image.open(os.path.join(SRC, "store-ubisoft.jpg"))
    W, H = ub.size
    # the swirl only (the circle above the name)
    square(light_shape(os.path.join(SRC, "store-ubisoft.jpg"), (0, 0, W, int(H * 0.645)))).save(os.path.join(OUT, "ubisoft.png"), optimize=True)
    square(xbox_disc(os.path.join(SRC, "store-xbox.jpg")), pad=0.02).save(os.path.join(OUT, "xbox.png"), optimize=True)
    square(coloured_shape(os.path.join(SRC, "store-battlenet.jpg"))).save(os.path.join(OUT, "battlenet.png"), optimize=True)
    square(dark_shape(os.path.join(SRC, "store-ea.png")), pad=0.02).save(os.path.join(OUT, "ea.png"), optimize=True)
    square(gog_square(os.path.join(SRC, "store-gog.jpg")), pad=0.02).save(os.path.join(OUT, "gog.png"), optimize=True)
    print("store icons written to", os.path.normpath(OUT))
