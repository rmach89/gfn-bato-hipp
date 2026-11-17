#!/usr/bin/env python3
"""Gets the GeForce NOW sign-in window's own browser engine (Electron) ready:
the same engine Xbox Cloud Gaming and Amazon Luna use, set up the same way,
but its own copy, so GeForce NOW doesn't depend on either add-on.

  Signin-Engine.py           ready it (prints the path of the engine to run)
  Signin-Engine.py --update  get a newer engine, if there is one (the one
                             you have keeps working until the new one is
                             downloaded and checked)
  Signin-Engine.py --version say which engine version is here
  Signin-Engine.py --remove  delete it (it's set up again the next time it's needed)

Electron comes from its official GitHub releases (about 100 MB, checked
against Electron's published SHA-256 checksums): the newest version, or the
one in config.json's "electron_version". The installer runs this, so it's
ready before you first sign in. ("sign_in_engine_download": false stops it
from downloading.) It's an engine for this one window, not a web browser:
the window opens nothing but NVIDIA's sign-in pages and closes itself when
you're signed in.
"""
import hashlib, json, os, platform, shutil, stat, sys, tempfile, urllib.request, zipfile

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
RUNTIME = os.path.join(FILES, "signin-runtime")
APP = os.path.join(FILES, "signin-app")
OFFICIAL = "https://github.com/electron/electron/releases/download/"
UA = "gfn-signin-engine/1.0"


def say(msg):
    print(msg, file=sys.stderr, flush=True)


def get(url, accept="application/octet-stream"):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept}), timeout=60)


def put_app(runtime):
    """The sign-in window as the engine's app (resources/app); any other app out of the way."""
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


def current():
    try:
        with open(os.path.join(RUNTIME, ".signin-from.json")) as f:
            return json.load(f).get("downloaded", "")
    except Exception:
        return ""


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
        raise RuntimeError(f"only {free_mb} MB free; the sign-in window's engine needs about 400 MB for a moment")
    version = version or wanted()
    name = f"electron-{version}-linux-{arch()}.zip"
    base = f"{OFFICIAL}{version}/"
    with get(base + "SHASUMS256.txt", "text/plain") as r:
        sums = r.read().decode()
    expected = next((l.split()[0].lower() for l in sums.splitlines() if len(l.split()) == 2 and l.split()[1].lstrip("*") == name), None)
    if not expected:
        raise RuntimeError(f"{name} isn't in Electron's checksums")
    tmpdir = tempfile.mkdtemp(prefix="signin-", dir=FILES)
    try:
        zpath = os.path.join(tmpdir, name)
        h = hashlib.sha256()
        say(f"Downloading the browser engine for the sign-in window (Electron {version}, about 100 MB)...")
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
        with open(os.path.join(RUNTIME, ".signin-from.json"), "w") as f:
            json.dump({"downloaded": version}, f)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main():
    if "--version" in sys.argv[1:]:
        v = current()
        print(v or "none")
        return 0 if v else 1
    if "--update" in sys.argv[1:]:
        have, want = current(), wanted()
        if have and have == want:
            say(f"The sign-in window's engine is up to date (Electron {have}).")
            return 0
        say(f"Updating the sign-in window's engine: {have or 'none'} -> {want}")
        download(want)
        say(f"The sign-in window's engine is now Electron {want}.")
        return 0
    if "--remove" in sys.argv[1:]:
        shutil.rmtree(RUNTIME, ignore_errors=True)
        say("Removed the sign-in window's browser engine.")
        return 0
    exe = os.path.join(RUNTIME, "electron")
    if os.path.isfile(exe):
        put_app(RUNTIME)   # the sign-in window as this version has it
    else:
        try:
            allow = json.load(open(os.path.join(FILES, "config.json"))).get("sign_in_engine_download", True) is not False
        except Exception:
            allow = False
        if not allow:
            raise RuntimeError("its engine isn't here, and downloading it is turned off "
                               "(\"sign_in_engine_download\": false in config.json)")
        download()
    print(exe)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        say(f"The sign-in window couldn't be set up: {e}")
        sys.exit(1)
