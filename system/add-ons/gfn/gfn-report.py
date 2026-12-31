#!/usr/bin/env python3
"""Report a problem: GeForce NOW's logs become an issue on the add-on's own
GitHub Issues page (github.com/rmach89/gfn-bato-hipp), with no GitHub account
needed.

They go to the small relay all of rmach89's apps share (source:
github.com/rmach89/ps5bato, relay/worker.js), which holds the GitHub key and
opens the issue. Issues are public, so logins, tokens, names, email, IP and
MAC addresses are blanked first, and the person reads everything before it is
sent. Nothing is ever sent without them pressing Send.

Settings (gfn-settings-ui.py) uses it as a module: ready(), collect(),
message(), preview(), send(). From a terminal (the text-mode Settings):
    gfn-report.py --ready            prints true or false
    gfn-report.py --preview TITLE WHAT   collects, prints what would be sent,
                                     and keeps it in /tmp/gfn-report.json
    gfn-report.py --send             sends /tmp/gfn-report.json; prints the issue's link
"""
import json, os, platform, re, subprocess, sys, time, urllib.error, urllib.request

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
LOGDIR = os.environ.get("GFN_LOGDIR", "/userdata/system/logs")
RELAY = "https://ps5bato-log-relay.rmachnowski2000.workers.dev/"
SHORT_NAME = "geforce-now"          # its /geforce-now/ready address on the relay
MAX_LOGS = 6                        # the relay takes six logs
MAX_TOTAL = 55000                   # and about this many characters in all
# what a report is about, and what its title starts with
KINDS = [("Something is wrong", ""), ("I tested this: it works", "Test (works): "),
         ("I tested this: not right", "Test (not right): ")]
PER_DAY = 5                         # the relay's own limit, kept here too
PENDING = os.environ.get("GFN_REPORT_FILE", "/tmp/gfn-report.json")
SENT_LOG = os.path.join(FILES, "reports-sent.json")


def version():
    try:
        return json.load(open(os.path.join(FILES, "config.json"))).get("version", "")
    except Exception:
        return ""


def headers():
    return {"X-GeForce-NOW": "log-1", "User-Agent": f"gfn-batocera/{version()}"}


def relay():
    a = os.environ.get("GFN_LOG_RELAY") or RELAY
    return a if a.endswith("/") else a + "/"


# ---- blanking private details ----------------------------------------------------------

def private_words(texts):
    """Names the logs can carry: this computer's user name in a path."""
    words = set()
    try:
        import pwd
        u = pwd.getpwuid(os.getuid()).pw_name
        if u and len(u) >= 3 and u != "root":
            words.add(u)
    except Exception:
        pass
    return sorted(words, key=len, reverse=True)


def _address(m):
    ip, start, whole = m.group(0), m.start(), m.string
    before = whole[max(0, start - 12):start]
    if ip == "127.0.0.1" or ip.startswith("0.") or any(int(x) > 255 for x in ip.split(".")) \
            or re.search(r"(?:\bv|version\W{0,3}|[A-Za-z]/)$", before, re.I):
        return ip
    return "[address]"


