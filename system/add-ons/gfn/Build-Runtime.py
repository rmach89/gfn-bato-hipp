#!/usr/bin/env python3
"""Gets the GeForce NOW app's browser engine (Electron) ready: the same
engine Xbox Cloud Gaming and Amazon Luna use.

If one is already on the machine (Xbox Cloud Gaming's or Luna's, on Batocera
and HippOS alike, or an Electron installed on the system), it's used as it
is, whatever its version: nothing is downloaded. The app gets its own folder
made of hard links to that copy's files (no extra space, and it keeps
working if that add-on updates or is removed), with its own app inside, so
the other add-on's app isn't touched. Only when there's no Electron on the
machine is one downloaded.

  Build-Runtime.py           ready it (prints the path of the engine to run)
  Build-Runtime.py --update  shared: use the copy that's there now (Xbox
                             Cloud Gaming / Luna keep it up to date);
                             downloaded: get a newer one, if there is one
  Build-Runtime.py --check   print {"have", "latest", "shared"} as JSON
  Build-Runtime.py --version say which engine version is here
  Build-Runtime.py --remove  delete it (it's set up again the next time it's needed)

Electron comes from its official GitHub releases (about 100 MB, checked
against Electron's published SHA-256 checksums): the newest version, or the
one in config.json's "electron_version". The installer runs this, so it's
ready before GeForce NOW first opens. ("engine_download": false stops it
from downloading.) It's an engine for this one app, not a web browser: the
app opens nothing but GeForce NOW and the sign-in services NVIDIA offers.
"""
import hashlib, json, os, platform, shutil, stat, sys, tempfile, urllib.request, zipfile

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
RUNTIME = os.path.join(FILES, "runtime")
APP = os.path.join(FILES, "app")
OFFICIAL = "https://github.com/electron/electron/releases/download/"
UA = "gfn-bato-hipp/2.0"
STAMP = ".engine-from.json"

# Electron copies that may already be on the machine (the same folders on
# Batocera and HippOS). GFN_SHARED_ENGINES (folders, ':'-separated) replaces
# the list, for testing.
SHARED = [("Xbox Cloud Gaming", "/userdata/system/add-ons/xcloud/runtime"),
          ("Amazon Luna", "/userdata/system/add-ons/luna/runtime")]
# what isn't shared: the other add-on's own app and notes
NOT_SHARED = {os.path.join("resources", "app"), os.path.join("resources", "app.asar"),
              os.path.join("resources", "default_app.asar"), ".built-from.json", ".signin-from.json", STAMP}


def say(msg):
    print(msg, file=sys.stderr, flush=True)


def get(url, accept="application/octet-stream"):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept}), timeout=60)


def put_app(runtime):
    """The GeForce NOW app as the engine's app (resources/app); any other app out of the way."""
    res = os.path.join(runtime, "resources")
    os.makedirs(res, exist_ok=True)
    for name in ("app.asar", "default_app.asar", "app"):
        p = os.path.join(res, name)
        if os.path.islink(p) or os.path.isfile(p):
            os.remove(p)
        elif os.path.isdir(p):
            shutil.rmtree(p)
    shutil.copytree(APP, os.path.join(res, "app"))


