"""A 3D game case for Batocera's list, drawn from a game's flat cover.

Black keep-case: a header with the app's cloud logo and GEFORCE NOW, a
green line under it, the cover, and a black spine with the logo and the
game's name. Turned so the spine shows; transparent background.
"""
import glob, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

GREEN = (118, 185, 0)
LIME = (150, 215, 40)
VERSION = 9  # bump to redraw every box after a design change (... 6: Xbox logo; 7: more store logos, spine scans, banners replaced by the header; 8: tall covers shown whole; 9: the picture edge to edge)


def _font(size):
    for f in ["/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"] + sorted(glob.glob("/usr/share/fonts/**/*Bold*.ttf", recursive=True)):
        if os.path.exists(f):
            try:
                return ImageFont.truetype(f, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def _solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _warp(img, quad, size):
    w, h = img.size
    a, b = [], []
    for (x, y), (u, v) in zip(quad, [(0, 0), (w, 0), (w, h), (0, h)]):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return img.transform(size, Image.Transform.PERSPECTIVE, _solve(a, b), Image.Resampling.BICUBIC)


def _spaced(d, xy, text, f, fill, spacing, anchor_mid=True):
    widths = [d.textlength(c, font=f) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x, y = xy
    if anchor_mid:
        x -= total / 2
    for c, w in zip(text, widths):
        d.text((x, y), c, font=f, fill=fill, anchor="lm")
        x += w + spacing
    return total


def _round(img, r):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=r, fill=255)
    out = img.convert("RGBA"); out.putalpha(m)
    return out


# ---------- the age-rating tile (bottom right of the cover) ----------
# The app's own design (not a rating board's logo): the youngest age large
# on top, the rating underneath, on a color for the age group.
TILE_COLORS = [(6, (59, 109, 17)), (10, (24, 95, 165)), (13, (133, 79, 11)), (16, (153, 60, 29)), (17, (163, 45, 45))]
TILE_ADULT = (121, 31, 31)
TILE_RULE = {6: (192, 221, 151), 10: (181, 212, 244), 13: (250, 199, 117), 16: (240, 153, 123), 17: (247, 193, 193), 18: (247, 193, 193)}


def tile_text(age, label):
    """(top, bottom, color, rule color) for a rating, or None when there's none to show.
    label is what Sync-GameList.py stores, e.g. "ESRB T", "PEGI 12", "ACB MA 15+"."""
    if age is None or not label:
        return None
    system, _, value = str(label).partition(" ")
    if system == "ESRB":
        top = "ALL" if value in ("E", "EC") else f"{age}+"
        bottom = value.rstrip("+")
    else:
        top = "ALL" if age <= 0 else f"{age}+"
        bottom = label if len(label) <= 8 else value
    color = next((c for limit, c in TILE_COLORS if age <= limit), TILE_ADULT)
    rule = next((c for limit, c in sorted(TILE_RULE.items()) if age <= limit), TILE_RULE[18])
    return top, bottom, color, rule


BADGE = 38    # the control badges' size
TILE_H = 83   # the age-rating tile's height (it was 132 before version 12)


def _tile(face, rating, art_box, k=(TILE_H - 2) / 130):
    """The age-rating tile in the bottom-right corner of art_box (k: its size, from TILE_H)."""
    t = tile_text(*rating) if rating else None
    if not t:
        return
    top, bottom, color, rule = t
    d = ImageDraw.Draw(face)
    q = lambda v: max(1, round(v * k))
    ft, fb = _font(q(46)), _font(q(32) if len(bottom) <= 4 else q(24))
    pad, gap = q(16), q(12)
    w = int(max(q(104), d.textlength(top, font=ft) + 2 * pad, d.textlength(bottom, font=fb) + 2 * pad))
    h = q(46) + gap * 2 + 2 + q(32) + pad * 2 - q(4)
    x1, y1 = art_box[2] - 20, art_box[3] - 20
    x0, y0 = x1 - w, y1 - h
    # a soft shadow so it lifts off any cover, then the white edge and the tile
    sh = Image.new("L", face.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x1 + 3, y1 + 6], radius=q(18), fill=120)
    face.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(q(8))))
    e = q(5)
    d.rounded_rectangle([x0 - e, y0 - e, x1 + e, y1 + e], radius=q(22), fill="white")
    d.rounded_rectangle([x0, y0, x1, y1], radius=q(17), fill=color)
    cx = (x0 + x1) / 2
    d.text((cx, y0 + pad + q(23)), top, font=ft, fill="white", anchor="mm")
    ry = y0 + pad + q(46) + gap
    d.line([(x0 + q(16), ry), (x1 - q(16), ry)], fill=rule, width=max(2, q(3)))
    d.text((cx, ry + gap + q(17)), bottom, font=fb, fill=(250, 248, 240), anchor="mm")


