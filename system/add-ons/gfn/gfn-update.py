#!/usr/bin/env python3
"""GeForce NOW Settings > Updates: the add-on and its engine, in one press
(the way Xbox Cloud Gaming's Updates works).

  gfn-update.py            check, and get whatever is newer
  gfn-update.py --check    only say what's there (JSON on the last line)
  gfn-update.py --apply    install an add-on update downloaded while the app
                           was open (Launch-GeForceNOW.sh runs this after it closes)

- The add-on: the version on the main branch of the add-on's GitHub
  repository (config.json's "version"; installed pinned to a tag with
  GFN_TAG, that tag). When it's newer, GitHub's packed copy of the branch
  is downloaded, unpacked and checked, and its own installer is run, which
  keeps config.json, your NVIDIA sign-in and your picked games, and also
  brings the newest engine. If GeForce NOW is open meanwhile, it's
  installed when the app closes.
- The engine (Electron), when only it is newer: Build-Runtime.py --update
  (shared with Xbox Cloud Gaming or Luna: their newer copy; else Electron's
  official download, checked against its published checksums).
Anything that fails leaves everything as it was; each step is printed and
also written to gfn-install.log.
"""
import json, os, re, shutil, subprocess, sys, tarfile, tempfile, time, urllib.request

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
LOG = os.environ.get("GFN_INSTALL_LOG", "/userdata/system/logs/gfn-install.log")
REPO = os.environ.get("GFN_REPO", "rmach89/gfn-bato-hipp")
STAGED = os.path.join(FILES, "update-staged")
UA = "gfn-bato-hipp-updater"


QUIET = "--check" in sys.argv[1:]   # Settings asks quietly when it opens: nothing logged


