#!/usr/bin/env python3
"""Fills Batocera's GeForce NOW list with games, each one starting straight
into that game in NVIDIA's GeForce NOW app.

  Sync-GameList.py library   the games in your GeForce NOW library (the stores
                             you've linked in the app): read from the app's own
                             saved pages, so open the app once and visit your
                             Library first
  Sync-GameList.py all       every game on GeForce NOW (thousands: slow, big)
  Sync-GameList.py free      every free-to-play game on GeForce NOW (no store
                             account with the game needed)
  Sync-GameList.py library_free  your library plus every free-to-play game
  Sync-GameList.py nvidia    the games GeForce NOW plays with no other account:
                             no store to link (Steam, Epic, Ubisoft...) and no
                             game account to sign in to
  Sync-GameList.py library_nvidia  your library plus those
  Sync-GameList.py nvidia_free  the free-to-play games that don't play through
                             Steam, Epic, Ubisoft, EA, Xbox, GOG or Battle.net
  Sync-GameList.py library_nvidia_free  your library plus those
  Sync-GameList.py off       back to the single "GeForce NOW" entry
The games you pick are in every list but "off".
  Sync-GameList.py          whatever config.json's "game_list" says
  Sync-GameList.py --if-due  the same, but only when the list is older than
                             "game_list_refresh_days" (the launcher runs this
                             in the background after the app closes)

Each game gets a small file in /userdata/roms/gfn (it holds what the app
needs to start the game: its cmsId, short name and game ID), an entry in
gamelist.xml with its name, store, genre and publisher, and its pictures:
the box art (a 3D case drawn by gamebox3d.py when "game_list_3d" is on, the
default), the key art as the thumbnail and the hero picture as the
background.

Where the games come from (nothing is sent but the request for the list):
  - your library: the GeForce NOW app keeps the pages of games NVIDIA sent
    it (library-pages/: the newest 80). The pages of your Library list your
    games; elsewhere the games you own on a linked store are marked "selected".
  - all games and the details: NVIDIA's public game catalog
    (games.geforce.com/graphql, the one GeForce NOW's own pages use), with
    NVIDIA's plain list of supported games as a fallback.
  - the LaunchBox Games Database (launchbox.py): box art, clear logos,
    backgrounds, release dates, ratings, players and descriptions. Turn it
    off with "launchbox": false.
  - tall box art for the 3D cases: LaunchBox's box scan, else Steam's library
    picture for Steam games, else NVIDIA's key art.

Only files this script made are ever removed; play counts, favourites and
hidden games set in EmulationStation are kept. Two runs never overlap.
"""
import fcntl, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import launchbox
import sgdb

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
ROMS = os.environ.get("GFN_ROMS", "/userdata/roms/gfn")
IMAGES = os.path.join(ROMS, "images")
GAMELIST = os.path.join(ROMS, "gamelist.xml")
STATE = os.path.join(FILES, "gamelist-state.json")
CONFIG = os.path.join(FILES, "config.json")
CATALOG_CACHE = os.path.join(FILES, "catalog-cache.json")
LS_LIST = os.environ.get("GFN_LAUNCHSINGLE_LIST", "/userdata/system/launchsingle.systems")
CHANGED = os.environ.get("GFN_GAMELIST_FLAG", "/tmp/gfn-gamelist-changed")
LOG = os.environ.get("GFN_SYNC_LOG", "/userdata/system/logs/gfn-gamelist.log")
LOCK = os.path.join(FILES, ".gamelist.lock")
RELOAD_URL = os.environ.get("GFN_ES_RELOAD", "http://127.0.0.1:1234/reloadgames")
GRAPHQL = os.environ.get("GFN_GRAPHQL_URL", "https://games.geforce.com/graphql")
PUBLIC_LIST = os.environ.get("GFN_PUBLIC_LIST_URL",
                             "https://static.nvidiagrid.net/supported-public-game-list/locales/gfnpc-{locale}.json")
STEAM_ART = os.environ.get("GFN_STEAM_ART_URLS",
                           "https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/{id}/library_600x900.jpg "
                           "https://cdn.cloudflare.steamstatic.com/steam/apps/{id}/library_600x900.jpg").split()
# the pages of games the app noted (app/main.js), and the games you picked
PAGES = os.environ.get("GFN_LIBRARY_PAGES", os.path.join(FILES, "library-pages"))
PICKED = os.path.join(FILES, "picked-games.json")
MODES = ("library", "picked", "all", "free", "library_free", "nvidia", "library_nvidia", "nvidia_free", "library_nvidia_free", "off")
DASHBOARD = "./GeForce NOW.gfn"
PINNED = " GeForce NOW"   # a space first: it sorts before every letter, number and symbol
# the add-on's Settings, second in the list ("settings_in_list" in config.json).
# Its file starts with "_" so Launch Single Game doesn't count it as a game.
SETTINGS_FILE = "_GeForce NOW Settings.gfn"
SETTINGS_PATH = "./" + SETTINGS_FILE
SETTINGS_NAME = " GeForce NOW Settings"   # sorts right after " GeForce NOW"
UA = "gfn-batocera-gamelist/1.0"
KEEP_TAGS = ("playcount", "lastplayed", "gametime", "favorite", "hidden", "kidgame")
# the stores GeForce NOW names, as shown in the list
STORES = {"STEAM": "Steam", "EPIC": "Epic Games Store", "EPIC_GAMES_STORE": "Epic Games Store", "UPLAY": "Ubisoft Connect",
          "UBISOFT": "Ubisoft Connect", "UBISOFT_CONNECT": "Ubisoft Connect", "EA_APP": "EA app", "ORIGIN": "EA app",
          "BATTLENET": "Battle.net", "BATTLE_NET": "Battle.net", "GOG": "GOG", "XBOX": "Xbox", "MICROSOFT": "Xbox",
          "MICROSOFT_STORE": "Xbox", "GAIJIN": "Gaijin.net", "NONE": "Publisher's launcher", "GFN": "GeForce NOW", "NV_BUNDLE": "GeForce NOW",
          "UNKNOWN": "Publisher's launcher", "DIGITAL_EXTREMES": "Free to play",
          "WARGAMING": "Wargaming", "RIOT": "Riot", "ROCKSTAR": "Rockstar", "STEAM_OR_EPIC": "Steam or Epic"}
# when "all" lists a game sold on several stores, the one it starts from
STORE_ORDER = ["STEAM", "EPIC", "EPIC_GAMES_STORE", "XBOX", "MICROSOFT", "UPLAY", "UBISOFT", "UBISOFT_CONNECT", "EA_APP",
               "BATTLENET", "BATTLE_NET", "GOG"]
OUR_PICTURE = re.compile(r"^(\d+)-(image|cover|fanart|marquee|spine|box3d)\.(jpg|png|webp)(\.tmp(\.png|\.jpg)?)?$")
BOX_VERSION_FALLBACK = 1
# which source comes first for each picture; when this changes, the pictures
# already here are fetched again (2: NVIDIA, then Steam, then LaunchBox)
PICTURE_ORDER = 3


# ---------- small helpers ----------
def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S") + "  " + msg
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    try:
        print(msg, flush=True)
    except (BrokenPipeError, OSError):
        pass


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_atomic(path, data, binary=False):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as f:
        f.write(data)
    os.replace(tmp, path)


def get(url, accept="application/json", timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cfg():
    c = read_json(CONFIG, {})
    return c if isinstance(c, dict) else {}


def store_name(code):
    code = str(code or "").upper().replace("-", "_").replace(" ", "_")
    return STORES.get(code, code.replace("_", " ").title() if code else "")


def safe_name(title):
    t = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", title).strip().rstrip(".")
    return (t or "Game")[:120]


def find_key(obj, key, depth=0):
    """The first value for key anywhere inside obj (dicts and lists), or None."""
    if depth > 8:
        return None
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_key(v, key, depth + 1)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, key, depth + 1)
            if r is not None:
                return r
    return None