# ---------- what the game can be played with (bottom left of the cover) ----------
# "mkb": keyboard and mouse, "touch": a touch screen (Microsoft's own lists of
# cloud games that support them). Dark tiles with a white edge, like the rating.
FEATURES = ("pad", "mkb", "touch")   # controller, keyboard and mouse, touch


def _icon_mkb(s):
    """A keyboard with a mouse beside it, white on transparent, s x s."""
    k = 4; S = s * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W = (255, 255, 255, 255)
    # keyboard
    kx0, ky0, kx1, ky1 = 0.04 * S, 0.30 * S, 0.66 * S, 0.74 * S
    d.rounded_rectangle([kx0, ky0, kx1, ky1], radius=0.06 * S, outline=W, width=int(0.055 * S))
    cols, rows = 5, 2
    kw = (kx1 - kx0 - 0.16 * S) / cols
    for r in range(rows):
        for c in range(cols):
            x = kx0 + 0.08 * S + c * kw; y = ky0 + 0.10 * S + r * 0.10 * S
            d.rounded_rectangle([x + 0.012 * S, y, x + kw - 0.012 * S, y + 0.06 * S], radius=0.012 * S, fill=W)
    d.rounded_rectangle([kx0 + 0.16 * S, ky1 - 0.13 * S, kx1 - 0.16 * S, ky1 - 0.07 * S], radius=0.012 * S, fill=W)
    # mouse
    mx0, my0, mx1, my1 = 0.72 * S, 0.30 * S, 0.96 * S, 0.74 * S
    d.rounded_rectangle([mx0, my0, mx1, my1], radius=0.12 * S, outline=W, width=int(0.055 * S))
    cx = (mx0 + mx1) / 2
    d.line([(cx, my0 + 0.02 * S), (cx, my0 + 0.17 * S)], fill=W, width=int(0.045 * S))
    d.line([(mx0 + 0.02 * S, my0 + 0.17 * S), (mx1 - 0.02 * S, my0 + 0.17 * S)], fill=W, width=int(0.045 * S))
    return im.resize((s, s), Image.Resampling.LANCZOS)

def _icon_touch(s):
    """A hand with its finger tapping (rings around the fingertip), white on transparent."""
    k = 4; S = s * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W = (255, 255, 255, 255)
    fx = 0.46 * S; ft = 0.22 * S    # fingertip
    # tap rings
    for r, w in ((0.13, 0.04), (0.21, 0.035)):
        d.arc([fx - r * S, ft - r * S, fx + r * S, ft + r * S], 200, 340, fill=W, width=int(w * S))
    # index finger
    fw = 0.13 * S
    d.rounded_rectangle([fx - fw / 2, ft, fx + fw / 2, 0.66 * S], radius=fw / 2, fill=W)
    # folded fingers (three knuckles to the right)
    for i, (x, top) in enumerate(((0.585, 0.47), (0.70, 0.50), (0.81, 0.55))):
        d.rounded_rectangle([x * S - 0.055 * S, top * S, x * S + 0.055 * S, 0.72 * S], radius=0.055 * S, fill=W)
    # palm
    d.rounded_rectangle([0.39 * S, 0.55 * S, 0.87 * S, 0.96 * S], radius=0.16 * S, fill=W)
    # thumb, angled in from the left
    th = Image.new("RGBA", (S, S), (0, 0, 0, 0)); td = ImageDraw.Draw(th)
    td.rounded_rectangle([0.20 * S, 0.60 * S, 0.50 * S, 0.71 * S], radius=0.055 * S, fill=W)
    th = th.rotate(-35, center=(0.47 * S, 0.70 * S), resample=Image.Resampling.BICUBIC)
    im.alpha_composite(th)
    # the gaps between the fingers, cut back out so they read as fingers
    cut = Image.new("L", (S, S), 0); cd = ImageDraw.Draw(cut)
    for x in (0.528, 0.643, 0.756):
        cd.line([(x * S, 0.50 * S), (x * S, 0.69 * S)], fill=255, width=int(0.018 * S))
    a = im.getchannel("A"); a.paste(0, (0, 0), cut); im.putalpha(a)
    return im.resize((s, s), Image.Resampling.LANCZOS)


