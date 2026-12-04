"""The LaunchBox Games Database, for the GeForce NOW game list: box art
(real box scans), clear logos, backgrounds, release dates, ratings,
players, developers and descriptions for PC games.

LaunchBox publishes its whole database as one file, updated daily
(gamesdb.launchbox-app.com/Metadata.zip); LaunchBox itself reads it the same
way. It's downloaded every few weeks ("launchbox_refresh_days", 14), read
once, and only the Windows games GeForce NOW has (or every Windows game,
when NVIDIA's catalog isn't here) are kept, in launchbox-index.json; the
download is deleted afterwards. Pictures come from images.launchbox-app.com.

  index = launchbox.load(files_dir, config, log, want_titles)   # {} if off or unavailable
  rec = launchbox.find(index, "Some Game: Deluxe Edition")      # None if not there
"""
import json, os, re, shutil, tempfile, time, unicodedata, urllib.request, zipfile
import xml.etree.ElementTree as ET

URL = os.environ.get("GFN_LAUNCHBOX_URL", "https://gamesdb.launchbox-app.com/Metadata.zip")
IMAGES = os.environ.get("GFN_LAUNCHBOX_IMAGES", "https://images.launchbox-app.com/")
PLATFORMS = ("Windows", "Windows 3.X", "MS-DOS")
# picture kinds we use, best first
KINDS = {
    "box": ("Box - Front", "Box - Front - Reconstructed", "Fanart - Box - Front"),
    "spine": ("Box - Spine",),
    "logo": ("Clear Logo",),
    "fanart": ("Fanart - Background", "Screenshot - Gameplay"),
}
FORMAT = 3   # the index's layout: an older one is built again (2: spines; 3: trademark signs dropped before matching)
REGIONS = ("", "North America", "United States", "World", "Europe", "United Kingdom")
EDITION = re.compile(r"\b(game of the year|goty|definitive|deluxe|complete|ultimate|gold|premium|enhanced|remastered|"
                     r"director s cut|anniversary|special|standard|digital|collector s|legendary|royal|launch)\b( edition)?|"
                     r"\b(edition|pc|windows|steam|epic|for windows)\b")


def norm(title):
    """A title reduced to what matters for matching: lower case letters and
    digits, "&" as "and", no trademark signs or punctuation."""
    # (trademark signs go first: NFKD would turn "™" into "TM", "Apex Legends™" into "apex legendstm")
    t = re.sub(r"[\u2122\u00ae\u00a9\u2120]", " ", str(title or ""))
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = t.lower().replace("&", " and ").replace("'", "")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def loose(title):
    """The same, without edition words (Deluxe Edition, GOTY...) and roman numerals as digits."""
    t = EDITION.sub(" ", norm(title))
    for r, n in ((" iii", " 3"), (" ii", " 2"), (" iv", " 4"), (" vi", " 6"), (" v", " 5")):
        t = re.sub(r + r"\b", n, " " + t).strip()
    return re.sub(r"\s+", " ", t).strip()


def _download(dest, log):
    req = urllib.request.Request(URL, headers={"User-Agent": "gfn-batocera-gamelist/1.0"})
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got, step = 0, 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if total and got * 10 // total > step:
                step = got * 10 // total
                log(f"  LaunchBox database: {got * 100 // total}% of {total // (1 << 20)} MB")
    os.replace(tmp, dest)


def _xml_name(z):
    names = [n for n in z.namelist() if n.lower().endswith("metadata.xml")]
    if not names:
        raise RuntimeError("no Metadata.xml in LaunchBox's download")
    return names[0]


def _top(f):
    """(tag, element) for each whole top-level record in the XML, emptied from
    memory as it goes (LaunchBox's file is large)."""
    root = None
    for ev, e in ET.iterparse(f, events=("start", "end")):
        if root is None:
            root = e
            continue
        if ev == "end" and e in root:
            yield e.tag, e
            # done with it: out of the tree (the parser may already have read
            # the next records into it, so only this one goes)
            root.remove(e)


def _text(e, tag):
    v = e.findtext(tag)
    return v.strip() if v else ""