def say(msg):
    if QUIET:
        return
    print(msg, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  updates: " + msg + "\n")
    except OSError:
        pass


def ref():
    """('tag', 'v2.0.0') when installed pinned to a tag, else ('heads', branch)."""
    try:
        with open(os.path.join(FILES, "update-ref")) as f:
            m = re.match(r"tag\s+([\w.-]+)", f.read())
            if m:
                return "tags", m.group(1)
    except OSError:
        pass
    return "heads", os.environ.get("GFN_BRANCH", "main")


def version_here():
    try:
        with open(os.path.join(FILES, "config.json")) as f:
            return str(json.load(f).get("version", "0")).strip()
    except Exception:
        return "0"


def vkey(v):
    return [int(x) if x.isdigit() else 0 for x in str(v).lstrip("v").split("-")[0].split(".")][:3]


def newer(a, b):
    return vkey(a) > vkey(b)


def get(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"}), timeout=timeout)


def latest():
    kind, name = ref()
    url = os.environ.get("GFN_VERSION_URL") or f"https://raw.githubusercontent.com/{REPO}/{name}/system/add-ons/gfn/config.json"
    with get(url + ("&" if "?" in url else "?") + f"t={int(time.time())}") as r:
        v = str(json.loads(r.read().decode()).get("version", "")).strip()
    if not re.match(r"^\d+\.\d+\.\d+", v):
        raise RuntimeError("the repository's config.json has no version")
    return v


def app_running():
    """Is GeForce NOW open (our engine running the app)?"""
    rt = os.path.realpath(os.path.join(FILES, "runtime"))
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            exe = os.path.realpath(os.readlink(f"/proc/{pid}/exe"))
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                argv = f.read().split(b"\0")
        except OSError:
            continue
        if exe.startswith(rt + os.sep) and not any(a.startswith(b"--type=") for a in argv):
            return True
    return False


def engine_check():
    try:
        out = subprocess.run([sys.executable, os.path.join(FILES, "Build-Runtime.py"), "--check"],
                             capture_output=True, text=True, timeout=60, env=dict(os.environ, GFN_HOME=FILES)).stdout
        return json.loads(out.strip().splitlines()[-1])
    except Exception as e:
        return {"error": str(e)}


def download_package(version):
    kind, name = ref()
    url = os.environ.get("GFN_ARCHIVE_URL") or f"https://codeload.github.com/{REPO}/tar.gz/refs/{kind}/{name}"
    work = tempfile.mkdtemp(prefix=".gfn-update-", dir=os.path.dirname(FILES.rstrip("/")) or "/tmp")
    try:
        tgz = os.path.join(work, "gfn.tar.gz")
        say(f"downloading v{version} from github.com/{REPO} ({name})...")
        with get(url, timeout=300) as r, open(tgz, "wb") as f:
            done, step = 0, 0
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                done += len(b)
                if done >> 22 > step:   # every 4 MB
                    step = done >> 22
                    print(f"  {done >> 20} MB", flush=True)
        out = os.path.realpath(os.path.join(work, "x"))
        with tarfile.open(tgz) as t:
            for m in t.getmembers():
                if m.issym() or m.islnk() or m.isdev():
                    continue
                target = os.path.realpath(os.path.join(out, m.name))
                if not (target == out or target.startswith(out + os.sep)):
                    raise RuntimeError("unsafe path in the download")
                t.extract(m, out)
        os.remove(tgz)
        pkg = next((os.path.join(out, d) for d in os.listdir(out) if os.path.isfile(os.path.join(out, d, "install.sh"))), "")
        cfgp = os.path.join(pkg, "system/add-ons/gfn/config.json")
        if not pkg or not os.path.isfile(os.path.join(pkg, "system/add-ons/gfn/app/main.js")) or not os.path.isfile(cfgp):
            raise RuntimeError("the download didn't look like the GeForce NOW add-on")
        got = str(json.load(open(cfgp)).get("version", ""))
        if newer(version, got):
            raise RuntimeError(f"the download holds v{got or '?'}, not v{version}")
        shutil.rmtree(STAGED, ignore_errors=True)
        shutil.move(pkg, STAGED)
        with open(os.path.join(STAGED, ".ready"), "w") as f:
            f.write(got + "\n")
        return got
    finally:
        shutil.rmtree(work, ignore_errors=True)


def apply():
    """Run the downloaded version's installer (settings, sign-in and picked games are kept)."""
    try:
        v = open(os.path.join(STAGED, ".ready")).read().strip()
    except OSError:
        return 0
    work = STAGED + ".installing"
    shutil.rmtree(work, ignore_errors=True)
    os.rename(STAGED, work)   # out of the add-on's folder while its installer copies into it
    kind, name = ref()
    say(f"installing v{v} (your settings, sign-in and picked games are kept)...")
    env = dict(os.environ, GFN_NO_UPDATE_CHECK="1", GFN_UPDATE="no")
    if kind == "tags":
        env["GFN_TAG"] = name
    if os.path.isfile("/userdata/system/launchsingle.systems") and \
            re.search(r"^\s*gfn\s*$", open("/userdata/system/launchsingle.systems").read(), re.M):
        env["GFN_SINGLE_LAUNCH"] = "yes"
    else:
        env.setdefault("GFN_SINGLE_LAUNCH", "no")
    rc = subprocess.run(["bash", os.path.join(work, "install.sh")], stdin=subprocess.DEVNULL, env=env).returncode
    shutil.rmtree(work, ignore_errors=True)
    say(f"v{v} installed" if rc == 0 else f"the v{v} installer stopped with an error ({rc}); see gfn-install.log")
    return rc


def main():
    # installed from BUA (Batocera Unofficial Add-ons): BUA's Updater updates
    # it, so the add-on doesn't update itself (two updaters would fight)
    if os.path.exists(os.path.join(FILES, "installed-by-bua")):
        if "--apply" in sys.argv[1:]:
            shutil.rmtree(STAGED, ignore_errors=True)
        if "--check" in sys.argv[1:]:
            print(json.dumps({"bua": True}))
        else:
            say("Installed from BUA: BUA's Updater updates GeForce NOW, so nothing was done here.")
        return 0
    if "--apply" in sys.argv[1:]:
        return apply()
    have = version_here()
    kind, name = ref()
    say(f"checking: this is v{have}; GitHub {REPO} ({'tag ' + name + ', pinned' if kind == 'tags' else name})")
    try:
        new = latest()
    except Exception as e:
        new, err = "", str(e)
        say(f"couldn't reach GitHub ({err})")
    eng = engine_check()
    if eng.get("error"):
        say(f"couldn't check the engine ({eng['error']})")
    if "--check" in sys.argv[1:]:
        print(json.dumps({"have": have, "latest": new, "engine": eng}))
        return 0
    if new and newer(new, have):
        say(f"v{new} is out (this is v{have})")
        try:
            got = download_package(new)
        except Exception as e:
            say(f"{e}: nothing changed")
            return 1
        if app_running():
            say(f"v{got} downloaded; it's installed when GeForce NOW closes")
            return 0
        return apply()
    if new:
        say(f"the add-on is up to date (v{have})")
    have_e, new_e = eng.get("have", ""), eng.get("latest", "")
    if new_e and (not have_e or newer(new_e, have_e)):
        if app_running():
            say(f"engine {new_e} is out (this is {have_e or 'none'}); close GeForce NOW and update again to get it")
            return 0
        say(f"engine {new_e} is out (this is {have_e or 'none'}): getting it")
        rc = subprocess.run([sys.executable, os.path.join(FILES, "Build-Runtime.py"), "--update"], env=dict(os.environ, GFN_HOME=FILES)).returncode
        say("engine updated" if rc == 0 else "the engine update failed: nothing changed")
        return rc
    if have_e:
        say(f"the engine is up to date (Electron {have_e}{', shared with ' + eng['shared'] if eng.get('shared') else ''})")
    return 0 if new or new_e else 1


if __name__ == "__main__":
    sys.exit(main())