def _icon_pad(s):
    """A game controller, white on transparent, s x s."""
    k = 4; S = s * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W = (255, 255, 255, 255)
    # the body: a wide rounded bar with two grips
    d.rounded_rectangle([0.10 * S, 0.30 * S, 0.90 * S, 0.62 * S], radius=0.16 * S, fill=W)
    d.ellipse([0.04 * S, 0.36 * S, 0.36 * S, 0.80 * S], fill=W)
    d.ellipse([0.64 * S, 0.36 * S, 0.96 * S, 0.80 * S], fill=W)
    cut = Image.new("L", (S, S), 0); cd = ImageDraw.Draw(cut)
    # D-pad on the left
    cx, cy, a, b = 0.27 * S, 0.47 * S, 0.11 * S, 0.035 * S
    cd.rectangle([cx - a, cy - b, cx + a, cy + b], fill=255)
    cd.rectangle([cx - b, cy - a, cx + b, cy + a], fill=255)
    # four buttons on the right
    for dx, dy in ((0, -0.075), (0, 0.075), (-0.075, 0), (0.075, 0)):
        x, y, r = 0.73 * S + dx * S, 0.47 * S + dy * S, 0.032 * S
        cd.ellipse([x - r, y - r, x + r, y + r], fill=255)
    a_ = im.getchannel("A"); a_.paste(0, (0, 0), cut); im.putalpha(a_)
    return im.resize((s, s), Image.Resampling.LANCZOS)


ICONS = {"pad": _icon_pad, "mkb": _icon_mkb, "touch": _icon_touch}

# the store a GeForce NOW game plays from, as a badge with its name (plain
# lettering, in the same dark tile as the control badges), first in the row
STORE_LABELS = {
    "STEAM": "STEAM", "EPIC": "EPIC", "EPIC_GAMES_STORE": "EPIC", "UPLAY": "UBISOFT", "UBISOFT": "UBISOFT",
    "UBISOFT_CONNECT": "UBISOFT", "EA_APP": "EA", "ORIGIN": "EA", "BATTLENET": "BATTLE.NET", "BATTLE_NET": "BATTLE.NET",
    "GOG": "GOG", "XBOX": "XBOX", "MICROSOFT": "XBOX", "MICROSOFT_STORE": "XBOX",
}


STORE_SCALE = 1.5   # the store badge's size, against the control badges'

# stores with a logo badge (store-icons/<name>.png, white on see-through,
# made by tools/make-store-icons.py); the others show their name
STORE_ICONS = {"STEAM": "steam", "EPIC": "epic", "EPIC_GAMES_STORE": "epic", "UPLAY": "ubisoft", "UBISOFT": "ubisoft",
               "UBISOFT_CONNECT": "ubisoft", "XBOX": "xbox", "MICROSOFT": "xbox", "MICROSOFT_STORE": "xbox",
               "EA_APP": "ea", "ORIGIN": "ea", "EA": "ea", "BATTLENET": "battlenet", "BATTLE_NET": "battlenet", "GOG": "gog"}
_icon_cache = {}


def _code(store):
    return str(store or "").upper().replace("-", "_").replace(" ", "_")


def store_label(store):
    return STORE_LABELS.get(_code(store), "")


def store_icon(store, s):
    """The store's logo, white, s x s, or None (no logo for it, or its file is missing)."""
    name = STORE_ICONS.get(_code(store))
    if not name:
        return None
    if name not in _icon_cache:
        try:
            _icon_cache[name] = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "store-icons", name + ".png")).convert("RGBA")
        except Exception:
            _icon_cache[name] = None
    im = _icon_cache[name]
    return im.resize((s, s), Image.Resampling.LANCZOS) if im else None