def image_urls(images):
    """NVIDIA's pictures for a game: {"KEY_ART": url, ...}. NVIDIA's catalog
    gives {"KEY_ART": url or [urls]}; the player's own pages may give a list
    of {"type": "KEY_ART", "url": ...} or {"KEY_ART": {"url": ...}}."""
    out = {}
    def url_of(v):
        if isinstance(v, list):
            return next((u for u in (url_of(x) for x in v) if u), "")
        if isinstance(v, dict):
            return next((v[k] for k in ("url", "imageUrl", "src", "href") if isinstance(v.get(k), str) and v[k].startswith("http")), "")
        return v if isinstance(v, str) and v.startswith("http") else ""
    if isinstance(images, dict):
        for k, v in images.items():
            u = url_of(v)
            if u:
                out[str(k).upper()] = u
    elif isinstance(images, list):
        for x in images:
            if isinstance(x, dict):
                kind = str(x.get("type") or x.get("imageType") or x.get("kind") or "").upper()
                u = url_of(x)
                if kind and u:
                    out.setdefault(kind, u)
    return out


def text_of(v):
    if isinstance(v, list):
        return ", ".join(str(x).replace("_", " ").title() if str(x).isupper() else str(x) for x in v if x)
    return str(v or "").strip()


# ---------- one game, from a catalog item or a cached page ----------
def game_from_item(item, variant):
    """Our record for one way of playing a game (its store variant)."""
    store = str(variant.get("appStore") or "").upper()
    steam = str(variant.get("storeId") or "") if store == "STEAM" else ""
    desc = text_of(item.get("longDescription") or item.get("shortDescription") or item.get("description"))
    return {
        "cms": str(variant.get("id")),
        "title": str(item.get("title") or variant.get("title") or "").strip(),
        "parent": str(item.get("id") or ""),
        "short": str(variant.get("shortName") or ""),
        "store": store,
        "steam": steam if steam.isdigit() else "",
        "images": image_urls(item.get("images")),
        "desc": re.sub(r"<[^>]+>", "", desc)[:2000],
        "genre": text_of(item.get("genres")),
        "publisher": text_of(item.get("publisherName") or item.get("publisher")),
        "developer": text_of(item.get("developerName") or item.get("developer")),
        "controls": controls_of(item),
    }


def controls_of(item):
    """What a game can be played with, where NVIDIA's data says ("pad", "mkb",
    "touch"): any field about controls or input it carries."""
    words = []

    def walk(o, key="", depth=0):
        if depth > 6:
            return
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, str(k), depth + 1)
        elif isinstance(o, list):
            for v in o:
                walk(v, key, depth + 1)
        elif isinstance(o, str) and re.search(r"control|input", key, re.I):
            words.append(o.upper())
    walk(item)
    text = " ".join(words)
    out = []
    if re.search(r"GAMEPAD|CONTROLLER|JOYSTICK", text):
        out.append("pad")
    if re.search(r"KEYBOARD|MOUSE|KBM", text):
        out.append("mkb")
    if re.search(r"TOUCH", text):
        out.append("touch")
    return out


# ---------- your library: the app's saved pages ----------
def walk_items(obj, found, depth=0):
    """Every game item (a dict with a title and a list of store variants) inside obj."""
    if depth > 40:
        return
    if isinstance(obj, dict):
        v = obj.get("variants")
        if isinstance(v, list) and obj.get("title") and any(isinstance(x, dict) and x.get("id") for x in v):
            found.append(obj)
        for x in obj.values():
            if isinstance(x, (dict, list)):
                walk_items(x, found, depth + 1)
    elif isinstance(obj, list):
        for x in obj:
            if isinstance(x, (dict, list)):
                walk_items(x, found, depth + 1)


def json_docs(text):
    """The JSON documents saved in one cache file (a response body can sit
    between other bytes): each {"data":... it holds, decoded."""
    dec = json.JSONDecoder()
    for m in re.finditer(r'\{\s*"data"\s*:', text):
        try:
            obj, _ = dec.raw_decode(text, m.start())
            yield obj
        except ValueError:
            continue


def selected(variant):
    """This store copy is in your library (GeForce NOW marks it selected)."""
    s = find_key(variant, "selected")
    return s is True or str(s).lower() == "true"