def arch():
    m = platform.machine().lower()
    return {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(m) or ("armv7l" if m.startswith("armv7") else m)


def stamp():
    try:
        with open(os.path.join(RUNTIME, STAMP)) as f:
            return json.load(f)
    except Exception:
        return {}


def current():
    st = stamp()
    return st.get("downloaded") or st.get("electron", "")


def version_of(folder):
    """An Electron folder's version: its own "version" file, else the add-on's notes."""
    try:
        with open(os.path.join(folder, "version")) as f:
            v = f.read().strip()
            if v:
                return v if v.startswith("v") else "v" + v
    except Exception:
        pass
    try:
        with open(os.path.join(folder, ".built-from.json")) as f:
            v = str(json.load(f).get("electron", "")).strip()
            return (v if v.startswith("v") else "v" + v) if v else ""
    except Exception:
        return ""


def vkey(v):
    out = []
    for part in v.lstrip("v").split("-")[0].split("."):
        out.append(int(part) if part.isdigit() else 0)
    return out


def candidates():
    if os.environ.get("GFN_SHARED_ENGINES") is not None:
        found = [(os.path.basename(os.path.dirname(d.rstrip("/"))) or d, d)
                 for d in os.environ["GFN_SHARED_ENGINES"].split(":") if d]
    else:
        found = list(SHARED)
        for name in ("electron",) + tuple(f"electron{n}" for n in range(45, 19, -1)):
            exe = shutil.which(name)
            if exe:   # an Electron installed on the system (its folder, not a wrapper script)
                d = os.path.dirname(os.path.realpath(exe))
                if os.path.isdir(os.path.join(d, "resources")):
                    found.append((f"the system's {name}", d))
    return found


def find_shared():
    """The newest Electron already on the machine: (label, folder, version) or None."""
    best = None
    for label, d in candidates():
        exe = os.path.join(d, "electron")
        if os.path.realpath(d) == os.path.realpath(RUNTIME) or not (os.path.isfile(exe) and os.access(exe, os.X_OK)):
            continue
        if not os.path.isdir(os.path.join(d, "resources")):
            continue
        v = version_of(d)
        if best is None or vkey(v) > vkey(best[2]):
            best = (label, d, v)
    return best


def share(label, src, version):
    """The app's engine folder made from an Electron already here: hard links
    (no extra space; it keeps working if the other copy is updated or removed),
    else links for its data files and a copy of the engine itself, plus our app."""
    tmpdir = tempfile.mkdtemp(prefix="engine-", dir=FILES)
    out = os.path.join(tmpdir, "runtime")
    linked_only = True
    try:
        for root, dirs, files in os.walk(src):
            rel = os.path.relpath(root, src)
            if rel != "." and (rel in NOT_SHARED or rel.startswith(os.path.join("resources", "app") + os.sep)):
                dirs[:] = []
                continue
            os.makedirs(os.path.join(out, rel), exist_ok=True)
            for name in list(dirs):
                p = os.path.join(root, name)
                if os.path.islink(p):   # keep links inside the copy as links
                    os.symlink(os.readlink(p), os.path.normpath(os.path.join(out, rel, name)))
                    dirs.remove(name)
            for name in files:
                r = os.path.normpath(os.path.join(rel, name))
                if r in NOT_SHARED:
                    continue
                a, b = os.path.join(root, name), os.path.join(out, r)
                if os.path.islink(a):
                    os.symlink(os.readlink(a), b)
                    continue
                try:
                    os.link(a, b)
                except OSError:
                    linked_only = False
                    if r == "electron":   # the engine finds its files next to itself: a real file
                        shutil.copy2(a, b)
                    else:
                        os.symlink(os.path.realpath(a), b)
        exe = os.path.join(out, "electron")
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        put_app(out)
        with open(os.path.join(out, STAMP), "w") as f:
            json.dump({"electron": version, "shared": label, "from": src, "hardlinks": linked_only}, f)
        shutil.rmtree(RUNTIME, ignore_errors=True)
        os.rename(out, RUNTIME)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    say(f"GeForce NOW uses the engine that's already here ({label}'s Electron {version or '?'}): nothing downloaded.")


def broken():
    """A shared folder that leans on links whose source is gone."""
    st = stamp()
    if not st.get("from") or st.get("hardlinks", True):
        return False
    return not os.path.isfile(os.path.join(st["from"], "electron"))


def wanted():
    """The version to have: config.json's "electron_version", else the newest."""
    version = ""
    try:   # the version config.json asks for (the same setting as Xbox Cloud Gaming's and Luna's)
        version = str(json.load(open(os.path.join(FILES, "config.json"))).get("electron_version", "")).strip()
    except Exception:
        pass
    if version:
        version = version if version.startswith("v") else "v" + version
    else:
        with get("https://api.github.com/repos/electron/electron/releases/latest", "application/vnd.github+json") as r:
            version = json.loads(r.read().decode())["tag_name"]
    return version


def download(version=None):
    free_mb = shutil.disk_usage(FILES).free // (1 << 20)
    if free_mb < 400:
        raise RuntimeError(f"only {free_mb} MB free; the engine needs about 400 MB for a moment")
    version = version or wanted()
    name = f"electron-{version}-linux-{arch()}.zip"
    base = f"{OFFICIAL}{version}/"
    with get(base + "SHASUMS256.txt", "text/plain") as r:
        sums = r.read().decode()
    expected = next((l.split()[0].lower() for l in sums.splitlines() if len(l.split()) == 2 and l.split()[1].lstrip("*") == name), None)
    if not expected:
        raise RuntimeError(f"{name} isn't in Electron's checksums")
    tmpdir = tempfile.mkdtemp(prefix="engine-", dir=FILES)
    try:
        zpath = os.path.join(tmpdir, name)
        h = hashlib.sha256()
        say(f"Downloading the browser engine for GeForce NOW (Electron {version}, about 100 MB)...")
        with get(base + name) as r, open(zpath, "wb") as f:
            total, done, step = int(r.headers.get("Content-Length") or 0), 0, 0
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b); h.update(b); done += len(b)
                if total and done * 10 // total > step:
                    step = done * 10 // total
                    say(f"  {step * 10}%")
        if h.hexdigest().lower() != expected:
            raise RuntimeError("the download didn't match Electron's checksum; nothing was changed")
        out = os.path.join(tmpdir, "runtime")
        real_out = os.path.realpath(out)
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                target = os.path.realpath(os.path.join(out, info.filename))
                if not (target == real_out or target.startswith(real_out + os.sep)):
                    raise RuntimeError("unsafe path in the Electron download")
                z.extract(info, out)
                mode = (info.external_attr >> 16) & 0o777
                if mode:
                    os.chmod(target, mode)
        os.remove(zpath)
        exe = os.path.join(out, "electron")
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        put_app(out)
        shutil.rmtree(RUNTIME, ignore_errors=True)
        os.rename(out, RUNTIME)
        with open(os.path.join(RUNTIME, STAMP), "w") as f:
            json.dump({"downloaded": version}, f)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    if "--version" in sys.argv[1:]:
        v, label = current(), stamp().get("shared")
        print((f"{v} (shared with {label})" if label else v) if v else "none")
        return 0 if v else 1
    if "--check" in sys.argv[1:]:
        found = find_shared()
        out = {"have": current(), "shared": stamp().get("shared", "")}
        if found:
            out["latest"], out["shared_now"] = found[2], found[0]
        else:
            try:
                out["latest"] = wanted()
            except Exception as e:
                out["error"] = str(e)
        print(json.dumps(out))
        return 0
    if "--update" in sys.argv[1:]:
        found = find_shared()
        if found:
            label, src, v = found
            st = stamp()
            if st.get("from") == src and current() == v and os.path.isfile(os.path.join(RUNTIME, "electron")):
                say(f"GeForce NOW uses {label}'s engine (Electron {v}), the newest one here. "
                    f"{label} keeps it up to date.")
            else:
                share(label, src, v)
            return 0
        have, want = current(), wanted()
        if have and have == want:
            say(f"GeForce NOW's engine is up to date (Electron {have}).")
            return 0
        say(f"Updating GeForce NOW's engine: {have or 'none'} -> {want}")
        download(want)
        say(f"GeForce NOW's engine is now Electron {want}.")
        return 0
    if "--remove" in sys.argv[1:]:
        shutil.rmtree(RUNTIME, ignore_errors=True)
        say("Removed GeForce NOW's browser engine.")
        return 0
    exe = os.path.join(RUNTIME, "electron")
    found = find_shared()
    st = stamp()
    if found and (not os.path.isfile(exe) or broken() or st.get("from") != found[1] or current() != found[2]):
        # an Electron is already here (or the one shared has changed): use it as it is
        share(*found)
    elif os.path.isfile(exe) and not broken():
        put_app(RUNTIME)   # the app as this version has it
    else:
        try:
            c = json.load(open(os.path.join(FILES, "config.json")))
            allow = c.get("engine_download", c.get("sign_in_engine_download", True)) is not False
        except Exception:
            allow = False
        if not allow:
            raise RuntimeError("its engine isn't here, and downloading it is turned off "
                               "(\"engine_download\": false in config.json)")
        download()
    print(exe)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        say(f"GeForce NOW's engine couldn't be set up: {e}")
        sys.exit(1)