def badges(face, features, art_box, size=BADGE, gap=6, margin=20, store=None):
    """The badges in the bottom-left corner of art_box on face (in place): the
    store the game plays from (its name), then the control badges."""
    feats = [f for f in FEATURES if f in (features or ())]
    big = round(size * STORE_SCALE)       # the store badge: bigger, so its logo reads
    logo = store_icon(store, int(big * 0.78)) if store else None
    label = "" if logo else store_label(store)
    if not feats and not label and not logo:
        return
    d = ImageDraw.Draw(face)
    k = size / 112                       # the edge, corners and shadow keep the same look at any size
    q = lambda v, lo=1: max(lo, round(v * k))
    e = q(5, 2)
    y1 = art_box[3] - margin                # every badge sits on the same bottom line
    # the store's name: as wide as it needs
    font = _font(max(8, round(big * 0.40)))
    items = ([("logo", big, big)] if logo else []) + \
            ([("store", int(d.textlength(label, font=font)) + 2 * max(4, round(big * 0.26)), big)] if label else []) + \
            [(f, size, size) for f in feats]
    x = art_box[0] + margin + e
    sh = Image.new("L", face.size, 0)
    for _, w, h in items:
        ImageDraw.Draw(sh).rounded_rectangle([x + q(3), y1 - h + q(6), x + w + q(3), y1 + q(6)], radius=q(18), fill=120)
        x += w + gap + 2 * e
    face.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(q(8))))
    x = art_box[0] + margin + e
    for f, w, h in items:
        y0 = y1 - h
        r = q(17) * h / size
        d.rounded_rectangle([x - e, y0 - e, x + w + e, y1 + e], radius=r + e, fill="white")
        d.rounded_rectangle([x, y0, x + w, y1], radius=r, fill=(22, 22, 22))
        if f == "store":
            d.text((x + w / 2, (y0 + y1) / 2), label, font=font, fill="white", anchor="mm")
        elif f == "logo":
            face.paste(logo, (x + (w - logo.width) // 2, y0 + (h - logo.height) // 2), logo)
        else:
            ic = ICONS[f](int(size * 0.8))
            face.paste(ic, (x + (size - ic.width) // 2, y0 + (size - ic.height) // 2), ic)
        x += w + gap + 2 * e


def flat(cover, features, width=480, store=None):
    """The flat box art with the badges, for the list when 3D boxes are off."""
    img = cover.convert("RGB")
    if img.width != width:
        img = img.resize((width, round(img.height * width / img.width)), Image.Resampling.LANCZOS)
    k = width / 640
    badges(img, features, (0, 0, img.width, img.height), size=round(38 * k), gap=round(6 * k), margin=round(20 * k), store=store)
    return img


def top_banner(img):
    """True when a cover starts with a banner across its top (see banner_height)."""
    return banner_height(img) > 0


def banner_height(img):
    """How much of a cover's height (0 to 1) is a banner across its top: a
    strip at most a sixth of its height, mostly one colour or smoothly shaded,
    ending in a straight line across the whole width (the XBOX 360 band, the
    original Xbox's, "PC DVD-ROM", "Digital version"...). 0 when there's none."""
    w, h = 120, 180
    im = img.convert("RGB").resize((w, h), Image.Resampling.BILINEAR)
    px = im.load()
    def diff(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
    for y in range(int(h * 0.04), int(h * 0.17)):
        # the line under the band: nearly every column changes sharply here,
        # and stays changed a couple of rows down (not a thin rule in the art)
        # (under a pure black strip, a step to dark grey counts too: the black
        # REMASTERED band on dark artwork)
        def step(x):
            a, b, c = px[x, y - 1], px[x, y], px[x, min(h - 1, y + 2)]
            if diff(a, b) > 60 or diff(a, c) > 90:
                return True
            return sum(a) < 24 and diff(a, c) > 28 and diff(a, px[x, min(h - 1, y + 4)]) > 28
        cut = sum(1 for x in range(w) if step(x))
        if cut < w * 0.75:
            continue
        # the band above it: one colour covers most of it
        bins = {}
        for yy in range(0, y - 1):
            for x in range(w):
                c = px[x, yy]
                k = (c[0] // 32, c[1] // 32, c[2] // 32)
                bins[k] = bins.get(k, 0) + 1
        top = max(bins.values()) if bins else 0
        if top >= 0.45 * w * max(1, y - 1):
            return y / h
        # or it's smooth: a flat colour or a gentle shade (the original Xbox's
        # brushed-metal band), with only its logo and lettering as detail
        smooth = sum(1 for yy in range(0, y - 1) for x in range(w - 1) if diff(px[x, yy], px[x + 1, yy]) < 24)
        if smooth >= 0.55 * (w - 1) * max(1, y - 1):
            return y / h
    return 0


def _front(cover, logo, W=640, H=960, rating=None, features=None, store=None):
    face = Image.new("RGB", (W, H), (6, 6, 6))
    head, edge = 86, 11
    d = ImageDraw.Draw(face)
    for y in range(head):                                # glossy black header, a hint of green
        t = y / head
        d.line([(0, y), (W, y)], fill=(int(30 - 24 * t), int(36 - 24 * t), int(30 - 24 * t)))
    lg = logo.copy(); lg.thumbnail((62, 62), Image.Resampling.LANCZOS)
    face.paste(lg, (34, (head - lg.height) // 2), lg)
    f = _font(31)
    d.text((34 + lg.width + 14, head / 2 + 2), "GEFORCE NOW", font=f, fill="white", anchor="lm")
    for i in range(14):                                  # the glowing line, like Steam's blue one
        a = max(0, 1 - i / 14) ** 2
        d.line([(0, head - i), (W, head - i)], fill=tuple(int(c1 * (1 - a * 0.5) + c2 * a * 0.5) for c1, c2 in zip(d.im.getpixel((5, head - i))[:3], LIME)))
    d.rectangle([0, head, W, head + 5], fill=GREEN)
    d.line([(0, head), (W, head)], fill=(190, 240, 110), width=2)
    # a cover with a banner across its top (an XBOX 360 or PC DVD band) loses
    # the banner: the GeForce NOW header above takes its place. Otherwise a
    # cover taller than the box is trimmed evenly top and bottom.
    rgb = cover.convert("RGB")
    band = banner_height(rgb) if rgb.width <= rgb.height * 0.9 else 0
    if band:
        rgb = rgb.crop((0, round(rgb.height * band) + 1, rgb.width, rgb.height))
    # the picture runs the whole width of the front, edge to edge
    edge = 0
    size = (W, H - head - 5)
    ratio = (rgb.width / rgb.height) / (size[0] / size[1])
    if 0.85 <= ratio <= 1.15:
        # about the box's shape (Steam's 2:3 covers, box scans): the whole
        # picture, nothing cut off, across the whole front (a little wider or
        # narrower than it was to make it fit)
        art = rgb.resize(size, Image.Resampling.LANCZOS)
    elif rgb.width > rgb.height * 0.9:
        # wide art (GeForce NOW's key art): the whole picture across the box,
        # on a blurred, darkened copy of itself filling the rest
        art = ImageOps.fit(rgb, size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(28))
        art = Image.blend(art, Image.new("RGB", size, (0, 0, 0)), 0.45)
        wide = rgb.resize((size[0], round(rgb.height * size[0] / rgb.width)), Image.Resampling.LANCZOS)
        y = round(size[1] * 0.42 - wide.height / 2)
        sh = Image.new("L", size, 0)
        ImageDraw.Draw(sh).rectangle([0, y + 6, size[0], y + wide.height + 14], fill=170)
        art.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(14)))
        art.paste(wide, (0, y))
    else:
        # much taller than the box: the whole picture, a blurred copy of it at the sides
        whole = ImageOps.contain(rgb, size, Image.Resampling.LANCZOS)
        art = ImageOps.fit(rgb, size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(22))
        art = Image.blend(art, Image.new("RGB", size, (0, 0, 0)), 0.35)
        art.paste(whole, ((size[0] - whole.width) // 2, 0 if band else (size[1] - whole.height) // 2))
    face.paste(art, (edge, head + 5))
    _tile(face, rating, (edge, head + 5, edge + art.width, head + 5 + art.height))
    badges(face, features, (edge, head + 5, edge + art.width, head + 5 + art.height), store=store)
    return _round(face, 16)


def _spine_from_scan(scan, logo, W=58, H=960):
    """A spine scan (LaunchBox's "Box - Spine") as the spine, with the GeForce
    NOW block over its top (whatever the scan has there, a platform logo or
    band, is covered): black, the logo, and the green line, like the front."""
    im = scan.convert("RGB")
    if im.width > im.height:
        im = im.rotate(-90, expand=True)                 # lettering reads top to bottom
    sp = ImageOps.fit(im, (W, H), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(sp)
    top = round(H * 0.15)       # a spine scan's platform logo or band sits in about its top seventh
    for y in range(top):
        t = y / top
        d.line([(0, y), (W, y)], fill=(int(30 - 24 * t), int(36 - 24 * t), int(30 - 24 * t)))
    d.rectangle([0, top, W, top + 4], fill=GREEN)
    d.line([(0, top), (W, top)], fill=(190, 240, 110), width=2)
    lg = logo.copy(); lg.thumbnail((W - 20, W - 20), Image.Resampling.LANCZOS)
    sp.paste(lg, ((W - lg.width) // 2, 24), lg)
    return _round(sp, 10)


def _spine(title, logo, W=58, H=960, scan=None):
    if scan is not None:
        try:
            return _spine_from_scan(scan, logo, W, H)
        except Exception:
            pass                                         # a picture that won't read: the plain spine
    sp = Image.new("RGB", (W, H), (4, 4, 4))
    d = ImageDraw.Draw(sp)
    for x in range(W):                                   # rounded plastic: lighter in the middle
        v = int(4 + 20 * (1 - abs(x - W * 0.45) / (W / 2)) ** 2)
        d.line([(x, 0), (x, H)], fill=(v, v, v))
    lg = logo.copy(); lg.thumbnail((W - 20, W - 20), Image.Resampling.LANCZOS)
    sp.paste(lg, ((W - lg.width) // 2, 24), lg)
    # the name, top to bottom, in big spaced capitals (like "RAFT")
    side = Image.new("RGBA", (H - 120, W), (0, 0, 0, 0))
    sd = ImageDraw.Draw(side)
    t, size = title.upper(), 27
    f = _font(size)
    width = lambda: sum(sd.textlength(c, font=f) for c in t) + 10 * (len(t) - 1)
    while width() > side.width - 30 and len(t) > 3:
        size -= 2
        if size < 18:
            t, size = t[:-2].rstrip() + "…", 18
        f = _font(size)
    _spaced(sd, (6, W / 2 + 1), t, f, "white", 10, False)
    side = side.rotate(-90, expand=True)
    sp.paste(side, (0, 96), side)
    return _round(sp, 10)


def make(cover, title, logo, out_w=500, rating=None, features=None, store=None, spine=None):
    """rating: (age, label) from Sync-GameList.py, e.g. (13, "ESRB T"); None = no tile.
    spine: a spine scan to use as the spine (the GeForce NOW block stays on its top); None = the black spine with the name.
    features: what the game can be played with besides a controller ("mkb", "touch").
    store: the store the game plays from (GeForce NOW's name for it, e.g. "STEAM"), shown as a badge."""
    S = 2
    CW, CH = 620 * S, 910 * S
    canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    sx0, sx1, fx1 = 16 * S, 52 * S, 604 * S
    front_q = [(sx1, 10 * S), (fx1, 34 * S), (fx1, 872 * S), (sx1, 898 * S)]
    spine_q = [(sx0, 22 * S), (sx1, 10 * S), (sx1, 898 * S), (sx0, 886 * S)]
    sh = Image.new("L", (CW, CH), 0)                     # a soft shadow on the floor
    ImageDraw.Draw(sh).polygon([(sx0 + 10 * S, 892 * S), (fx1, 866 * S), (fx1 - 6 * S, 880 * S), (sx0 + 20 * S, 906 * S)], fill=160)
    sh = sh.filter(ImageFilter.GaussianBlur(10 * S))
    canvas.paste((0, 0, 0, 255), (0, 0), sh)
    canvas.alpha_composite(_warp(_spine(title, logo, scan=spine), spine_q, (CW, CH)))
    canvas.alpha_composite(_warp(_front(cover, logo, rating=rating, features=features, store=store), front_q, (CW, CH)))
    # a soft gloss across the cover, and light catching the case edges
    gloss = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(gloss).polygon([(sx1, 10 * S), (sx1 + 260 * S, 22 * S), (sx1 + 40 * S, 896 * S), (sx1, 898 * S)], fill=30)
    gloss = gloss.filter(ImageFilter.GaussianBlur(60 * S))
    mask = Image.new("L", (CW, CH), 0)
    ImageDraw.Draw(mask).polygon(front_q, fill=255)
    gloss = Image.composite(gloss, Image.new("L", (CW, CH), 0), mask)
    canvas.alpha_composite(Image.merge("RGBA", (Image.new("L", (CW, CH), 255),) * 3 + (gloss,)))
    e = ImageDraw.Draw(canvas)
    e.line([(sx1, 16 * S), (sx1, 892 * S)], fill=(255, 255, 255, 60), width=S)
    e.line([(fx1 - 1 * S, 46 * S), (fx1 - 1 * S, 860 * S)], fill=(255, 255, 255, 50), width=S)
    canvas = canvas.crop(canvas.getbbox())
    return canvas.resize((out_w, round(canvas.height * out_w / canvas.width)), Image.Resampling.LANCZOS)