def hide_private(text, words=()):
    t = str(text or "")
    for w in words:
        t = re.sub(r"(?<![\w])" + re.escape(w) + r"(?![\w])", "[name]", t, flags=re.I)
    # logins and tokens: header and key = value forms, and in addresses
    t = re.sub(r"(Bearer\s+|Basic\s+)[^\s\"',]+", r"\1[hidden]", t, flags=re.I)
    t = re.sub(r"((?:token|password|passwd|secret|api_?key|authorization|cookie|session[-_]?(?:id|token)|access[-_]?key|credential)s?[\"']?\s*[=:]\s*)[^\n]+",
               r"\1[hidden]", t, flags=re.I)
    t = re.sub(r"([?&;](?:code|token|access_token|id_token|refresh_token|auth|key|sig|signature|session(?:id)?|state|nonce|"
               r"idp_id|login_hint|client_secret|ticket|assertion)=)[^&\s\"'#]+", r"\1[hidden]", t, flags=re.I)
    t = re.sub(r"\beyJ[\w-]{10,}\.[\w-]{10,}(?:\.[\w-]+)?", "[hidden]", t)          # JWTs
    # email, then IP and MAC addresses (version numbers stay)
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", t)
    t = re.sub(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\d)", _address, t)
    t = re.sub(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b", "[address]", t)
    t = re.sub(r"(\bmac\b[^\n:=]{0,20}[:=]\s*)(?:0x)?[0-9a-f]{12}\b", r"\1[address]", t, flags=re.I)
    t = re.sub(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){4,7}(?::?[0-9a-fA-F]{1,4})\b", "[address]", t)
    t = re.sub(r"(?<![\w:.])(?=[0-9a-fA-F:]*::)[0-9a-fA-F]{0,4}(?::{1,2}[0-9a-fA-F]{1,4}){1,7}:{0,2}(?![\w:])", "[address]", t)
    t = re.sub(r"(/home/)[^/\s\"']+", r"\1[user]", t)
    return t


# ---- what is sent -------------------------------------------------------------------------

def tail(path, limit):
    """The end of a log (where the problem usually is), as printable text."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - limit))
        text = f.read().decode("utf-8", "replace")
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
    text = "".join(c for c in text if c in "\n\t" or c.isprintable())
    if size > limit:
        text = "[earlier lines left out]\n" + text.split("\n", 1)[-1]
    return text


def first_line(path):
    try:
        return open(path).read().strip().split("\n")[0]
    except Exception:
        return ""


def system_info():
    """The computer: system version, CPU, graphics, memory, the add-on, its engine and choices."""
    lines = [f"GeForce NOW for Batocera and HippOS {version()}"]
    hippos = first_line(os.environ.get("GFN_HIPPOS_VERSION", "/usr/share/hippos/version"))
    bato = first_line(os.environ.get("GFN_BATOCERA_VERSION", "/usr/share/batocera/batocera.version"))
    system = f"HippOS {hippos}" if hippos else f"Batocera {bato}" if bato else ""
    if not system:
        m = re.search(r'^PRETTY_NAME="?([^"\n]+)', open("/etc/os-release").read() if os.path.exists("/etc/os-release") else "", re.M)
        system = m.group(1) if m else ""
    lines.append(f"System: {system or 'unknown'} (Linux {platform.release()}, {platform.machine()})")
    cpu, cores = "", os.cpu_count() or 0
    try:
        m = re.search(r"(?:model name|Hardware|Model)\s*:\s*(.+)", open("/proc/cpuinfo").read())
        cpu = m.group(1).strip() if m else ""
    except Exception:
        pass
    lines.append(f"CPU: {cpu or 'unknown'} ({cores} cores)")
    try:
        kb = int(re.search(r"MemTotal:\s+(\d+)", open("/proc/meminfo").read()).group(1))
        lines.append(f"Memory: {kb // 1024} MB")
    except Exception:
        pass
    try:
        out = subprocess.run(["lspci", "-mm"], capture_output=True, text=True, timeout=10).stdout
        for ln in out.splitlines():
            if re.search(r'"(VGA|3D|Display)', ln):
                lines.append("Graphics: " + " ".join(ln.split('" "')[2:]).replace('"', "").strip())
    except Exception:
        pass   # no lspci (most ARM handhelds)
    try:
        engine = subprocess.run([sys.executable, os.path.join(FILES, "Build-Runtime.py"), "--version"],
                                capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        engine = ""
    lines.append(f"Browser engine: Electron {engine}" if engine and engine != "none" else "Browser engine: not set up yet")
    lines.append("Installed from: " + ("BUA (Batocera Unofficial Add-ons)" if os.path.exists(os.path.join(FILES, "installed-by-bua"))
                                       else "the add-on's own installer"))
    try:
        c = json.load(open(os.path.join(FILES, "config.json")))
    except Exception:
        c = {}
    lines.append(f"Game list: {c.get('game_list', 'library')}; stream: {c.get('stream_resolution', 'auto')} at "
                 f"{c.get('stream_fps', 'auto')} fps; graphics acceleration "
                 f"{'on' if c.get('gpu_acceleration', True) is not False else 'off'}; controller in menus "
                 f"{'on' if c.get('controller_nav', True) is not False else 'off'}")
    lines.append(f"Signed in to GeForce NOW: {'yes' if os.path.isdir(os.path.join(FILES, 'app-profile')) else 'no'}")
    return "\n".join(lines)


def collect(logs_dir=None):
    """The add-on's logs (the app's, its install, game list, boot and engine
    logs) and Batocera's es_launch log; the end of each, private details blanked."""
    d = logs_dir or LOGDIR
    wanted = [("gfn.log", 18000), ("gfn-install.log", 6000), ("gfn-gamelist.log", 6000),
              ("gfn-boot.log", 3000), ("gfn-runtime.log", 4000), ("es_launch_stderr.log", 6000)]
    raw = []
    for name, limit in wanted:
        p = os.path.join(d, name)
        try:
            text = tail(p, limit) if os.path.isfile(p) else ""
        except OSError:
            text = ""
        if text.strip():
            raw.append({"name": name, "text": text})
    words = private_words([r["text"] for r in raw])
    logs = [{"name": r["name"], "text": hide_private(r["text"], words)} for r in raw[:MAX_LOGS]]
    return {"system": hide_private(system_info(), words), "logs": logs, "words": words}


