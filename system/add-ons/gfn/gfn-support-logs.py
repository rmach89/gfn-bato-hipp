#!/usr/bin/env python3
"""Save logs for help: GeForce NOW's logs, its settings and a few facts about
this machine, as one zip in Batocera's share folder (/userdata), to send to
whoever is helping (the developer, a forum, Discord).

Nothing that signs you in goes in: sign-in links' codes and tokens, email
addresses and anything token-like are replaced in the logs, and the
SteamGridDB key is blanked in config.json. GeForce NOW's saved pages (your
library) and the app's profile (your NVIDIA sign-in) are left out.

Prints the zip's name; exits 1 if it couldn't be saved. With --issue (Report
a problem) it also writes about.txt to /tmp/gfn-report-about.txt, for the
GitHub issue's description, and prints the zip's full path.
"""
import json, os, platform, re, subprocess, sys, time, zipfile

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
LOGDIR = os.environ.get("GFN_LOGDIR", "/userdata/system/logs")
SHARE = os.environ.get("GFN_SHARE", "/userdata")
LOGS = ["gfn.log", "gfn-install.log", "gfn-gamelist.log", "gfn-boot.log", "gfn-runtime.log",
        "gfn-settings.log", "gfn-signin.log"]
MAX_LOG = 2 * 1024 * 1024   # the newest 2 MB of a long log

# what's replaced in the logs
SECRET_PARAMS = r"(?:nonce|state|code|token|access_token|id_token|refresh_token|session|sessionid|sid|auth|authorization|" \
                r"key|apikey|api_key|password|passwd|secret|client_secret|idp_id|login_hint|email|user|userid|user_id|" \
                r"device_id|deviceid|ticket|assertion|signature|sig)"
SCRUB = [
    (re.compile(r"([?&;]" + SECRET_PARAMS + r"=)[^&\s\"'#)]+", re.I), r"\1[removed]"),
    (re.compile(r"(\"" + SECRET_PARAMS + r"\"\s*:\s*\")[^\"]+", re.I), r"\1[removed]"),
    (re.compile(r"((?:authorization|cookie|set-cookie|x-auth-token)\s*[:=]\s*)\S.*", re.I), r"\1[removed]"),
    (re.compile(r"\beyJ[\w-]{10,}\.[\w-]{10,}(?:\.[\w-]+)?"), "[token]"),          # JWTs
    (re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I), "[email]"),
    (re.compile(r"\b[0-9a-f]{40,}\b", re.I), "[id]"),                                # long hex ids
]


def scrub(text):
    for pattern, repl in SCRUB:
        text = pattern.sub(repl, text)
    return text


def read(path, limit=None):
    try:
        with open(path, "rb") as f:
            if limit:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - limit))
            data = f.read()
    except OSError:
        return None
    text = data.decode("utf-8", "replace")
    if limit and len(data) >= limit:
        text = "[... older lines left out ...]\n" + text.split("\n", 1)[-1]
    return text


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        return ""


def about(cfg):
    hippos = os.environ.get("GFN_HIPPOS_VERSION", "/usr/share/hippos/version")   # as the installer tells
    if os.path.isfile(hippos):
        osname, version = "HippOS", ((read(hippos) or "").strip().splitlines() or ["unknown"])[0]
    else:
        osname, version = "Batocera", (read("/usr/share/batocera/batocera.version") or "").strip() or "unknown"
    engine = run([sys.executable, os.path.join(FILES, "Build-Runtime.py"), "--version"]) or "not set up"
    display = "Wayland" if os.environ.get("WAYLAND_DISPLAY") or os.path.exists("/run/user/0/wayland-0") \
        or any(n.startswith("wayland-") for n in (os.listdir(os.environ.get("XDG_RUNTIME_DIR", "/run")) if os.path.isdir(os.environ.get("XDG_RUNTIME_DIR", "/run")) else [])) else "X11"
    return "\n".join([
        f"GeForce NOW add-on {cfg.get('version', '?')}",
        f"Saved {time.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"System: {osname} {version}, {platform.machine()}, {display}",
        f"Engine: Electron {engine}",
        f"Installed from BUA: {'yes' if os.path.exists(os.path.join(FILES, 'installed-by-bua')) else 'no'}",
        f"Game list: {cfg.get('game_list', 'library')}, 3D boxes {'on' if cfg.get('game_list_3d', True) is not False else 'off'}",
        f"Stream: {cfg.get('stream_resolution', 'auto')}, {cfg.get('stream_fps', 'auto')} fps; "
        f"graphics acceleration {'on' if cfg.get('gpu_acceleration', True) is not False else 'off'}",
        f"Signed in to GeForce NOW: {'yes' if os.path.isdir(os.path.join(FILES, 'app-profile')) else 'no'}",
        "",
    ])


def main():
    try:
        cfg = json.load(open(os.path.join(FILES, "config.json")))
    except Exception:
        cfg = {}
    shown = dict(cfg)
    for k in list(shown):
        if "key" in k.lower() and shown[k]:
            shown[k] = "[set, removed]"
    stamp = time.strftime("%Y-%m-%d-%H%M")
    name = f"gfn-logs-{stamp}.zip"
    out = os.path.join(SHARE, name)
    try:
        with zipfile.ZipFile(out + ".part", "w", zipfile.ZIP_DEFLATED) as z:
            for n in LOGS:
                t = read(os.path.join(LOGDIR, n), MAX_LOG)
                if t is not None:
                    z.writestr(n, scrub(t))
            z.writestr("config.json", json.dumps(shown, indent=2) + "\n")
            facts = about(cfg)
            z.writestr("about.txt", facts)
        os.replace(out + ".part", out)
    except OSError as e:
        try:
            os.remove(out + ".part")
        except OSError:
            pass
        print(f"Couldn't save the logs ({e})", file=sys.stderr)
        return 1
    try:
        with open(os.path.join(LOGDIR, "gfn.log"), "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} logs saved for help: {out}\n")
    except OSError:
        pass
    if "--issue" in sys.argv[1:]:
        try:
            with open(os.environ.get("GFN_REPORT_ABOUT", "/tmp/gfn-report-about.txt"), "w") as f:
                f.write(facts)
        except OSError:
            pass
        print(out)
    else:
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