def build(zip_path, want=None, log=print):
    """{"games": {norm title: record}, "loose": {loose title: norm title}} from
    LaunchBox's Metadata.zip, only Windows games (and only the wanted titles,
    when want, a set of norm/loose titles, is given)."""
    games, by_id, alt = {}, {}, {}
    with zipfile.ZipFile(zip_path) as z:
        name = _xml_name(z)
        # pass 1: other names that are wanted (a game GeForce NOW calls by
        # one of LaunchBox's other names for it)
        alt_ids = set()
        if want is not None:
            with z.open(name) as f:
                for tag, e in _top(f):
                    if tag == "GameAlternateName":
                        a = _text(e, "AlternateName")
                        if a and (norm(a) in want or loose(a) in want):
                            alt_ids.add(_text(e, "DatabaseID"))
        # pass 2: the games (and their other names)
        with z.open(name) as f:
            for tag, e in _top(f):
                if tag == "Game":
                    if _text(e, "Platform") in PLATFORMS:
                        title = _text(e, "Name")
                        n = norm(title)
                        gid = _text(e, "DatabaseID")
                        if title and (want is None or n in want or loose(title) in want or gid in alt_ids):
                            rec = {
                                "id": gid, "name": title,
                                "desc": _text(e, "Overview")[:1500],
                                "released": _text(e, "ReleaseDate")[:10] or _text(e, "ReleaseYear"),
                                "developer": _text(e, "Developer"), "publisher": _text(e, "Publisher"),
                                "genres": [g.strip() for g in _text(e, "Genres").split(";") if g.strip()],
                                "rating": _text(e, "CommunityRating"), "players": _text(e, "MaxPlayers"),
                                "esrb": _text(e, "ESRB"), "steam": _text(e, "SteamAppId"), "images": {},
                                "_votes": _text(e, "CommunityRatingCount") or "0",
                            }
                            # a title LaunchBox has twice (a remake...): the one with more votes
                            old = games.get(n)
                            votes = lambda r: float(r.get("_votes") or 0)
                            if not old or votes(rec) > votes(old):
                                games[n] = rec
                                by_id[gid] = rec
                elif tag == "GameAlternateName":
                    a, gid = _text(e, "AlternateName"), _text(e, "DatabaseID")
                    if a and gid:
                        alt.setdefault(gid, []).append(a)
        log(f"  LaunchBox database: {len(by_id)} PC games matched")
        # pass 3: their pictures (the best region of each kind)
        best = {}
        with z.open(name) as f:
            for tag, e in _top(f):
                if tag == "GameImage":
                    gid = _text(e, "DatabaseID")
                    if gid in by_id:
                        typ, fn, region = _text(e, "Type"), _text(e, "FileName"), _text(e, "Region")
                        for kind, types in KINDS.items():
                            if typ in types and fn:
                                rank = types.index(typ) * 10 + (REGIONS.index(region) if region in REGIONS else 9)
                                if rank < best.get((gid, kind), 999):
                                    best[(gid, kind)] = rank
                                    by_id[gid]["images"][kind] = fn
    for rec in games.values():
        rec.pop("_votes", None)
    # other names (and edition-free names) lead to the same record
    index_loose = {}
    for n, rec in games.items():
        for t in [rec["name"]] + alt.get(rec["id"], []):
            index_loose.setdefault(loose(t), n)
            if norm(t) not in games:
                index_loose.setdefault(norm(t), n)
    return {"games": games, "loose": index_loose}


def find(index, title):
    if not index:
        return None
    games = index.get("games", {})
    n = norm(title)
    if n in games:
        return games[n]
    k = index.get("loose", {}).get(n) or index.get("loose", {}).get(loose(title))
    return games.get(k) if k else None


def image_url(filename):
    return IMAGES + urllib.request.quote(filename)


def load(files, cfg, log=print, want_titles=None):
    """The index (built when missing or older than launchbox_refresh_days);
    {} when LaunchBox is turned off or can't be reached and there's no copy."""
    if cfg.get("launchbox", True) is False:
        return {}
    path = os.path.join(files, "launchbox-index.json")
    days = float(cfg.get("launchbox_refresh_days", 14) or 14)
    try:
        with open(path, encoding="utf-8") as f:
            index = json.load(f)
    except Exception:
        index = {}
    if index and index.get("format") != FORMAT:
        index = {}                                       # built by an older version: build it again
    age = time.time() - index.get("at", 0) if index else 1e12
    fresh = age < days * 86400
    # a copy built for fewer games than are wanted now (a new game in your
    # library) is built again, at most once a day
    if fresh and want_titles and index.get("filtered") and age > 86400:
        asked = set(index.get("asked", []))
        fresh = all(norm(t) in asked for t in want_titles)
    if fresh:
        return index
    free_mb = shutil.disk_usage(files).free // (1 << 20)
    if free_mb < 1500:
        log(f"LaunchBox database skipped: only {free_mb} MB free (it needs about 1.5 GB for a moment)")
        return index
    zpath = os.path.join(files, ".launchbox-Metadata.zip")
    try:
        log("Getting the LaunchBox Games Database (box art, logos, release dates; every few weeks)...")
        _download(zpath, log)
        want = None
        if want_titles:
            want = set()
            for t in want_titles:
                want.add(norm(t)); want.add(loose(t))
        built = build(zpath, want, log)
        built.update(at=time.time(), format=FORMAT, filtered=bool(want), asked=sorted({norm(t) for t in (want_titles or [])}))
        fd, tmp = tempfile.mkstemp(dir=files, prefix=".tmp-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(built, f)
        os.replace(tmp, path)
        return built
    except Exception as e:
        log(f"LaunchBox database couldn't be read ({e}); " + ("using the copy from last time" if index else "going without it"))
        return index
    finally:
        for p in (zpath, zpath + ".part"):
            try:
                os.remove(p)
            except OSError:
                pass
