#!/usr/bin/env python3
"""The store badges' icons (white on see-through, square), from the logos in
tools/source (store-steam.jpg, store-epic.png, store-ubisoft.jpg), into
system/add-ons/gfn/store-icons/. Run from the repo root:
    python3 tools/make-store-icons.py
Logos drawn dark on light (Steam, Epic) are turned around: the dark shape
becomes white and its light details see-through, so they read on the
badge's dark tile. Ubisoft's (white on black) keeps its swirl only.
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


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    square(dark_shape(os.path.join(SRC, "store-steam.jpg"))).save(os.path.join(OUT, "steam.png"), optimize=True)
    square(dark_shape(os.path.join(SRC, "store-epic.png")), pad=0.02).save(os.path.join(OUT, "epic.png"), optimize=True)
    ub = Image.open(os.path.join(SRC, "store-ubisoft.jpg"))
    W, H = ub.size
    # the swirl only (the circle above the name)
    square(light_shape(os.path.join(SRC, "store-ubisoft.jpg"), (0, 0, W, int(H * 0.645)))).save(os.path.join(OUT, "ubisoft.png"), optimize=True)
    print("store icons written to", os.path.normpath(OUT))
