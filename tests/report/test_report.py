#!/usr/bin/env python3
"""Report a problem: what is collected, what is blanked, and the sending,
against the real relay (rmach89/ps5bato relay/worker.js) running here in Node.
Run: python3 tests/report/test_report.py   (needs ../ps5bato next to this repository)"""
import importlib.util, json, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("gfnreport", os.path.join(HERE, "..", "..", "system", "add-ons", "gfn", "gfn-report.py"))
rep = importlib.util.module_from_spec(spec); spec.loader.exec_module(rep)
fails = 0
def check(cond, msg):
    global fails
    print(("PASS " if cond else "FAIL ") + msg)
    fails += 0 if cond else 1

# ---- blanking
h = lambda t: rep.hide_private(t, ["randy"])
for before, after in [
    ("opening https://login.nvidia.com/x?nonce=abc123&idp_id=PDiAhv2kJTFeQ7WOPqiQ2tRZ7lGhR2X11dXvM4TZSxg&lang=en",
     "opening https://login.nvidia.com/x?nonce=[hidden]&idp_id=[hidden]&lang=en"),
    ("connecting to 10.0.0.197:49005", "connecting to [address]:49005"),
    ("mac 00:22:48:12:34:AB", "mac [address]"),
    ("account me.name@mail.example.com", "account [email]"),
    ("Authorization: Bearer eyJhbGciOi.abc", "Authorization: [hidden]"),
    ('"password": "hunter2"', '"password": [hidden]'),
    ("/home/randy/.config/x", "/home/[user]/.config/x"),
]:
    check(h(before) == after, f"blanked: {before[:50]} -> {h(before)[:60]}")
for keep in ["127.0.0.1", "Electron v45.8.2 (Chromium 156.0.7845.12)", "version 2.0.5.0", "Chrome/1.2.3.4",
             "game 100200011 (Enlisted)", "1920x1080 at 60 fps", "/userdata/roms/gfn/Enlisted.gfn"]:
    check(h(keep) == keep, f"kept: {keep}")

# ---- collecting
d = tempfile.mkdtemp()
open(os.path.join(d, "gfn.log"), "w").write("12:00 opening https://login.nvidia.com/?nonce=SECRET1\n12:01 ICE 192.168.1.40\n")
open(os.path.join(d, "gfn-install.log"), "w").write("installed 2.0.35\n")
open(os.path.join(d, "gfn-boot.log"), "w").write("")
open(os.path.join(d, "es_launch_stderr.log"), "w").write("x" * 50 + "\n" + "line \x1b[0mtext\n" * 3000)
open(os.path.join(d, "other.log"), "w").write("not ours\n")
r = rep.collect(d)
names = [l["name"] for l in r["logs"]]
check(names == ["gfn.log", "gfn-install.log", "es_launch_stderr.log"], "collected: " + ", ".join(names))
allt = json.dumps(r["logs"]) + r["system"]
check("SECRET1" not in allt and "192.168.1.40" not in allt and "[address]" in allt, "private details blanked in what's collected")
err = next(l for l in r["logs"] if l["name"] == "es_launch_stderr.log")["text"]
check(err.startswith("[earlier lines left out]\nline") and len(err) < 6200 and "\x1b" not in err, "long logs: the end only, printable")
check(r["system"].startswith("GeForce NOW for Batocera and HippOS") and "\nSystem: " in r["system"] and "\nCPU: " in r["system"], "system details")
data = rep.message(" Game list stays empty at 10.0.0.9 ", "password: hunter2\nIt broke", r)
check(data["summary"] == "Game list stays empty at [address]" and data["what"] == "password: [hidden]\nIt broke", "title and text blanked too")
check(list(data) == ["summary", "what", "system", "logs"], "only what the relay takes")
pv = rep.preview(data)
check(all(p in pv for p in [data["summary"], data["what"], data["system"]] + [l["text"] for l in data["logs"]]), "the preview shows everything sent")
big = {"system": "s", "words": [], "logs": [{"name": f"l{i}.log", "text": ("y" * 99 + "\n") * 200} for i in range(8)]}
bd = rep.message("t", "w", big)
total = len(bd["summary"]) + len(bd["what"]) + len(bd["system"]) + sum(len(l["name"]) + len(l["text"]) for l in bd["logs"])
check(len(bd["logs"]) == 6 and total <= rep.MAX_TOTAL, f"within six logs and {rep.MAX_TOTAL} characters ({total})")

# ---- the real relay
def relay(token="test-token"):
    p = subprocess.Popen(["node", os.path.join(HERE, "relay-server.mjs")], stdout=subprocess.PIPE, text=True,
                         env=dict(os.environ, GFN_RELAY_TOKEN=token))
    port = p.stdout.readline().split()[1]
    os.environ["GFN_LOG_RELAY"] = f"http://127.0.0.1:{port}"
    return p
home = tempfile.mkdtemp(); rep.FILES = home; rep.SENT_LOG = os.path.join(home, "reports-sent.json")
p = relay()
check(rep.ready() is True, "the relay takes GeForce NOW's logs (/geforce-now/ready)")
sent = rep.send(data)
issue = json.loads(p.stdout.readline())
check(sent == {"number": 41, "url": "https://github.com/rmach89/gfn-bato-hipp/issues/41"}, f"sent: {sent}")
check(issue["repository"] == "rmach89/gfn-bato-hipp" and issue["auth"] == "Bearer test-token", "opened on rmach89/gfn-bato-hipp with the relay's key")
check(issue["title"] == "[Log] Game list stays empty at [address]", "issue title: " + issue["title"])
check("> It broke" in issue["body"] and "<summary>gfn.log</summary>" in issue["body"] and issue["body"].endswith("_Sent from GeForce NOW for Batocera._"), "issue body")
check("SECRET1" not in issue["body"] and "192.168.1.40" not in issue["body"] and "hunter2" not in issue["body"], "nothing private in the issue")
for i in range(4):
    rep.send(data); p.stdout.readline()
try:
    rep.send(data); ok = False
except RuntimeError as e:
    ok = str(e).startswith("Only 5 logs a day")
check(ok, "five a day from one computer")
p.terminate()
p = relay(token="")
check(rep.ready() is False, "a relay without its key: not available yet")
p.terminate()
os.environ["GFN_LOG_RELAY"] = "http://127.0.0.1:9"
try:
    rep.ready(timeout=3); ok = False
except RuntimeError as e:
    ok = "internet" in str(e)
check(ok, "no connection: says so")
print(f"{fails} failed" if fails else "all passed")
sys.exit(1 if fails else 0)
