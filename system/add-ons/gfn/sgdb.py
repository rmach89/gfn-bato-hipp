"""SteamGridDB (steamgriddb.com): fan-made game art, for the games whose
pictures NVIDIA doesn't have. Between NVIDIA's own and LaunchBox's.

It needs a free SteamGridDB API key (steamgriddb.com > Preferences > API),
"steamgriddb_api_key" in config.json (GeForce NOW Settings > SteamGridDB key).
Without one, nothing is asked of SteamGridDB.

A game is found by its Steam app id when NVIDIA gives one, else by name.
What's found is kept in sgdb-cache.json (30 days; "nothing" 7 days), so the
same game isn't asked about every time the list is updated.

Kinds: "grid" (a tall cover, 600x900 and alike), "hero" (wide background art),
"logo" (the game's logo, transparent).
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

BASE = os.environ.get("GFN_SGDB_URL", "https://www.steamgriddb.com/api/v2")
UA = "gfn-batocera-hippos (GeForce NOW add-on)"
KEEP, KEEP_NONE = 30 * 86400, 7 * 86400
FILTERS = {"types": "static", "nsfw": "false", "humor": "false", "epilepsy": "false"}
GRID_SIZES = "600x900,342x482,660x930"


def api_key(c):
    k = str(c.get("steamgriddb_api_key") or "").strip()
    return k if re.fullmatch(r"[A-Za-z0-9]{16,64}", k) else ""


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


class SGDB:
    def __init__(self, files, c, log):
        self.key = api_key(c)
        self.log = log
        self.path = os.path.join(files, "sgdb-cache.json")
        self.cache = {}
        self.calls = 0
        self.dead = False          # the key was refused: stop asking
        try:
            with open(self.path) as f:
                self.cache = json.load(f)
        except Exception:
            self.cache = {}

    def on(self):
        return bool(self.key) and not self.dead

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.cache, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _get(self, path, params=None):
        if self.dead:
            return None
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self.key, "User-Agent": UA,
                                                   "Accept": "application/json"})
        self.calls += 1
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                self.dead = True
                self.log("  SteamGridDB refused the API key: check it in GeForce NOW Settings")
            return None           # 404: nothing for that game
        except Exception:
            return None
        return data.get("data") if isinstance(data, dict) and data.get("success") else None

    def _game_id(self, title):
        """SteamGridDB's own id for a game, by its name."""
        found = self._get("/search/autocomplete/" + urllib.parse.quote(str(title), safe="")) or []
        want = _norm(title)
        for g in found:
            if _norm(g.get("name")) == want:
                return g.get("id")
        # close enough: the first that starts the same way (a subtitle more or less)
        for g in found:
            n = _norm(g.get("name"))
            if n and want and (n.startswith(want) or want.startswith(n)) and min(len(n), len(want)) >= 6:
                return g.get("id")
        return None

    @staticmethod
    def _best(images, prefer_png=False):
        imgs = [i for i in images or [] if i.get("url")]
        if prefer_png:
            imgs.sort(key=lambda i: 0 if str(i.get("url")).lower().endswith(".png") else 1)
        return imgs[0]["url"] if imgs else None   # SteamGridDB lists the best-voted first

    def art(self, cms, title, steam_id=None):
        """{"grid": url, "hero": url, "logo": url} (any may be missing)."""
        if not self.on():
            return {}
        hit = self.cache.get(str(cms))
        if hit and time.time() - hit.get("t", 0) < (KEEP if hit.get("art") else KEEP_NONE):
            return hit.get("art") or {}
        if steam_id:
            where = f"steam/{steam_id}"
        else:
            gid = self._game_id(title)
            where = f"game/{gid}" if gid else None
        art = {}
        if where:
            g = self._best(self._get(f"/grids/{where}", dict(FILTERS, dimensions=GRID_SIZES)))
            h = self._best(self._get(f"/heroes/{where}", FILTERS))
            lg = self._best(self._get(f"/logos/{where}", FILTERS), prefer_png=True)
            if steam_id and not (g or h or lg):
                # not under that Steam id: try the name
                gid = self._game_id(title)
                if gid:
                    where = f"game/{gid}"
                    g = self._best(self._get(f"/grids/{where}", dict(FILTERS, dimensions=GRID_SIZES)))
                    h = self._best(self._get(f"/heroes/{where}", FILTERS))
                    lg = self._best(self._get(f"/logos/{where}", FILTERS), prefer_png=True)
            art = {k: v for k, v in (("grid", g), ("hero", h), ("logo", lg)) if v}
        if not self.dead:
            self.cache[str(cms)] = {"t": int(time.time()), "art": art}
        return art


def check_key(key):
    """(ok, words) for a key, asking SteamGridDB about one well-known game."""
    s = SGDB.__new__(SGDB)
    s.key, s.dead, s.calls, s.log = key, False, 0, (lambda m: None)
    req = urllib.request.Request(BASE + "/grids/steam/570?" + urllib.parse.urlencode(FILTERS),
                                 headers={"Authorization": "Bearer " + key, "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ok = json.loads(r.read().decode()).get("success")
        return (True, "SteamGridDB accepted the key.") if ok else (False, "SteamGridDB didn't accept the key.")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, "SteamGridDB refused the key: check it on steamgriddb.com > Preferences > API."
        return False, f"SteamGridDB answered {e.code}; the key is kept and tried at the next update."
    except Exception as e:
        return False, f"Couldn't reach SteamGridDB ({e.__class__.__name__}); the key is kept and tried later."