def library_games():
    """{cmsId: game} for the games in your library, from the pages the app
    noted, how many pages were read, and whether there were any. Newest
    pages win (a game taken out of the library shows up unselected there).
    A page of your Library (lib-*.json) lists your games; on other pages
    only the store copies marked "selected" count."""
    files = []
    if os.path.isdir(PAGES):
        for n in os.listdir(PAGES):
            p = os.path.join(PAGES, n)
            if n.endswith(".json") and os.path.isfile(p):
                files.append((os.path.getmtime(p), p))
    files.sort()
    seen = {}
    read = 0
    for _, p in files:
        try:
            with open(p, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if b'"variants"' not in raw:
            continue
        read += 1
        lib_page = os.path.basename(p).startswith("lib-")
        items = []
        for doc in json_docs(raw.decode("utf-8", errors="ignore")):
            walk_items(doc, items)
        for it in items:
            vs = [v for v in it.get("variants") or [] if isinstance(v, dict) and str(v.get("id") or "").isdigit()]
            marked = [v for v in vs if find_key(v, "selected") is not None]
            if marked:
                pairs = [(v, selected(v)) for v in marked]
            elif lib_page and vs:
                pairs = [(vs[0], True)]   # your Library's page: the game is yours (its first store copy)
            else:
                continue   # a page that doesn't say (search results, the store)
            for v, owned in pairs:
                g = game_from_item(it, v)
                g["owned"] = owned
                prev = seen.get(g["cms"])
                if prev:   # keep pictures and details an older page had
                    for k in ("images", "desc", "genre", "publisher", "developer", "short", "steam", "parent"):
                        if not g.get(k) and prev.get(k):
                            g[k] = prev[k]
                seen[g["cms"]] = g
    return {k: g for k, g in seen.items() if g.get("owned")}, read, bool(files)


def picked_games():
    """{cmsId: game} for the games you picked in GeForce NOW."""
    out = {}
    lst = read_json(PICKED, [])
    for g in lst if isinstance(lst, list) else []:
        cms = str((g or {}).get("cms") or "")
        if not cms.isdigit() or not str(g.get("title") or "").strip():
            continue
        out[cms] = {"cms": cms, "title": str(g["title"]).strip(), "parent": str(g.get("parent") or ""),
                    "short": str(g.get("short") or ""), "store": str(g.get("store") or "").upper(), "steam": "",
                    "images": {}, "desc": "", "genre": "", "publisher": "", "developer": "", "picked": True}
    if out:   # pictures and details from the pages the app noted, where they have them
        pages, _, _ = library_games_all()
        for k, g in out.items():
            full = pages.get(k)
            if full:
                for f in ("images", "desc", "genre", "publisher", "developer", "short", "steam", "parent", "store"):
                    if not g.get(f) and full.get(f):
                        g[f] = full[f]
    return out


def library_games_all():
    """Every game on the pages the app noted, owned or not (for picked games' details)."""
    global PAGES_ALL
    if PAGES_ALL is None:
        PAGES_ALL = {}
        if os.path.isdir(PAGES):
            for n in sorted(os.listdir(PAGES)):
                try:
                    with open(os.path.join(PAGES, n), "rb") as f:
                        raw = f.read()
                except OSError:
                    continue
                items = []
                for doc in json_docs(raw.decode("utf-8", errors="ignore")):
                    walk_items(doc, items)
                for it in items:
                    for v in it.get("variants") or []:
                        if isinstance(v, dict) and str(v.get("id") or "").isdigit():
                            PAGES_ALL[str(v["id"])] = game_from_item(it, v)
    return PAGES_ALL, 0, True


PAGES_ALL = None


# ---------- every game: NVIDIA's catalog ----------
RICH = "id cmsId title type shortDescription longDescription genres publisherName developerName " \
       "images { KEY_ART HERO_IMAGE TV_BANNER GAME_BOX_ART GAME_LOGO } " \
       "variants { id title appStore osType storeId shortName }"
PLAIN = "id cmsId title type images { KEY_ART HERO_IMAGE TV_BANNER } variants { id title appStore osType storeId shortName }"


def catalog_page(fields, after, country, language):
    q = ('{ apps(country:"%s", language:"%s", after:"%s") { pageInfo { hasNextPage endCursor } items { %s } } }'
         % (country, language, after, fields))
    url = GRAPHQL + "?" + urllib.parse.urlencode({"requestType": "apps", "query": q})
    data = json.loads(get(url, timeout=45))
    apps = (data.get("data") or {}).get("apps") if isinstance(data, dict) else None
    if not isinstance(apps, dict):
        raise RuntimeError("; ".join(str(e.get("message", e)) for e in (data.get("errors") or [])[:2]) or "no apps in the answer")
    info = apps.get("pageInfo") or {}
    return apps.get("items") or [], bool(info.get("hasNextPage")), str(info.get("endCursor") or "")


def fetch_catalog(country, language):
    """Every item in NVIDIA's catalog (the richer query first; the plain one if
    NVIDIA doesn't know a field we asked for)."""
    for fields in (RICH, PLAIN):
        items, after = [], ""
        try:
            for page in range(400):
                got, more, after = catalog_page(fields, after, country, language)
                items += [i for i in got if isinstance(i, dict)]
                if page % 10 == 9:
                    log(f"  catalog: {len(items)} games so far")
                if not more or not after:
                    return items
        except Exception as e:
            if fields is RICH:
                log(f"  NVIDIA's catalog didn't take the detailed request ({e}); asking for less")
                continue
            raise
    return []


def public_list(locale):
    """NVIDIA's plain list of supported games (no pictures, no short names):
    used only when the catalog can't be reached."""
    data = json.loads(get(PUBLIC_LIST.format(locale=locale.replace("_", "-")), timeout=60))
    out = []
    for g in data if isinstance(data, list) else []:
        if str(g.get("status", "AVAILABLE")).upper() != "AVAILABLE" or not str(g.get("id", "")).isdigit():
            continue
        steam = re.search(r"/app/(\d+)", str(g.get("steamUrl") or ""))
        out.append({"cms": str(g["id"]), "title": str(g.get("title") or "").strip(), "parent": "", "short": "",
                    "store": str(g.get("store") or "").upper().replace(" ", "_"), "steam": steam.group(1) if steam else "",
                    "images": {}, "desc": "", "genre": text_of(g.get("genres")), "publisher": text_of(g.get("publisher")),
                    "developer": ""})
    return out


# ---------- what GeForce NOW's own pages showed (library-pages/) ----------
_SEEN = None


def seen_on_pages():
    """{"items": [raw game items], "by_cms": {cmsId: (item, variant)}, "free": {cmsIds}}:
    every game on the pages the app noted (GeForce NOW's home rows, game pages),
    with its game ID, short name and pictures, and the free-to-play ones (the
    "Free-to-Play" row, NVIDIA's FREE_TO_PLAY genre or free-to-play payment)."""
    global _SEEN
    if _SEEN is not None:
        return _SEEN
    items, by_id, by_cms, free = [], {}, {}, set()

    def note_free(it):
        for v in it.get("variants") or []:
            if isinstance(v, dict) and str(v.get("id") or "").isdigit():
                free.add(str(v["id"]))

    def walk(o, free_row, depth=0):
        if depth > 40:
            return
        if isinstance(o, dict):
            row = free_row or bool(re.search(r"free[- ]?to[- ]?play", str(o.get("title") or ""), re.I) and "items" in o)
            if isinstance(o.get("variants"), list) and o.get("title"):
                key = str(o.get("id") or o["title"])
                if key in by_id:   # the fuller copy wins (a game page has more than a row)
                    if len(json.dumps(o)) > len(json.dumps(by_id[key])):
                        items[items.index(by_id[key])] = o
                        by_id[key] = o
                else:
                    by_id[key] = o
                    items.append(o)
                pay = json.dumps(o.get("computedValues") or {}) + json.dumps(o.get("variants"))
                if free_row or is_free_text(text_of(o.get("genres"))) or "FreeToPlayPaymentModel" in pay:
                    note_free(o)
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v, row if k == "items" else free_row, depth + 1)
        elif isinstance(o, list):
            for x in o:
                if isinstance(x, (dict, list)):
                    walk(x, free_row, depth + 1)
    if os.path.isdir(PAGES):
        for n in sorted(os.listdir(PAGES)):
            try:
                with open(os.path.join(PAGES, n), encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            for doc in json_docs(text):
                walk(doc, False)
    for it in items:
        for v in it.get("variants") or []:
            if isinstance(v, dict) and str(v.get("id") or "").isdigit():
                by_cms[str(v["id"])] = (it, v)
    _SEEN = {"items": items, "by_cms": by_cms, "free": free}
    return _SEEN


def catalog(c):
    """The catalog, from the cache when it's recent enough ({"items": [...], "at": time}),
    plus the games GeForce NOW's own pages showed (seen_on_pages)."""
    seen = seen_on_pages()
    try:
        items, source = _catalog(c)
    except Exception as e:
        if not seen["items"]:
            raise
        log(f"  NVIDIA's lists couldn't be read ({e}): using the {len(seen['items'])} games GeForce NOW's own pages showed")
        items, source = [], "catalog"
    if not seen["items"]:
        return items, source
    if source == "list":
        # NVIDIA's plain list has no game IDs or pictures: those from the pages
        have = set()
        for g in items:
            hit = seen["by_cms"].get(g["cms"])
            if hit:
                full = game_from_item(*hit)
                for f in ("parent", "short", "desc", "controls", "store"):
                    if full.get(f) and (not g.get(f) or f in ("parent", "short", "store")):
                        g[f] = full[f]
                g["images"] = dict(full["images"], **(g.get("images") or {}))
            have.add(g["cms"])
        for cms, hit in seen["by_cms"].items():
            if cms not in have:
                g = game_from_item(*hit)
                if g["title"]:
                    items.append(g)
                    have.add(cms)
        return items, source
    ids = {str(i.get("id")) for i in items if isinstance(i, dict)}
    return items + [i for i in seen["items"] if str(i.get("id")) not in ids], source


def _catalog(c):
    """NVIDIA's catalog, from the cache when it's recent enough ({"items": [...], "at": time})."""
    country = str(c.get("catalog_country") or "US")
    language = str(c.get("catalog_language") or "en_US")
    days = float(c.get("game_list_refresh_days", 3) or 3)
    cached = read_json(CATALOG_CACHE, {})
    if cached.get("items") and cached.get("country") == country and time.time() - cached.get("at", 0) < days * 86400:
        return cached["items"], cached.get("source", "catalog")
    try:
        items = fetch_catalog(country, language)
        source = "catalog"
    except Exception as e:
        log(f"NVIDIA's game catalog couldn't be read ({e})")
        if cached.get("items"):
            log("  using the copy from the last time")
            return cached["items"], cached.get("source", "catalog")
        log("  trying NVIDIA's plain list of supported games instead (no pictures from NVIDIA)")
        items = public_list(language)
        source = "list"
    if items:
        try:
            write_atomic(CATALOG_CACHE, json.dumps({"at": time.time(), "country": country, "source": source, "items": items}))
        except OSError:
            pass
    return items, source


def all_games(c):
    """{cmsId: game}: one entry per game, on the first store in STORE_ORDER that
    has it (or the stores listed in config.json's "game_list_stores")."""
    items, source = catalog(c)
    want = [str(s).upper() for s in (c.get("game_list_stores") or []) if s]
    out = {}
    for it in items:
        if source == "list":
            g = it
            if want and g["store"] not in want:
                continue
            out[g["cms"]] = g
            continue
        if str(it.get("type") or "GAME").upper() not in ("GAME", ""):
            continue
        vs = [v for v in (it.get("variants") or []) if isinstance(v, dict) and str(v.get("id") or "").isdigit()]
        if want:
            vs = [v for v in vs if str(v.get("appStore") or "").upper() in want]
        if not vs:
            continue
        rank = lambda v: STORE_ORDER.index(str(v.get("appStore")).upper()) if str(v.get("appStore")).upper() in STORE_ORDER else 99
        g = game_from_item(it, sorted(vs, key=rank)[0])
        if g["title"]:
            out[g["cms"]] = g
    return out


# ---------- no other account: games GeForce NOW plays on its own ----------
# A store copy NVIDIA marks with no store (or GeForce NOW itself) needs no
# store to link; its games still asking for a game account of their own
# (a publisher's sign-in) are left out by name below.
# NVIDIA's own: its instant-play demos (NV_BUNDLE) and anything it lists as
# GeForce NOW's. (Games marked NONE or UNKNOWN still need the publisher's own
# account, Genshin Impact or World of Warplanes say, so they're not in it.)
NO_ACCOUNT_STORES = {"NV_BUNDLE", "GFN", "NVIDIA", "GEFORCE_NOW", "GEFORCENOW"}
ACCOUNT_WORDS = re.compile(r"\b(account|sign[- ]?in|log[- ]?in|login|register)\b", re.I)


def no_account_games(c):
    """{cmsId: game}: the games GeForce NOW plays with no other account."""
    items, source = catalog(c)
    seen = {}
    out = {}
    for it in items:
        if source == "list":
            store = str(it.get("store") or "").upper()
            seen[store] = seen.get(store, 0) + 1
            if store in NO_ACCOUNT_STORES:
                out[it["cms"]] = it
            continue
        if str(it.get("type") or "GAME").upper() not in ("GAME", ""):
            continue
        for v in it.get("variants") or []:
            if not isinstance(v, dict) or not str(v.get("id") or "").isdigit():
                continue
            store = str(v.get("appStore") or "").upper()
            seen[store] = seen.get(store, 0) + 1
            if store in NO_ACCOUNT_STORES:
                g = game_from_item(it, v)
                # a game whose own text says it needs its own account: left out
                if g["title"] and not ACCOUNT_WORDS.search(text_of(it.get("shortDescription"))):
                    out[g["cms"]] = g
                break
    top = ", ".join(f"{k or '(none)'} {n}" for k, n in sorted(seen.items(), key=lambda x: -x[1])[:14])
    log(f"  NVIDIA's catalog by store: {top}")
    for g in out.values():
        g["store"] = "GFN"
    return out


# ---------- free-to-play: NVIDIA's "Free To Play" genre ----------
def is_free_text(text):
    return any(re.sub(r"[^a-z]", "", part.lower()) == "freetoplay" for part in re.split(r"[,;/|]", str(text or "")))


def title_key(t):
    return re.sub(r"[^a-z0-9]", "", str(t or "").lower())


def free_from_public_list(c):
    """cmsIds and titles NVIDIA's plain list of supported games marks "Free To Play"
    (a second opinion, in case the catalog leaves the genre out)."""
    ids, titles = set(), set()
    try:
        language = str(c.get("catalog_language") or "en_US")
        data = json.loads(get(PUBLIC_LIST.format(locale=language.replace("_", "-")), timeout=60))
        for g in data if isinstance(data, list) else []:
            if is_free_text(text_of(g.get("genres"))):
                ids.add(str(g.get("id") or ""))
                titles.add(title_key(g.get("title")))
    except Exception as e:
        log(f"  NVIDIA's list of supported games couldn't be read ({e}); using the catalog's genres only")
    return ids, titles


def free_games(c):
    """{cmsId: game}: every free-to-play game on GeForce NOW."""
    games = all_games(c)
    ids, titles = free_from_public_list(c)
    ids = set(ids) | seen_on_pages()["free"]
    free = {k: g for k, g in games.items()
            if is_free_text(g.get("genre")) or k in ids or (g.get("title") and title_key(g["title"]) in titles)}
    for g in free.values():   # say so in the list's genre, first
        if not is_free_text(g.get("genre")):
            g["genre"] = "Free To Play" + (", " + g["genre"] if g.get("genre") else "")
    return free


# games NVIDIA marks as needing no big store that still sign in through one
# (found by playing them): {title_key: the store they need}
WRONG_STORE = {
    "eveonline": "STEAM_OR_EPIC",    # EVE Online: its launcher signs in with Steam or Epic
    "caliber": "STEAM",              # Caliber: NVIDIA's list names no store; it's a Steam game
}


def fix_stores(games):
    """The games NVIDIA labels wrong (WRONG_STORE) get the store they really need."""
    for g in games.values():
        need = WRONG_STORE.get(title_key(g.get("title")))
        if need:
            g["store"] = need


# the big stores a game can need an account with: left out of "NVIDIA only free-to-play"
THIRD_PARTY_STORES = {"STEAM", "EPIC", "EPIC_GAMES_STORE", "UPLAY", "UBISOFT", "UBISOFT_CONNECT", "EA_APP", "ORIGIN", "EA",
                      "XBOX", "MICROSOFT", "MICROSOFT_STORE", "GOG", "BATTLENET", "BATTLE_NET"}


def nvidia_free_games(c):
    """{cmsId: game}: the free-to-play games that don't need Steam, Epic,
    Ubisoft, EA, Xbox, GOG or Battle.net, each from its store copy that
    needs none of them (a game only on those stores is left out)."""
    items, source = catalog(c)
    ids, titles = free_from_public_list(c)
    ids = set(ids) | seen_on_pages()["free"]
    is_free = lambda cms, title, genre: is_free_text(genre) or cms in ids or (title and title_key(title) in titles)
    free, left_out = {}, 0
    for it in items:
        if source == "list":
            if not is_free(it["cms"], it.get("title"), it.get("genre")):
                continue
            # NVIDIA's plain list leaves the store out for some games (Caliber,
            # a Steam game): with no store named, it can't be shown to need no
            # big store, so it's left out (the pages GeForce NOW showed fill
            # in the store for the games seen there)
            if str(it.get("store") or "").upper() in THIRD_PARTY_STORES | {""}:
                left_out += 1
                continue
            free[it["cms"]] = dict(it)
            continue
        if str(it.get("type") or "GAME").upper() not in ("GAME", ""):
            continue
        vs = [v for v in (it.get("variants") or []) if isinstance(v, dict) and str(v.get("id") or "").isdigit()]
        if not vs or not any(is_free(str(v["id"]), it.get("title"), text_of(it.get("genres"))) for v in vs):
            continue
        own = [v for v in vs if str(v.get("appStore") or "").upper() not in THIRD_PARTY_STORES | {""}]
        if not own:
            left_out += 1
            continue
        g = game_from_item(it, own[0])
        if g["title"]:
            free[g["cms"]] = g
    wrong = [k for k, g in free.items() if title_key(g.get("title")) in WRONG_STORE]
    for k in wrong:
        del free[k]
    left_out += len(wrong)
    for g in free.values():
        if not is_free_text(g.get("genre")):
            g["genre"] = "Free To Play" + (", " + g["genre"] if g.get("genre") else "")
        if str(g.get("store") or "").upper() in NO_ACCOUNT_STORES:
            g["store"] = "GFN"
    log(f"  NVIDIA only free-to-play: {len(free)} games ({left_out} left out: they play through Steam, Epic, Ubisoft, EA, Xbox, GOG or Battle.net, or NVIDIA doesn't say which store)")
    return free


def add_launchbox(games, c):
    """Box art, logos, dates, ratings and players from the LaunchBox Games
    Database, for every game it knows (by name)."""
    want = {g["title"] for g in games.values()}
    cached = read_json(CATALOG_CACHE, {})
    if cached.get("source") == "catalog":
        want |= {str(i.get("title") or "") for i in cached.get("items", []) if i.get("title")}
    lb = launchbox.load(FILES, c, log, sorted(t for t in want if t))
    if not lb:
        return
    hit = 0
    for g in games.values():
        rec = launchbox.find(lb, g["title"])
        if not rec:
            continue
        hit += 1
        g["lb"] = rec
        for ours, theirs in (("desc", "desc"), ("developer", "developer"), ("publisher", "publisher")):
            if not g.get(ours) and rec.get(theirs):
                g[ours] = rec[theirs]
        if not g.get("genre") and rec.get("genres"):
            g["genre"] = ", ".join(rec["genres"])
        if not g.get("steam") and str(rec.get("steam") or "").isdigit():
            g["steam"] = rec["steam"]
    log(f"LaunchBox Games Database: {hit} of {len(games)} games found")


def share_between_stores(games):
    """One game sold on two stores (Apex Legends on Steam and the EA app) is
    two entries: what one has and the other lacks (pictures, its Steam ID
    for Steam's cover, LaunchBox's record, details) is shared, so both get
    the same box art."""
    groups = {}
    for k, g in games.items():
        groups.setdefault(launchbox.norm(g.get("title")), []).append(g)
    for same in groups.values():
        if len(same) < 2:
            continue
        for g in same:
            for o in same:
                if o is g:
                    continue
                for kind, url in (o.get("images") or {}).items():
                    g.setdefault("images", {}).setdefault(kind, url)
                for f in ("steam", "lb", "desc", "genre", "publisher", "developer", "controls", "pad_support"):
                    if not g.get(f) and o.get(f):
                        g[f] = o[f]


# ---------- a game's Steam ID, by its name (for Steam's cover) ----------
STEAM_SEARCH = os.environ.get("GFN_STEAM_SEARCH_URL", "https://store.steampowered.com/api/storesearch/?term={term}&cc=us&l=en")
STEAM_IDS = os.path.join(FILES, "steam-ids.json")


def steam_ids(games):
    """Games with no Steam ID yet (NVIDIA's pages didn't say): looked up by
    name in Steam's store, an exact name match only, so Steam's tall cover
    and controller information can be used. Kept 60 days (not found: 14);
    at most 100 lookups a run."""
    cache = read_json(STEAM_IDS, {})
    now = time.time()
    todo = []
    for g in games.values():
        if str(g.get("steam") or "").isdigit():
            continue
        key = launchbox.norm(g.get("title"))
        hit = cache.get(key)
        if hit and now - hit.get("at", 0) < (60 if hit.get("id") else 14) * 86400:
            continue
        if key and key not in todo:
            todo.append(key)
    if todo:
        log(f"Looking up Steam IDs by name ({min(len(todo), 100)} of {len(todo)})...")
    for key in todo[:100]:
        title = next(g["title"] for g in games.values() if launchbox.norm(g.get("title")) == key)
        try:
            data = json.loads(get(STEAM_SEARCH.format(term=urllib.parse.quote(re.sub(r"[™®©]", "", title))), timeout=20))
            items = data.get("items") if isinstance(data, dict) else data
            found = next((str(i.get("id")) for i in (items or []) if isinstance(i, dict)
                          and str(i.get("type", "app")) == "app" and launchbox.norm(i.get("name")) == key), "")
            cache[key] = {"id": found, "at": now}
        except Exception as e:
            if "429" in str(e):
                log("  Steam asked us to slow down: the rest next time")
                break
        time.sleep(0.3)
    if todo:
        try:
            write_atomic(STEAM_IDS, json.dumps(cache))
        except OSError:
            pass
    n = 0
    for g in games.values():
        if not str(g.get("steam") or "").isdigit():
            sid = (cache.get(launchbox.norm(g.get("title"))) or {}).get("id", "")
            if sid:
                g["steam"] = sid
                n += 1
    if n:
        log(f"  Steam IDs found by name: {n}")


# ---------- controller support, from Steam's store ----------
STEAM_DETAILS = os.environ.get("GFN_STEAM_DETAILS_URL", "https://store.steampowered.com/api/appdetails?appids={id}&filters=categories")
STEAM_CONTROLS = os.path.join(FILES, "steam-controls.json")


def steam_controls(games):
    """Controller support for the games with a Steam ID, from Steam's store
    (its "Full controller support" / "Partial Controller Support" labels).
    Kept 60 days (a failed lookup: 3); at most 150 lookups a run, a little
    apart (Steam limits how fast it may be asked), the rest next time."""
    cache = read_json(STEAM_CONTROLS, {})
    now = time.time()
    todo = []
    for g in games.values():
        sid = str(g.get("steam") or "")
        if not sid.isdigit():
            continue
        hit = cache.get(sid)
        if hit and now - hit.get("at", 0) < (60 if hit.get("pad") else 3) * 86400:
            continue
        if sid not in todo:
            todo.append(sid)
    if todo:
        log(f"Asking Steam which games work with a controller ({min(len(todo), 150)} of {len(todo)})...")
    asked = 0
    for sid in todo[:150]:
        try:
            data = json.loads(get(STEAM_DETAILS.format(id=sid), timeout=20))
            d = (data.get(sid) or {})
            cats = {int(x.get("id", 0)) for x in ((d.get("data") or {}).get("categories") or []) if isinstance(x, dict)}
            pad = "full" if 28 in cats else "partial" if 18 in cats else "none" if d.get("success") else ""
            cache[sid] = {"pad": pad, "at": now}
            asked += 1
        except Exception as e:
            cache[sid] = {"pad": "", "at": now}
            if "429" in str(e):
                log("  Steam asked us to slow down: the rest next time")
                break
        time.sleep(0.35)
    if todo:
        try:
            write_atomic(STEAM_CONTROLS, json.dumps(cache))
        except OSError:
            pass
    for g in games.values():
        hit = cache.get(str(g.get("steam") or ""))
        feats = list(g.get("controls") or [])
        if hit and hit.get("pad") in ("full", "partial"):
            if "pad" not in feats:
                feats.insert(0, "pad")
        if hit and hit.get("pad") and "mkb" not in feats:
            feats.append("mkb")   # a PC game Steam knows: keyboard and mouse
        g["controls"] = feats
        g["pad_support"] = hit.get("pad") if hit else ""


def from_pages(games):
    """What GeForce NOW's own pages say about each game: its game ID and short
    name (needed to start it), pictures, description and controls."""
    by_cms = seen_on_pages()["by_cms"]
    for k, g in games.items():
        hit = by_cms.get(k)
        if not hit:
            continue
        full = game_from_item(*hit)
        for f in ("parent", "short"):
            if full.get(f):
                g[f] = full[f]
        for f in ("desc", "genre", "publisher", "developer", "steam"):
            if not g.get(f) and full.get(f):
                g[f] = full[f]
        if full.get("controls"):
            g["controls"] = full["controls"]
        g.setdefault("images", {})
        for kind, url in full["images"].items():
            g["images"].setdefault(kind, url)


def enrich(games, c):
    """Fill in what your library's pages and picked games left out (NVIDIA's
    pictures, description, genre...) from NVIDIA's catalog. The catalog is
    fetched when a game has no NVIDIA pictures yet (kept "game_list_refresh_days")."""
    cached = read_json(CATALOG_CACHE, {})
    missing = [g for g in games.values() if not (g.get("images") or {})]
    if missing and (not cached.get("items") or cached.get("source") == "list"):
        log(f"{len(missing)} games have no pictures from NVIDIA yet: reading NVIDIA's game catalog for them...")
        try:
            items, source = catalog(c)
            cached = {"items": items, "source": source}
        except Exception as e:
            log(f"  NVIDIA's catalog couldn't be read ({e})")
    if not cached.get("items") or cached.get("source") == "list":
        return
    by_cms, by_title = {}, {}
    for it in cached["items"]:
        for v in it.get("variants") or []:
            if isinstance(v, dict):
                by_cms[str(v.get("id"))] = (it, v)
                by_title.setdefault(title_key(it.get("title")), (it, v))
    found = 0
    for k, g in games.items():
        hit = by_cms.get(k) or by_title.get(title_key(g.get("title")))
        if not hit:
            continue
        full = game_from_item(*hit)
        had = bool(g.get("images"))
        for f in ("desc", "genre", "publisher", "developer", "short", "steam", "parent"):
            if not g.get(f):
                g[f] = full[f]
        g.setdefault("images", {})
        for kind, url in full["images"].items():
            g["images"].setdefault(kind, url)
        if not had and g["images"]:
            found += 1
    if missing:
        log(f"  NVIDIA's pictures found for {found} of {len(missing)}")


# ---------- pictures ----------
def ext_of(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ""


# your own covers: a picture in covers/ named after the game ("Caliber.png")
# or its GeForce NOW ID ("100200011.jpg") is used before any other
COVERS = os.path.join(FILES, "covers")


def own_cover(k, title):
    try:
        names = os.listdir(COVERS)
    except OSError:
        return ""
    want = {k, launchbox.norm(title)}
    for n in names:
        stem, ext = os.path.splitext(n)
        if ext.lower() in (".png", ".jpg", ".jpeg", ".webp") and (stem in want or launchbox.norm(stem) in want):
            return os.path.join(COVERS, n)
    return ""


def have(base):
    for e in (".jpg", ".png", ".webp"):
        if os.path.exists(base + e):
            return base + e
    return ""


def fetch_image(job):
    urls, base = job
    if have(base):
        return have(base)
    for url in urls:
        try:
            data = get(url, "image/*", 30)
        except Exception:
            continue
        e = ext_of(data)
        if not e or len(data) < 2000:
            continue
        try:
            write_atomic(base + e, data, binary=True)
        except OSError as err:
            log(f"pictures couldn't be saved ({err})")
            return ""
        return base + e
    return ""


def picture_jobs(games, want3d, light, sg=None):
    """What to download for each game: NVIDIA's pictures first, then
    SteamGridDB's (with an API key), then LaunchBox's. Each list is tried in
    order; the first that works is kept:
      picture (the list's thumbnail): NVIDIA's key art, SteamGridDB's hero,
        LaunchBox's fanart or box
      cover for the 3D box: NVIDIA's box art or key art, SteamGridDB's tall
        grid, Steam's tall cover (no key needed), LaunchBox's box scan
      spine for the 3D box: LaunchBox's spine scan (the only source of spines)
      logo (marquee): NVIDIA's game logo, SteamGridDB's logo, LaunchBox's
      background: NVIDIA's hero picture, SteamGridDB's hero, LaunchBox's
        fanart (not with every game listed, to save space)
    SteamGridDB is asked about a game only when NVIDIA lacks one of these."""
    free_mb = shutil.disk_usage(ROMS).free // (1024 * 1024)
    lbu = launchbox.image_url
    jobs = []
    for k, g in games.items():
        im = g["images"]
        lbi = (g.get("lb") or {}).get("images", {})
        nv = lambda *kinds: [im[x] for x in kinds if im.get(x)]
        lb = lambda *kinds: [lbu(lbi[x]) for x in kinds if lbi.get(x)]
        steam = [u.format(id=g["steam"]) for u in STEAM_ART] if g.get("steam") else []
        lacks = (not nv("KEY_ART", "TV_BANNER", "GAME_BOX_ART") or not nv("GAME_LOGO")
                 or (want3d and not nv("GAME_BOX_ART", "KEY_ART", "TV_BANNER"))
                 or (not light and not nv("HERO_IMAGE")))
        art = sg.art(k, g.get("title"), g.get("steam")) if sg and sg.on() and lacks else {}
        sga = lambda kind: [art[kind]] if art.get(kind) else []
        key = nv("KEY_ART", "TV_BANNER", "GAME_BOX_ART") + sga("hero") + lb("fanart", "box")
        if free_mb > 100 and key:
            jobs.append((key, os.path.join(IMAGES, f"{k}-image")))
        logo = nv("GAME_LOGO") + sga("logo") + lb("logo")
        if free_mb > 100 and logo:
            jobs.append((logo, os.path.join(IMAGES, f"{k}-marquee")))
        if want3d and free_mb > 200:
            tall = nv("GAME_BOX_ART", "KEY_ART", "TV_BANNER") + sga("grid") + steam + lb("box")
            if tall:
                jobs.append((tall, os.path.join(IMAGES, f"{k}-cover")))
            if lbi.get("spine"):
                jobs.append((lb("spine"), os.path.join(IMAGES, f"{k}-spine")))
        back = nv("HERO_IMAGE") + sga("hero") + lb("fanart")
        if not light and free_mb > 400 and back:
            jobs.append((back, os.path.join(IMAGES, f"{k}-fanart")))
    return jobs


def open_picture(path):
    from PIL import Image
    try:
        im = Image.open(path)
        im.load()
        return im
    except Exception as first:
        ff = shutil.which("ffmpeg")
        if not ff:
            raise first
        fd, tmp = tempfile.mkstemp(suffix=".png", prefix="gfn-pic-")
        os.close(fd)
        try:
            subprocess.run([ff, "-v", "error", "-y", "-i", path, "-frames:v", "1", tmp], check=True, timeout=60,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            im = Image.open(tmp)
            im.load()
            return im
        except Exception:
            raise first
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass


def make_boxes(games, state):
    """{cmsId: its 3D case}, drawn from the tall cover (or the key art)."""
    try:
        sys.path.insert(0, FILES)
        import gamebox3d
        from PIL import Image
    except Exception as e:
        log(f"3D game boxes skipped: Pillow isn't here ({e}); the flat pictures are used")
        return {}
    if shutil.disk_usage(ROMS).free // (1024 * 1024) < 200:
        log("3D game boxes skipped: less than 200 MB free")
        return {}
    try:
        logo = Image.open(os.path.join(FILES, "gfn-icon.png")).convert("RGBA")
    except Exception:
        logo = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    redo = state.get("box3d_version") != gamebox3d.VERSION
    feats_had = state.setdefault("box_features", {})

    def one(k):
        g = games[k]
        out = os.path.join(IMAGES, f"{k}-box3d.png")
        feats = [f for f in (g.get("controls") or []) if f in gamebox3d.FEATURES]
        mine = own_cover(k, g.get("title"))
        newer = bool(mine) and os.path.exists(out) and os.path.getmtime(mine) > os.path.getmtime(out)
        if os.path.exists(out) and not redo and not newer and feats_had.get(k, []) == feats:
            return k, out
        feats_had[k] = feats
        src = mine or have(os.path.join(IMAGES, f"{k}-cover")) or have(os.path.join(IMAGES, f"{k}-image"))
        if not src:
            return k, ""
        spine_src = have(os.path.join(IMAGES, f"{k}-spine"))
        try:
            spine = open_picture(spine_src) if spine_src else None
        except Exception:
            spine = None
        try:
            img = gamebox3d.make(open_picture(src), g["title"], logo, store=g.get("store"), spine=spine,
                                 features=[f for f in (g.get("controls") or []) if f in gamebox3d.FEATURES])
            tmp = out + ".tmp.png"
            img.save(tmp, optimize=True)
            os.replace(tmp, out)
            return k, out
        except Exception as e:
            log(f"3D box for {g['title']}: {e}")
            return k, out if os.path.exists(out) else ""

    out = {}
    keys = list(games)
    with ThreadPoolExecutor(4) as pool:
        for n, (k, path) in enumerate(pool.map(one, keys), 1):
            if path:
                out[k] = path
            if n % 50 == 0 or n == len(keys):
                log(f"  3D boxes: {n} of {len(keys)}")
    state["box3d_version"] = gamebox3d.VERSION
    return out


# ---------- gamelist.xml ----------
def sub(game, tag, text):
    if text:
        ET.SubElement(game, tag).text = str(text)


def load_gamelist():
    if os.path.exists(GAMELIST):
        try:
            root = ET.parse(GAMELIST).getroot()
        except ET.ParseError as e:
            raise RuntimeError(f"{GAMELIST} couldn't be read ({e}); it was left as it is")
    else:
        root = ET.Element("gameList")
    if not any((g.findtext("path") or "") == DASHBOARD for g in root.findall("game")):
        try:
            root.insert(0, ET.parse(os.path.join(FILES, "gamelist.xml")).getroot().find("game"))
        except Exception:
            pass
    return root


def pin_first(g):
    sn = g.find("sortname")
    if sn is None:
        sub(g, "sortname", PINNED)
    elif not (sn.text or "").startswith(" "):
        sn.text = PINNED
    n = g.find("name")
    if n is None:
        n = ET.SubElement(g, "name")
    if not (n.text or "").startswith(" "):
        n.text = " " + (n.text or "GeForce NOW").strip()


def place_settings(root):
    """GeForce NOW Settings as the second entry, or gone, as config.json says."""
    on = cfg().get("settings_in_list", True) is not False
    for g in list(root.findall("game")):
        if (g.findtext("path") or "") == SETTINGS_PATH:
            root.remove(g)
    f = os.path.join(ROMS, SETTINGS_FILE)
    if not on:
        for p in (f, os.path.join(IMAGES, "gfn-settings.png")):
            try:
                os.remove(p)
            except OSError:
                pass
        return
    try:
        if not os.path.exists(f):
            write_atomic(f, json.dumps({"open": "settings"}) + "\n")
        icon = os.path.join(IMAGES, "gfn-settings.png")
        if not os.path.exists(icon):
            os.makedirs(IMAGES, exist_ok=True)
            shutil.copyfile(os.path.join(FILES, "gfn-settings-icon.png"), icon)
    except OSError:
        return
    g = ET.Element("game")
    sub(g, "path", SETTINGS_PATH)
    sub(g, "name", SETTINGS_NAME)
    sub(g, "sortname", SETTINGS_NAME)
    sub(g, "desc", "The add-on's settings: stream resolution and frame rate, the controller in "
        "GeForce NOW's menus, which games are listed here, 3D boxes, closing the app with View + Menu, "
        "updates and signing out.\n\n"
        "To hide this entry: GeForce NOW Settings > Show Settings in the game list.")
    sub(g, "image", "./images/gfn-settings.png")
    sub(g, "thumbnail", "./images/gfn-settings.png")
    sub(g, "developer", "GeForce NOW add-on")
    sub(g, "genre", "Settings")
    # right after GeForce NOW itself
    games = root.findall("game")
    at = next((i + 1 for i, x in enumerate(games) if (x.findtext("path") or "") == DASHBOARD), 0)
    root.insert(at, g)


def write_gamelist(root):
    place_settings(root)
    if hasattr(ET, "indent"):
        ET.indent(root, "  ")
    write_atomic(GAMELIST, '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n")


def set_launchsingle(on, state):
    """gfn in Launch Single Game's list: out while games are listed (so picking
    GeForce NOW shows them), back after "off" (only if it was there before)."""
    try:
        lines = open(LS_LIST, encoding="utf-8").read().replace("\r", "").split("\n")
    except Exception:
        return
    has = any(l.strip() == "gfn" for l in lines)
    if not on and has:
        lines = [l for l in lines if l.strip() != "gfn"]
        state["launchsingle_removed"] = True
    elif on and not has and state.get("launchsingle_removed") and cfg().get("single_launch", True) is not False:
        lines = [l for l in lines if l != ""] + ["gfn"]
        state.pop("launchsingle_removed", None)
    else:
        return
    write_atomic(LS_LIST, "\n".join(lines).rstrip("\n") + "\n")


def remove_ours(state, keep=()):
    gone = []
    for k, info in list(state.get("games", {}).items()):
        if k in keep:
            continue
        for f in [info.get("file", "")] + info.get("images", []):
            if f:
                try:
                    os.remove(os.path.join(ROMS, f[2:] if f.startswith("./") else f))
                except OSError:
                    pass
        gone.append(info.get("file", ""))
        del state["games"][k]
    return gone


def sweep_pictures(keep=()):
    n = 0
    try:
        names = os.listdir(IMAGES)
    except OSError:
        return 0
    for f in names:
        m = OUR_PICTURE.match(f)
        if m and m.group(1) not in keep:
            try:
                os.remove(os.path.join(IMAGES, f))
                n += 1
            except OSError:
                pass
    return n


def launch_file(g):
    """What a game's file holds: the launcher reads it to start the game."""
    return json.dumps({"cmsId": g["cms"], "shortName": g.get("short", ""), "parentGameId": g.get("parent", ""),
                       "title": g["title"], "store": store_name(g.get("store"))}, ensure_ascii=False) + "\n"


def list_games(games, boxes, state):
    gone = set(remove_ours(state, keep=set(games)))
    root = load_gamelist()
    old = {}
    ours = {v.get("file") for v in state["games"].values()}
    for g in list(root.findall("game")):
        p = g.findtext("path") or ""
        if p in gone or p in ours:
            old[p] = g
            root.remove(g)
        elif p == DASHBOARD:
            pin_first(g)
    titles = {}
    for g in games.values():
        titles[g["title"].lower()] = titles.get(g["title"].lower(), 0) + 1
    used = {os.path.basename(v.get("file", "")) for v in state["games"].values()}
    for k in sorted(games, key=lambda i: games[i]["title"].lower()):
        g = games[k]
        prev = state["games"].get(k, {})
        store = store_name(g.get("store"))
        # the same game from two stores in your library: the store in its name
        name = g["title"] + (f" ({store})" if titles[g["title"].lower()] > 1 and store else "")
        fname = os.path.basename(prev.get("file", "")) or safe_name(name) + ".gfn"
        if not prev and (fname in used or os.path.exists(os.path.join(ROMS, fname))):
            fname = f"{safe_name(name)} ({k}).gfn"
        used.add(fname)
        with open(os.path.join(ROMS, fname), "w", encoding="utf-8") as f:
            f.write(launch_file(g))
        rel = "./" + fname
        e = ET.SubElement(root, "game")
        sub(e, "path", rel)
        sub(e, "name", name)
        desc = g.get("desc") or f"{g['title']} on GeForce NOW."
        ctl = {"full": "Full controller support.", "partial": "Partial controller support (some parts need a keyboard and mouse).",
               "none": "Keyboard and mouse (no controller support on Steam)."}.get(g.get("pad_support", ""), "")
        sub(e, "desc", desc + ("\n\nPlays on GeForce NOW with no other account." if store == "GeForce NOW" else
                              "\n\nPlays through the publisher's own launcher." if store == "Publisher's launcher" else
                              f"\n\nPlays from your {store} library." if store and store != "Free to play" else "")
            + (f"\n{ctl}" if ctl else ""))
        pics = {}
        for kind in ("image", "cover", "fanart", "marquee"):
            p = have(os.path.join(IMAGES, f"{k}-{kind}"))
            if p:
                pics[kind] = "./images/" + os.path.basename(p)
        if boxes.get(k):
            pics["box3d"] = "./images/" + os.path.basename(boxes[k])
        sub(e, "image", pics.get("box3d") or pics.get("cover") or pics.get("image"))
        sub(e, "thumbnail", pics.get("image") or pics.get("cover"))
        sub(e, "fanart", pics.get("fanart"))
        sub(e, "marquee", pics.get("marquee"))
        lb = g.get("lb") or {}
        try:   # LaunchBox's community rating (out of 5) as EmulationStation's 0-1
            sub(e, "rating", f"{min(5.0, float(lb['rating'])) / 5:.2f}")
        except (KeyError, TypeError, ValueError):
            pass
        rd = re.match(r"^(\d{4})(?:-(\d{2})-(\d{2}))?", str(lb.get("released") or ""))
        if rd:
            sub(e, "releasedate", f"{rd.group(1)}{rd.group(2) or '01'}{rd.group(3) or '01'}T000000")
        sub(e, "players", lb.get("players"))
        sub(e, "developer", g.get("developer"))
        sub(e, "publisher", g.get("publisher"))
        sub(e, "genre", g.get("genre"))
        before = old.get(rel)
        for t in KEEP_TAGS:
            v = before.findtext(t) if before is not None else None
            if v:
                sub(e, t, v)
        # kid-friendly from LaunchBox's ESRB rating (E and E10+), unless set in EmulationStation
        esrb = str(lb.get("esrb") or "").upper()
        if e.find("kidgame") is None and esrb and not esrb.startswith("RP"):
            sub(e, "kidgame", "true" if esrb.startswith("E") else "false")
        state["games"][k] = {"file": rel, "title": name, "images": list(pics.values())}
    write_gamelist(root)


def reload_es():
    """EmulationStation shows the new list now, unless the app is open (its
    launcher asks for the reload when it closes)."""
    if app_running():
        return
    try:
        urllib.request.urlopen(RELOAD_URL, timeout=5).read()
        try:
            os.remove(CHANGED)
        except OSError:
            pass
    except Exception:
        pass


def app_running():
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                c = f.read()
        except OSError:
            continue
        if b"gfn/app-profile" in c and b"--type=" not in c:
            return True
    return False


# ---------- the run ----------
def turn_off(state):
    remove_ours(state)
    root = load_gamelist()
    for g in list(root.findall("game")):
        if (g.findtext("path") or "") not in (DASHBOARD, SETTINGS_PATH):
            root.remove(g)
        else:
            pin_first(g)
    for f in os.listdir(ROMS):
        if f.lower().endswith(".gfn") and "./" + f not in (DASHBOARD, SETTINGS_PATH):
            try:
                os.remove(os.path.join(ROMS, f))
            except OSError:
                pass
    write_gamelist(root)
    sweep_pictures()
    set_launchsingle(True, state)
    state.update(mode="off", count=0, synced=time.time())
    write_atomic(STATE, json.dumps(state, indent=2) + "\n")
    open(CHANGED, "w").write("off\n")
    log("Game list off: just GeForce NOW itself in the list.")


def main():
    args = sys.argv[1:]
    c = cfg()
    mode = next((a for a in args if a in MODES), None) or str(c.get("game_list", "library"))
    if mode not in MODES:
        mode = "library"
    state = read_json(STATE, {})
    state.setdefault("games", {})
    os.makedirs(IMAGES, exist_ok=True)
    if "--settings-entry" in args:
        # just the Settings entry (shown or hidden), the rest as it is
        write_gamelist(load_gamelist())
        open(CHANGED, "w").write("settings\n")
        reload_es()
        return 0
    if "--if-due" in args:
        days = float(c.get("game_list_refresh_days", 3) or 3)
        # your library: each time the app closes (it's read from the app's own
        # pages, so it's quick); every game: every few days
        picks = os.path.getmtime(PICKED) if os.path.exists(PICKED) else 0
        due = state.get("mode") != mode or mode in ("library", "library_free", "library_nvidia", "library_nvidia_free", "picked") or picks > state.get("synced", 0) \
            or time.time() - state.get("synced", 0) > days * 86400
        if not due:
            return 0
    if mode == "off":
        turn_off(state)
        reload_es()
        return 0

    want3d = c.get("game_list_3d", True) is not False
    if mode in ("library", "library_free", "library_nvidia", "library_nvidia_free"):
        games, read, found = library_games()
        if not found:
            log("Your GeForce NOW library: the app hasn't noted any pages of games yet. Open GeForce NOW, sign in and "
                "go to your Library once, then update the list again.")
        elif not games:
            log(f"Your GeForce NOW library: no games found on the pages the app noted ({read} looked at). In GeForce NOW, "
                "link your stores (Settings > Connections) and open your Library once, then update the list again.")
        else:
            log(f"Your GeForce NOW library: {len(games)} games (from {read} pages).")
        enrich(games, c)
        if mode == "library_nvidia_free":
            own = nvidia_free_games(c)
            log(f"{len(games)} in your library, plus {len([k for k in own if k not in games])} NVIDIA only free-to-play games.")
            for k, g in own.items():
                games.setdefault(k, g)
        if mode == "library_nvidia":
            own = no_account_games(c)
            log(f"{len(games)} in your library, plus {len([k for k in own if k not in games])} games needing no other account.")
            for k, g in own.items():
                games.setdefault(k, g)
        if mode == "library_free":
            free = free_games(c)
            log(f"{len(games)} in your library, plus {len([k for k in free if k not in games])} free-to-play games.")
            for k, g in free.items():
                games.setdefault(k, g)
        if not games and not os.path.exists(PICKED) and state.get("mode") == mode and state.get("count"):
            log("  keeping the games already listed")
            return 0
    elif mode == "picked":
        games = {}
    elif mode == "nvidia_free":
        log("Reading NVIDIA's game catalog for the NVIDIA only free-to-play games...")
        games = nvidia_free_games(c)
    elif mode == "nvidia":
        log("Reading NVIDIA's game catalog for the games needing no other account...")
        games = no_account_games(c)
        if not games:
            log("  no such games found in NVIDIA's catalog (the store names above show what it has)")
    elif mode == "free":
        log("Reading NVIDIA's game catalog for the free-to-play games...")
        games = free_games(c)
        if not games:
            raise RuntimeError("no free-to-play games found in NVIDIA's catalog")
    else:
        log("Reading NVIDIA's game catalog (every GeForce NOW game; this takes a while)...")
        games = all_games(c)
        if not games:
            raise RuntimeError("NVIDIA's game catalog came back empty")
    # the games you picked: in every list but "off"
    picks = picked_games()
    if picks:
        new = [k for k in picks if k not in games]
        log(f"Games you picked: {len(picks)}" + (f" ({len(new)} not already listed)" if mode != "picked" else ""))
        for k, g in picks.items():
            games.setdefault(k, g)
        enrich(games, c)
    elif mode == "picked":
        log("No picked games yet: in GeForce NOW, press LB + RB + LT + RT (or F8) on a game to add it.")
    log(f"{len(games)} games ({mode}).")
    if games:
        from_pages(games)
        add_launchbox(games, c)
        share_between_stores(games)
        try:
            steam_ids(games)
        except Exception as e:
            log(f"  Steam's store couldn't be searched ({e})")
        fix_stores(games)
        # NVIDIA named no store, and Steam sells a game of exactly that name
        # (Caliber): it plays through Steam
        for g in games.values():
            if not str(g.get("store") or "").strip() and str(g.get("steam") or "").isdigit():
                g["store"] = "STEAM"
        if c.get("control_badges", True) is not False:
            try:
                steam_controls(games)
            except Exception as e:
                log(f"  Steam's controller information couldn't be read ({e})")
            share_between_stores(games)

    # the games first, with the pictures already here; then the pictures
    old_boxes = {k: os.path.join(IMAGES, f"{k}-box3d.png") for k in games
                 if want3d and os.path.exists(os.path.join(IMAGES, f"{k}-box3d.png"))}
    list_games(games, old_boxes, state)
    # with games listed, picking GeForce NOW shows them (no single launch)
    set_launchsingle(not games, state)
    state.update(mode=mode, count=len(games))
    write_atomic(STATE, json.dumps(state, indent=2) + "\n")
    open(CHANGED, "w").write(mode + "\n")
    reload_es()

    sg = sgdb.SGDB(FILES, c, log)
    # a new art order, or SteamGridDB just turned on (a key set): pictures again
    order = f"{PICTURE_ORDER}{'+sgdb' if sg.on() else ''}"
    if state.get("picture_order") != order:
        for f in os.listdir(IMAGES):
            if re.match(r"^\d+-(image|cover|marquee|fanart|spine)\.", f):
                try:
                    os.remove(os.path.join(IMAGES, f))
                except OSError:
                    pass
        state["picture_order"] = order
    if sg.on():
        log("Asking SteamGridDB for the pictures NVIDIA doesn't have...")
    jobs = picture_jobs(games, want3d, light=(mode == "all"), sg=sg)
    if sg.on():
        sg.save()
        log(f"  SteamGridDB: {sg.calls} lookups")
    if jobs:
        log(f"Getting the pictures ({len(jobs)})...")
    with ThreadPoolExecutor(8) as pool:
        for n, _ in enumerate(pool.map(fetch_image, jobs), 1):
            if n % 100 == 0 or n == len(jobs):
                log(f"  pictures: {n} of {len(jobs)}")
    boxes = make_boxes(games, state) if want3d else {}
    list_games(games, boxes, state)
    if not want3d:
        for f in os.listdir(IMAGES):
            if f.endswith("-box3d.png") or re.match(r"^\d+-cover\.", f):
                try:
                    os.remove(os.path.join(IMAGES, f))
                except OSError:
                    pass
        state.pop("box3d_version", None)
    sweep_pictures(keep=set(games))
    state.update(mode=mode, count=len(games), synced=time.time(), box3d=bool(boxes))
    write_atomic(STATE, json.dumps(state, indent=2) + "\n")
    open(CHANGED, "w").write(mode + "\n")
    log(f"Done: {len(games)} games in the GeForce NOW list" + (" with 3D boxes." if boxes else "."))
    reload_es()
    return 0


def locked():
    try:
        lock = open(LOCK, "w")
    except OSError:
        return None
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("Another game list update is running: waiting for it...")
        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


if __name__ == "__main__":
    try:
        _lock = locked()
        sys.exit(main())
    except Exception as e:
        log(f"Couldn't update the game list: {e}")
        sys.exit(1)