def message(summary, what, report):
    """Exactly what is sent (preview() shows this same data): within six logs and
    about 55,000 characters in all, the longest logs shortened first (from the top)."""
    words = report.get("words", [])
    data = {
        "summary": re.sub(r"\s+", " ", hide_private(str(summary or "").strip(), words))[:80],
        "what": hide_private(str(what or "").strip(), words)[:2000],
        "system": report["system"],
        "logs": [{"name": l["name"], "text": l["text"]} for l in report["logs"][:MAX_LOGS]],
    }

    def size():
        return len(data["summary"]) + len(data["what"]) + len(data["system"]) + \
            sum(len(l["name"]) + len(l["text"]) for l in data["logs"])
    while size() > MAX_TOTAL and data["logs"]:
        big = max(data["logs"], key=lambda l: len(l["text"]))
        cut = min(len(big["text"]), size() - MAX_TOTAL + 200)
        if cut <= 0:
            break
        rest = big["text"][cut:]
        big["text"] = "[earlier lines left out]\n" + rest[rest.find("\n") + 1:]
    return data


def preview(data):
    parts = [f"Title: [Log] {data['summary']}", "", "What happened:", data["what"] or "(nothing written)", "",
             "This computer:", data["system"]]
    for l in data["logs"]:
        parts += ["", f"===== {l['name']} =====", l["text"]]
    return "\n".join(parts)


# ---- the daily limit, kept here too (so nobody writes a report that can't go) ----------------

def sent_today():
    try:
        times = json.load(open(SENT_LOG))
    except Exception:
        times = []
    return [t for t in times if isinstance(t, (int, float)) and time.time() - t < 86400]


def note_sent():
    times = sent_today() + [time.time()]
    try:
        with open(SENT_LOG, "w") as f:
            json.dump(times[-PER_DAY:], f)
    except OSError:
        pass


# ---- the relay -----------------------------------------------------------------------------

def ready(timeout=15):
    """Does the relay take this add-on's logs? Asked first, so nobody writes a
    report that can't be sent. Raises when there's no connection."""
    req = urllib.request.Request(relay() + SHORT_NAME + "/ready", headers=headers())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}").get("ready") is True
    except urllib.error.HTTPError:
        return False
    except Exception:
        raise RuntimeError("Can't reach the internet. Check the connection and try again.")


def send(data, timeout=60):
    """Sends message() data; the new issue's {"number", "url"}. Raises with the
    relay's own words when it says no."""
    if len(sent_today()) >= PER_DAY:
        raise RuntimeError(f"Only {PER_DAY} logs a day can be sent from one computer. Try again tomorrow.")
    body = json.dumps(data).encode()
    req = urllib.request.Request(relay(), data=body, method="POST",
                                 headers=dict(headers(), **{"Content-Type": "application/json"}))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            reply = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode() or "{}").get("error")
        except Exception:
            msg = None
        raise RuntimeError(msg or f"The relay didn't take it (error {e.code}).")
    except Exception:
        raise RuntimeError("Can't reach the internet. Check the connection and try again.")
    if not reply.get("number"):
        raise RuntimeError(reply.get("error") or "The relay didn't say which issue it made.")
    note_sent()
    return {"number": reply["number"], "url": reply.get("url", "")}


def main(args):
    if args[:1] == ["--ready"]:
        try:
            print("true" if ready() else "false")
            return 0
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 2
    if args[:1] == ["--preview"] and len(args) >= 2:
        data = message(args[1], args[2] if len(args) > 2 else "", collect())
        with open(PENDING, "w") as f:
            json.dump(data, f)
        print(preview(data))
        return 0
    if args[:1] == ["--send"]:
        try:
            data = json.load(open(PENDING))
            r = send(data)
        except (OSError, ValueError):
            print("Nothing to send.", file=sys.stderr)
            return 1
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 1
        os.remove(PENDING)
        print(r["url"] or f"issue #{r['number']}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
