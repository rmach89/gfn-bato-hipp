#!/usr/bin/env python3
"""GeForce NOW Settings: a fullscreen menu for the controller and the keyboard.

  gfn-settings-ui.py              fullscreen (EmulationStation's list, F1)
  gfn-settings-ui.py --shot DIR   (testing) draw each screen to DIR as pictures

Controller: D-pad or left stick to move, A to choose, B to go back.
Keyboard: arrow keys, Enter (or Space) to choose, Esc (or Backspace) to go back.

The screen is drawn with Pillow (as the 3D boxes are) and shown with pygame,
which Batocera has. The controller is read straight from /dev/input, as the
View + Menu exit does, so it works whatever EmulationStation's pad settings.
Exits with code 3 when pygame or a screen isn't there (gfn-settings.sh then
opens the text menu instead).
"""
import glob
import json
import math
import os
import select
import struct
import subprocess
import sys
import tempfile
import threading
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
CONFIG = os.path.join(FILES, "config.json")
LOGDIR = os.environ.get("GFN_LOGDIR", "/userdata/system/logs")
INPUT = os.environ.get("GFN_INPUT_DIR", "/dev/input")

GREEN = (118, 185, 0)
BG = (11, 13, 9)
TEXT = (236, 238, 232)
DIM = (150, 156, 145)
PANEL = (24, 28, 20)

# ---------- settings file ----------
def cfg():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except Exception:
        return {}


def set_cfg(key, value):
    c = cfg()
    c[key] = value
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(CONFIG))
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(c, indent=2) + "\n")
    os.replace(tmp, CONFIG)


def on(key, default=True):
    v = cfg().get(key, default)
    return v is not False and str(v).lower() != "false"


LIST_CHOICES = [
    ("library", "Your library", "Your GeForce NOW library (open Library once), plus the games you pick."),
    ("picked", "Games I pick", "Only the games you add in GeForce NOW with LB + RB + LT + RT (or F8)."),
    ("free", "Free-to-play games", "Every free-to-play game on GeForce NOW. No store purchase needed."),
    ("library_free", "Library + free-to-play", "Your library, plus every free-to-play game."),
    ("all", "Every GeForce NOW game", "Thousands of games: takes a long time and a lot of space."),
    ("off", "Off", "Just GeForce NOW itself in the list."),
]


RES_CHOICES = ["auto", "720p", "1080p", "1440p", "1600p", "4k", "screen"]
RES_NAMES = {"auto": "Auto (GeForce NOW decides)", "720p": "720p", "1080p": "1080p", "1440p": "1440p",
             "1600p": "1600p (16:10)", "4k": "4K", "screen": "This screen's own"}
FPS_CHOICES = ["auto", "30", "60", "120"]
FPS_NAMES = {"auto": "Auto", "30": "30", "60": "60", "120": "120"}


OLD_LISTS = {"nvidia": "free", "library_nvidia": "library_free", "nvidia_free": "free", "library_nvidia_free": "library_free"}   # dropped lists: what they became


def list_label(v):
    v = OLD_LISTS.get(v, v)
    return next((n for k, n, _ in LIST_CHOICES if k == v), "Your library")


# the two entries at the top of EmulationStation's GeForce NOW list
def entry_switches(c):
    """(GeForce NOW's own entry, GeForce NOW Settings') shown: list_app_entry and
    list_settings_entry, both on unless turned off (earlier versions' settings read too)."""
    old = str(c.get("list_entries") or "").lower()
    app = old in ("both", "app") if old else True
    settings = old in ("both", "settings") if old else c.get("settings_in_list", True) is not False
    if "list_app_entry" in c:
        app = c.get("list_app_entry") is not False
    if "list_settings_entry" in c:
        settings = c.get("list_settings_entry") is not False
    return app, settings


# ---------- the menu ----------
# the groups down the left, and which settings each one holds (by label)
SECTION_LAYOUT = [
    ("Game list", ["Game list in EmulationStation", "Update the game list now", "3D game boxes",
                   "SteamGridDB key (more game art)", 'Show "GeForce NOW"', 'Show "GeForce NOW Settings"']),
    ("Streaming", ["Stream resolution", "Frame rate", "Graphics acceleration"]),
    ("Controller", ["Controller in GeForce NOW's menus", "Close the app with View + Menu", "Add games with LB + RB + LT + RT"]),
    ("Add-on", ["Updates (add-on and engine)", "Report a problem", "Show the last launch's log", "Save logs for help", "Sign out of GeForce NOW", "Uninstall GeForce NOW"]),
]


class Item:
    def __init__(self, label, value=None, help="", action=None, kind="action"):
        self.label, self.value, self.help, self.action, self.kind = label, value, help, action, kind


class App:
    """The menu's state and what each button does; draws itself with Pillow."""

    def __init__(self, size):
        self.W, self.H = size
        self.sel = 0                  # the setting chosen within the group
        self.section = 0              # the group chosen (the last one down the left is Close Settings)
        self.focus = "sections"       # sections (the left) | items (the right)
        self.screen = "main"          # main | choose | task | log
        self.choose_sel = 0
        self.task = None              # {"title", "lines", "done", "ok"}
        self.log_lines, self.log_top = [], 0
        self.app_status = "Checking the app's engine…"
        self.last_dir = "ok"
        # installed from BUA: BUA updates and uninstalls it, so no Updates or Uninstall here
        self.bua = os.path.exists(os.path.join(FILES, "installed-by-bua"))
        self.update_status = "Updated by BUA" if self.bua else "Checking…"
        self.signout_at = 0
        self.quit = False
        self.dirty = True
        self._fonts = {}
        self._bg = None
        self._logo = None
        threading.Thread(target=self._check_app, daemon=True).start()
        if not self.bua:
            threading.Thread(target=self._check_updates, daemon=True).start()

    # --- things that take a moment ---
    def _check_app(self):
        ver = str(cfg().get("version", "?"))
        try:
            out = subprocess.run([sys.executable, os.path.join(FILES, "Build-Runtime.py"), "--version"],
                                 capture_output=True, text=True, timeout=30).stdout.strip()
            eng = f"Electron {out}" if out and out != "none" else "engine not set up yet (it is the next time GeForce NOW opens)"
        except Exception:
            eng = "engine: couldn't check"
        self.app_status = f"GeForce NOW add-on {ver} · {eng}"
        self.dirty = True

    def _check_updates(self):
        """Is a newer add-on or engine out? (Shown on the Updates item; asked quietly when Settings opens.)"""
        try:
            out = subprocess.run([sys.executable, os.path.join(FILES, "gfn-update.py"), "--check"],
                                 capture_output=True, text=True, timeout=60).stdout.strip().splitlines()
            info = json.loads(out[-1]) if out else {}
        except Exception:
            info = {}
        def vk(v):
            return [int(x) if x.isdigit() else 0 for x in str(v or "").lstrip("v").split("-")[0].split(".")][:3]
        have, new = str(info.get("have") or ""), str(info.get("latest") or "")
        eng = info.get("engine") or {}
        app_new = bool(new) and vk(new) > vk(have)
        eng_new = bool(eng.get("latest")) and (not eng.get("have") or vk(eng["latest"]) > vk(eng["have"]))
        if app_new:
            self.update_status = f"v{new} available"
        elif eng_new:
            self.update_status = f"New engine ({eng['latest']})"
        elif new or eng.get("have"):
            self.update_status = "Up to date"
        else:
            self.update_status = "Couldn't check"
        self.update_new = app_new or eng_new
        self.dirty = True

    def run_task(self, title, cmd, after=None, env=None):
        self.task = {"title": title, "lines": [], "done": False, "ok": None, "start": time.time()}
        self.screen = "task"
        self.dirty = True

        def go():
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     stdin=subprocess.DEVNULL, errors="replace", env=env)
                for line in p.stdout:
                    line = line.rstrip()
                    if line:
                        self.task["lines"].append(line.replace("[GeForce NOW] ", ""))
                        # how far it's got, for the ring: "40%" or "120 of 411"
                        import re as _re
                        m = _re.search(r"(\d{1,3})%", line) or _re.search(r"(\d+) of (\d+)", line)
                        if m and len(m.groups()) == 2 and int(m.group(2)) > 0:
                            self.task["pct"] = min(100, int(m.group(1)) * 100 // int(m.group(2)))
                        elif m and len(m.groups()) == 1:
                            self.task["pct"] = min(100, int(m.group(1)))
                        elif _re.search(r"\.\.\.\s*$|…\s*$", line):
                            self.task.pop("pct", None)   # a new step: no number yet
                        self.task["lines"] = self.task["lines"][-200:]
                        self.dirty = True
                self.task["ok"] = p.wait() == 0
            except Exception as e:
                self.task["lines"].append(f"Couldn't run it: {e}")
                self.task["ok"] = False
            if after:
                try:
                    after()
                except Exception:
                    pass
            self.task["done"] = True
            self.dirty = True
        threading.Thread(target=go, daemon=True).start()

    def update_list(self, mode=None):
        mode = mode or str(cfg().get("game_list", "library"))
        sync = os.path.join(FILES, "Sync-GameList.py")
        log = os.path.join(LOGDIR, "gfn-gamelist.log")
        size = os.path.getsize(log) if os.path.exists(log) else 0

        def summary():
            # Sync-GameList.py writes to its log: show what it wrote this time
            try:
                with open(log, errors="replace") as f:
                    f.seek(size)
                    new = [l.rstrip().split("  ", 1)[-1] for l in f if l.strip()]
                self.task["lines"].extend(new[-30:])
            except OSError:
                pass
            self._check_app()
        self.run_task("Updating the game list", ["python3", sync, mode], after=summary)

    # --- the main menu's items, as things are now ---
    def sections(self):
        by = {it.label: it for it in self.all_items()}
        return [(name, [by[l] for l in labels if l in by]) for name, labels in SECTION_LAYOUT]

    def items(self):
        """The chosen group's settings."""
        return self.sections()[self.section][1] if self.section < len(SECTION_LAYOUT) else []

    def all_items(self):
        c = cfg()
        gl = str(c.get("game_list", "library"))
        out = [
            Item("Game list in EmulationStation", list_label(gl),
                 "Which games are listed under GeForce NOW in EmulationStation.", self.open_choose, "choose"),
            Item("3D game boxes", "On" if on("game_list_3d") else "Off",
                 "Show the games as 3D boxes with the GeForce NOW header and store badge.",
                 self.toggle_3d, "toggle"),
            Item("Update the game list now", None,
                 "Read your library, your picked games and NVIDIA's catalog again, with pictures.", lambda: self.update_list(), "action"),
            Item("Close the app with View + Menu", ("On (hold %s s)" % c.get("exit_hold_seconds", 2)) if on("exit_combo") else "Off",
                 "Hold View + Menu (Select + Start) to close GeForce NOW and come back here.",
                 lambda: self.toggle("exit_combo"), "toggle"),
            Item("SteamGridDB key (more game art)", "Set" if str(c.get("steamgriddb_api_key") or "").strip() else "Not set",
                 "Fan-made covers, logos and backgrounds for games NVIDIA has no pictures for. Free key: steamgriddb.com > Preferences > API.",
                 self.open_key, "choose"),
            Item('Show "GeForce NOW"', "On" if entry_switches(c)[0] else "Off",
                 "GeForce NOW itself, first in the GeForce NOW list. (It stays while the list has no games.)",
                 lambda: self.toggle_entry("list_app_entry", 0), "toggle"),
            Item('Show "GeForce NOW Settings"', "On" if entry_switches(c)[1] else "Off",
                 "These Settings, second in the GeForce NOW list. (They're in F1 > Applications too.)",
                 lambda: self.toggle_entry("list_settings_entry", 1), "toggle"),
        ]
        out += [
            Item("Stream resolution", RES_NAMES.get(str(c.get("stream_resolution", "auto")).lower(), "Auto"),
                 "What GeForce NOW is asked to stream. Your membership decides the most you get (1440p and 4K need Ultimate).",
                 lambda: self.cycle("stream_resolution", RES_CHOICES), "toggle"),
            Item("Frame rate", FPS_NAMES.get(str(c.get("stream_fps", "auto")).lower(), "Auto"),
                 "Frames per second asked for. 120 needs Performance or Ultimate, and a screen that shows it.",
                 lambda: self.cycle("stream_fps", FPS_CHOICES), "toggle"),
            Item("Controller in GeForce NOW's menus", "On" if on("controller_nav") else "Off (NVIDIA's own)",
                 "On: D-pad moves a green highlight, A selects, B goes back, Y searches. Off: GeForce NOW reads the controller itself.",
                 lambda: self.toggle("controller_nav"), "toggle"),
            Item("Add games with LB + RB + LT + RT", "On" if on("pick_combo") else "Off",
                 "In GeForce NOW, press all four on a game (or F8) to add it to EmulationStation's list; again to take it off.",
                 lambda: self.toggle("pick_combo"), "toggle"),
            Item("Graphics acceleration", "On" if on("gpu_acceleration") else "Off (safe mode)",
                 "Turn off if the picture is black or broken. GeForce NOW turns it off by itself after two graphics crashes.",
                 self.toggle_gpu, "toggle"),
        ]
        if not self.bua:
            out += [
            Item("Updates (add-on and engine)", self.update_status,
                 "An update is out: press A to get it (your settings and sign-in are kept)." if getattr(self, "update_new", False) else
                 "Checked when Settings opens. A gets the newest add-on from GitHub and the newest engine.",
                 lambda: self.run_task("Updates", [sys.executable, os.path.join(FILES, "gfn-update.py")],
                                       after=lambda: (self._check_app(), self._check_updates())), "action"),
            ]
        out += [
            Item("Sign out of GeForce NOW", "Press A again to sign out" if time.time() - self.signout_at < 5 else None,
                 "Forgets your NVIDIA sign-in on this machine. You sign in again the next time GeForce NOW opens.",
                 self.sign_out, "action"),
        ]
        if not self.bua:
            out += [
            Item("Uninstall GeForce NOW", None,
                 "Removes GeForce NOW from EmulationStation. You choose what to keep first.",
                 self.open_uninstall, "choose"),
            ]
        out += [
            Item("Show the last launch's log", None, "What happened the last time GeForce NOW was opened.",
                 self.open_log, "action"),
            Item("Report a problem", None,
                 "Your logs become an issue on the add-on's GitHub page. No GitHub account needed.",
                 self.open_report, "choose"),
            Item("Save logs for help", getattr(self, "logs_status", None),
                 "Only saves the logs, settings and machine details (no sign-in details) as one zip in the share folder.",
                 self.save_logs, "action"),
        ]
        return out

    # --- actions ---
    # --- Report a problem: the logs become an issue on GitHub, through the relay ---
    # (gfn-report.py). Asked first whether the relay takes the add-on's logs;
    # then a title and what happened, everything that will be sent to read, and
    # only Send sends it.
    def report_mod(self):
        if not hasattr(self, "_report_mod"):
            import importlib.util
            spec = importlib.util.spec_from_file_location("gfnreport", os.path.join(FILES, "gfn-report.py"))
            self._report_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self._report_mod)
        return self._report_mod

    def open_report(self):
        self.rep_fields = {"title": "", "what": ""}
        self.rep_data, self.rep_msg, self.rep_issue = None, "", None
        self.rep_sel, self.rep_top = 0, 0
        self.rep_step = "checking"
        self.screen = "report"
        self.dirty = True

        def go():
            try:
                ok = self.report_mod().ready()
                self.rep_step = "form" if ok else "notready"
                self.rep_msg = "" if ok else "Sending logs isn't set up yet. Please try again another day."
            except Exception as e:
                self.rep_step, self.rep_msg = "notready", str(e)
            self.dirty = True
        threading.Thread(target=go, daemon=True).start()

    def report_rows(self):
        return [("title", "Title", self.rep_fields["title"] or "A few words, for example: A game won't start"),
                ("what", "What happened?", self.rep_fields["what"] or "What did you do, and in which game? You can leave this empty."),
                ("next", "Next", "Collects the logs and shows everything that will be sent."),
                ("cancel", "Cancel", "Back to Settings; nothing is sent.")]

    def report_next(self):
        if not self.rep_fields["title"]:
            self.rep_msg = "Give it a short title."
            self.rep_sel = 0
            return
        self.rep_step, self.rep_msg = "collecting", ""
        self.dirty = True

        def go():
            try:
                m = self.report_mod()
                self.rep_data = m.message(self.rep_fields["title"], self.rep_fields["what"], m.collect())
                self.rep_lines = m.preview(self.rep_data).split("\n")
                self.rep_top, self.rep_step = 0, "review"
            except Exception as e:
                self.rep_step, self.rep_msg = "failed", f"Couldn't collect the logs ({e})."
            self.dirty = True
        threading.Thread(target=go, daemon=True).start()

    def report_send(self):
        self.rep_step = "sending"
        self.dirty = True

        def go():
            try:
                r = self.report_mod().send(self.rep_data)
                self.rep_issue, self.rep_step = r, "sent"
            except Exception as e:
                self.rep_step, self.rep_msg = "failed", str(e)
            self.dirty = True
        threading.Thread(target=go, daemon=True).start()

    def report_press(self, b):
        st = self.rep_step
        if st in ("checking", "collecting", "sending"):
            return
        if st in ("notready", "sent"):
            if b in ("ok", "back"):
                self.screen = "main"
        elif st == "form":
            rows = self.report_rows()
            if b == "up":
                self.rep_sel = (self.rep_sel - 1) % len(rows)
            elif b == "down":
                self.rep_sel = (self.rep_sel + 1) % len(rows)
            elif b == "ok":
                k = rows[self.rep_sel][0]
                if k in ("title", "what"):
                    self.rep_msg = ""
                    self.open_text(k)
                elif k == "next":
                    self.report_next()
                else:
                    self.screen = "main"
            elif b == "back":
                self.screen = "main"
        elif st == "review":
            page = 14
            if b == "up":
                self.rep_top = max(0, self.rep_top - 3)
            elif b == "down":
                self.rep_top = min(max(0, len(self.rep_lines) - page), self.rep_top + 3)
            elif b == "left":
                self.rep_top = max(0, self.rep_top - page)
            elif b == "right":
                self.rep_top = min(max(0, len(self.rep_lines) - page), self.rep_top + page)
            elif b == "ok":
                self.report_send()
            elif b == "back":
                self.rep_step = "form"
        elif st == "failed":
            if b == "ok":
                self.rep_step = "review" if self.rep_data else "form"
            elif b == "back":
                self.rep_step = "form"

    def save_logs(self):
        self.logs_status = "Saving…"
        self.dirty = True

        def go():
            try:
                r = subprocess.run([sys.executable, os.path.join(FILES, "gfn-support-logs.py")],
                                   capture_output=True, text=True, timeout=60)
                name = r.stdout.strip()
                self.logs_status = f"Saved: {name}" if r.returncode == 0 and name else "Couldn't save"
            except Exception:
                self.logs_status = "Couldn't save"
            self.dirty = True
        threading.Thread(target=go, daemon=True).start()

    def toggle(self, key):
        set_cfg(key, not on(key))

    def cycle(self, key, choices):
        cur = str(cfg().get(key, choices[0])).lower()
        i = choices.index(cur) if cur in choices else 0
        i = (i - 1) % len(choices) if self.last_dir == "left" else (i + 1) % len(choices)
        v = choices[i]
        set_cfg(key, int(v) if v.isdigit() else v)

    def toggle_gpu(self):
        self.toggle("gpu_acceleration")
        try:   # a fresh start for the crash count
            os.remove(os.path.join(FILES, "gpu-state.json"))
        except OSError:
            pass

    def sign_out(self):
        if time.time() - self.signout_at > 5:
            self.signout_at = time.time()
            return
        self.signout_at = 0
        import shutil
        shutil.rmtree(os.path.join(FILES, "app-profile"), ignore_errors=True)
        self.task = {"title": "Sign out", "lines": ["Signed out: your NVIDIA sign-in was removed from this machine.",
                                                     "GeForce NOW asks you to sign in the next time it opens."],
                     "done": True, "ok": True, "start": time.time()}
        self.screen = "task"

    def toggle_3d(self):
        self.toggle("game_list_3d")
        if str(cfg().get("game_list", "library")) != "off":
            self.update_list()

    def toggle_entry(self, key, i):
        set_cfg(key, not entry_switches(cfg())[i])
        # the list changes now; EmulationStation shows it once Settings has closed
        try:
            subprocess.Popen(["python3", os.path.join(FILES, "Sync-GameList.py"), "entries"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError:
            pass

    def open_choose(self):
        gl = str(cfg().get("game_list", "library"))
        self.choose_sel = next((i for i, (k, _, _) in enumerate(LIST_CHOICES) if k == OLD_LISTS.get(gl, gl)), 0)
        self.screen = "choose"

    def open_log(self):
        noise = ("raster_decoder", "Fontconfig", "crashdump", "BifrostClient", "GroupMarkerNotSet",
                 "/usr/bin/xdg-open:", "ssl_client_socket", "egrep: warning")
        import re
        private = re.compile(r"(https?://[^\s'\"?]+)\?[^\s'\"]*")   # sign-in codes and ids
        try:
            with open(os.path.join(LOGDIR, "gfn.log"), errors="replace") as f:
                lines = [private.sub(r"\1?…", l.rstrip()) for l in f if l.strip() and not any(n in l for n in noise)]
        except OSError:
            lines = ["(no log yet: GeForce NOW hasn't been opened)"]
        self.log_lines = lines[-400:] or ["(the log is empty)"]
        self.log_top = max(0, len(self.log_lines) - self.log_rows())
        self.screen = "log"

    def close(self):
        self.quit = True

    # --- uninstalling: the uninstaller's questions as On/Off rows ---
    def uninstall_rows(self):
        return [("1", "Keep everything", "Your NVIDIA sign-in, the app's engine and the settings, for a reinstall."),
                ("2", "Keep the settings only", "Signs you out and removes the app's engine (about 300 MB)."),
                ("3", "Remove everything", "Nothing of GeForce NOW is left (Launch Single Game is kept)."),
                ("cancel", "Cancel", "Back to Settings; nothing is changed.")]

    def open_uninstall(self):
        self.un_sel = len(self.uninstall_rows()) - 1   # starts on Cancel
        self.screen = "uninstall"

    def uninstall_do(self, what):
        if what == "cancel":
            self.screen = "main"
            return
        # the uninstaller runs on its own a moment after Settings closes (it
        # removes this program too); what it does goes to the install log
        log_path = "/userdata/system/logs/gfn-install.log"
        try:
            out = open(log_path, "a")
        except OSError:
            out = subprocess.DEVNULL
        try:
            subprocess.Popen(["bash", "-c", 'sleep 3; exec bash "$0" "$@"', os.path.join(FILES, "uninstall.sh"),
                              "--from-app", f"--keep={what}"],
                             stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError:
            self.screen = "main"
            return
        self.close()

    # --- the keyboard: the SteamGridDB key, or text for a problem report ---
    KEYS = ["1234567890", "abcdefghij", "klmnopqrst", "uvwxyz"]
    KEY_ACTIONS = ["Delete", "Clear", "Save", "Cancel"]
    TEXT_KEYS = ["1234567890", "qwertyuiop", "asdfghjkl'", "zxcvbnm,.?"]
    TEXT_ACTIONS = ["Shift", "Space", "Delete", "Done", "Cancel"]

    def open_key(self):
        self.key_mode = "sgdb"
        self.key_text = str(cfg().get("steamgriddb_api_key") or "").strip()
        self.key_row, self.key_col = 0, 0
        self.screen = "key"

    def open_text(self, field):
        """The keyboard for the report's title or what happened."""
        self.key_mode = field
        self.key_text = self.rep_fields.get(field, "")
        self.key_shift = not self.key_text            # a capital to start with
        self.key_row, self.key_col = 1, 0
        self.screen = "key"

    def key_limit(self):
        return {"title": 80, "what": 2000}.get(getattr(self, "key_mode", "sgdb"), 64)

    def key_accepts(self, ch):
        if getattr(self, "key_mode", "sgdb") == "sgdb":
            return ch.isalnum()
        return ch.isprintable() and ch not in "\r\n"

    def type_char(self, ch):
        if self.screen == "key" and ch and self.key_accepts(ch) and len(self.key_text) < self.key_limit():
            if getattr(self, "key_shift", False) and ch.isalpha():
                ch = ch.upper()
                self.key_shift = False
            self.key_text += ch
            self.dirty = True

    def key_rows(self):
        if getattr(self, "key_mode", "sgdb") == "sgdb":
            return [list(r) for r in self.KEYS] + [self.KEY_ACTIONS]
        rows = [list(r.upper() if self.key_shift else r) for r in self.TEXT_KEYS]
        return rows + [self.TEXT_ACTIONS]

    def key_do(self, what):
        mode = getattr(self, "key_mode", "sgdb")
        if what == "Delete":
            self.key_text = self.key_text[:-1]
        elif what == "Clear":
            self.key_text = ""
        elif what == "Shift":
            self.key_shift = not self.key_shift
        elif what == "Space":
            self.type_char(" ")
        elif what == "Cancel":
            self.screen = "main" if mode == "sgdb" else "report"
        elif what in ("Save", "Done"):
            if mode == "sgdb":
                self.save_key()
            else:
                self.rep_fields[mode] = self.key_text.strip()
                self.screen = "report"
        else:
            self.type_char(what)

    def save_key(self):
        key = self.key_text.strip()
        set_cfg("steamgriddb_api_key", key)
        self._then_update = False
        if not key:
            self.screen = "main"
            return

        def after():
            # a good key: the list again, now with SteamGridDB's pictures
            self._then_update = bool(self.task.get("ok")) and str(cfg().get("game_list", "library")) != "off"
            if self._then_update:
                self.task["lines"].append("A: update the game list now, with SteamGridDB's pictures.")
        check = ("import sys; sys.path.insert(0, sys.argv[1]); import sgdb; "
                 "ok, w = sgdb.check_key(sys.argv[2]); print(w); sys.exit(0 if ok else 1)")
        self.run_task("Checking the SteamGridDB key", [sys.executable, "-c", check, FILES, key], after=after)

    # --- buttons: up, down, left, right, ok, back ---
    def press(self, b):
        self.dirty = True
        if self.screen == "main" and self.focus == "sections":
            n = len(SECTION_LAYOUT) + 1          # the groups, then Close Settings
            if b == "up":
                self.section = (self.section - 1) % n
            elif b == "down":
                self.section = (self.section + 1) % n
            elif b in ("ok", "right"):
                if self.section == len(SECTION_LAYOUT):
                    self.close()
                else:
                    self.focus, self.sel = "items", 0
            elif b == "back":
                self.close()
        elif self.screen == "main":
            items = self.items()
            n = len(items)
            if b == "up":
                self.sel = (self.sel - 1) % n
            elif b == "down":
                self.sel = (self.sel + 1) % n
            elif b in ("ok", "right", "left"):
                it = items[min(self.sel, n - 1)]
                self.last_dir = b
                if b == "left" and it.kind == "action":
                    self.focus = "sections"       # left on a plain action: back to the groups
                elif b == "ok" or it.kind in ("toggle", "choose"):
                    it.action()
            elif b == "back":
                self.focus = "sections"
        elif self.screen == "choose":
            if b == "up":
                self.choose_sel = (self.choose_sel - 1) % len(LIST_CHOICES)
            elif b == "down":
                self.choose_sel = (self.choose_sel + 1) % len(LIST_CHOICES)
            elif b == "ok":
                k = LIST_CHOICES[self.choose_sel][0]
                set_cfg("game_list", k)
                self.update_list(k)
            elif b == "back":
                self.screen = "main"
        elif self.screen == "key":
            rows = self.key_rows()
            if b == "up":
                self.key_row = (self.key_row - 1) % len(rows)
            elif b == "down":
                self.key_row = (self.key_row + 1) % len(rows)
            elif b == "left":
                self.key_col -= 1
            elif b == "right":
                self.key_col += 1
            elif b == "ok":
                row = rows[self.key_row]
                self.key_do(row[min(self.key_col, len(row) - 1) % len(row)])
            elif b == "delete":
                self.key_do("Delete")
            elif b == "save":
                self.key_do("Save")
            elif b == "back":
                self.screen = "main"
            row = rows[self.key_row]
            self.key_col = min(max(self.key_col, 0), len(row) - 1) if b in ("up", "down") else self.key_col % len(row)
        elif self.screen == "report":
            self.report_press(b)
        elif self.screen == "uninstall":
            rows = self.uninstall_rows()
            if b == "up":
                self.un_sel = (self.un_sel - 1) % len(rows)
            elif b == "down":
                self.un_sel = (self.un_sel + 1) % len(rows)
            elif b == "ok":
                self.uninstall_do(rows[self.un_sel][0])
            elif b == "back":
                self.screen = "main"
        elif self.screen == "task":
            if self.task and self.task["done"] and b in ("ok", "back"):
                if getattr(self, "_quit_after", False):   # uninstalled: nothing left to set
                    self.close()
                    return
                self.screen = "main"
                if getattr(self, "_then_update", False):
                    self._then_update = False
                    self.update_list()
        elif self.screen == "log":
            rows = self.log_rows()
            if b == "up":
                self.log_top = max(0, self.log_top - 1)
            elif b == "down":
                self.log_top = min(max(0, len(self.log_lines) - rows), self.log_top + 1)
            elif b == "left":
                self.log_top = max(0, self.log_top - rows)
            elif b == "right":
                self.log_top = min(max(0, len(self.log_lines) - rows), self.log_top + rows)
            elif b in ("ok", "back"):
                self.screen = "main"

    # ---------- drawing ----------
    def font(self, size, bold=False):
        key = (size, bold)
        if key not in self._fonts:
            names = (["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf", "OpenSans-Bold.ttf"] if bold
                     else ["DejaVuSans.ttf", "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf", "OpenSans-Regular.ttf"])
            path = None
            for n in names:
                hits = glob.glob(f"/usr/share/fonts/**/{n}", recursive=True)
                if hits:
                    path = hits[0]
                    break
            if not path:
                hits = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True) + \
                    glob.glob("/usr/share/emulationstation/resources/*.ttf")
                path = hits[0] if hits else None
            self._fonts[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
        return self._fonts[key]

    def u(self, x):
        """A size in 1080p units, for this screen."""
        return max(1, round(x * self.H / 1080))

    def background(self):
        if self._bg is None:
            bg = Image.new("RGB", (self.W, self.H), BG)
            glow = Image.new("RGB", (self.W, self.H), BG)
            d = ImageDraw.Draw(glow)
            d.ellipse((-self.W * 0.3, -self.H * 0.6, self.W * 0.55, self.H * 0.5), fill=(26, 40, 8))
            bg = Image.blend(bg, glow.filter(ImageFilter.GaussianBlur(self.u(160))), 0.9)
            d = ImageDraw.Draw(bg)
            d.rectangle((0, 0, self.u(10), self.H), fill=GREEN)
            self._bg = bg
        return self._bg.copy()

    def logo(self):
        if self._logo is None:
            try:
                im = Image.open(os.path.join(FILES, "gfn.png")).convert("RGBA")
                h = self.u(86)
                self._logo = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
            except Exception:
                self._logo = False
        return self._logo

    def text_w(self, d, s, f):
        return d.textlength(s, font=f)

    def wrap(self, d, s, f, w, lines=2):
        """s in up to `lines` lines of width w (the last one cut with … if it must be)."""
        out, cur = [], ""
        for word in s.split():
            nxt = (cur + " " + word) if cur else word
            if self.text_w(d, nxt, f) <= w or not cur:
                cur = nxt
            else:
                out.append(cur)
                cur = word
        if cur:
            out.append(cur)
        if len(out) > lines:
            out = out[:lines - 1] + [self.fit(d, " ".join(out[lines - 1:]), f, w)]
        return out

    def fit(self, d, s, f, w):
        if self.text_w(d, s, f) <= w:
            return s
        while s and self.text_w(d, s + "…", f) > w:
            s = s[:-1]
        return s + "…"

    def header(self, im, d, subtitle="Settings"):
        x0, y0 = self.u(90), self.u(60)
        lg = self.logo()
        if lg:
            im.paste(lg, (x0, y0), lg)
            x = x0 + lg.width + self.u(36)
        else:
            d.text((x0, y0), "GeForce NOW", font=self.font(self.u(56), True), fill=TEXT)
            x = x0 + self.u(420)
        d.line((x, y0 + self.u(8), x, y0 + self.u(78)), fill=(60, 66, 54), width=self.u(2))
        d.text((x + self.u(30), y0 + self.u(14)), subtitle, font=self.font(self.u(50), True), fill=TEXT)

    def button_hint(self, d, x, y, letter, words, colour):
        r = self.u(20)
        d.ellipse((x, y, x + 2 * r, y + 2 * r), fill=colour)
        f = self.font(self.u(22), True)
        d.text((x + r, y + r), letter, font=f, fill=BG, anchor="mm")
        f2 = self.font(self.u(26))
        d.text((x + 2 * r + self.u(12), y + r), words, font=f2, fill=TEXT, anchor="lm")
        return x + 2 * r + self.u(12) + self.text_w(d, words, f2) + self.u(46)

    def footer(self, d, hints):
        y = self.H - self.u(86)
        d.line((self.u(90), y - self.u(26), self.W - self.u(90), y - self.u(26)), fill=(40, 46, 34), width=self.u(2))
        x = self.u(90)
        for letter, words, colour in hints:
            x = self.button_hint(d, x, y, letter, words, colour)
        kb = "Keyboard: arrows  Enter  Esc"
        f = self.font(self.u(24))
        d.text((self.W - self.u(90) - self.text_w(d, kb, f), y + self.u(20)), kb, font=f, fill=DIM, anchor="lm")

    def draw(self):
        # cleared before drawing, not after: a change made while this frame
        # is drawn (a task finishing) still gets a frame of its own
        self.dirty = False
        im = self.background()
        d = ImageDraw.Draw(im)
        if self.screen == "log":
            self.draw_log(im, d)
        else:
            self.draw_main(im, d)
            if self.screen == "choose":
                self.draw_choose(im)
                d = ImageDraw.Draw(im)
            elif self.screen == "uninstall":
                self.draw_uninstall(im)
            elif self.screen == "report":
                self.draw_report(im)
            elif self.screen == "key":
                self.draw_key(im)
            elif self.screen == "task":
                self.draw_task(im)
        return im

    def section_note(self, name, items):
        """A short line under a group's name: where things stand."""
        by = {it.label: it.value for it in items}
        if name == "Game list":
            return by.get("Game list in EmulationStation") or ""
        if name == "Streaming":
            res = str(by.get("Stream resolution", "")).split(" (")[0]
            fps = str(by.get("Frame rate", ""))
            return f"{res} · {fps} fps" if fps[:1].isdigit() else f"{res} · {fps}"
        if name == "Controller":
            return "On" if str(by.get("Controller in GeForce NOW's menus", "")).startswith("On") else "NVIDIA's own"
        if name == "Add-on":
            return by.get("Updates (add-on and engine)") or ("Updated by BUA" if self.bua else "")
        return ""

    @staticmethod
    def value_colour(it):
        v = it.value or ""
        return GREEN if v.startswith("On") or (it.kind == "choose" and v != "Not set") \
            or v.endswith("available") or v.startswith("New engine") or v.startswith("Saved:") else DIM

    def draw_main(self, im, d):
        self.header(im, d)
        f_status = self.font(self.u(26))
        d.text((self.u(90), self.u(176)), self.fit(d, self.app_status, f_status, self.W - self.u(180)),
               font=f_status, fill=DIM)
        groups = self.sections()
        on_left = self.focus == "sections" and self.screen == "main"
        top = self.u(250)
        # --- the groups, down the left ---
        lx0, lx1 = self.u(90), self.u(520)
        row = self.u(100)
        entries = [(name, self.section_note(name, its)) for name, its in groups] + [("Close Settings", "Back to EmulationStation")]
        for i, (name, note) in enumerate(entries):
            y = top + i * row + (self.u(24) if i == len(groups) else 0)   # Close Settings a little apart
            chosen = i == self.section
            if chosen and on_left:
                d.rounded_rectangle((lx0, y, lx1, y + row - self.u(12)), radius=self.u(12), fill=GREEN)
            elif chosen:
                d.rounded_rectangle((lx0, y, lx1, y + row - self.u(12)), radius=self.u(12), fill=(34, 48, 18))
                d.rounded_rectangle((lx0, y, lx0 + self.u(8), y + row - self.u(12)), radius=self.u(4), fill=GREEN)
            ink = BG if chosen and on_left else TEXT
            d.text((lx0 + self.u(30), y + self.u(14)), name, font=self.font(self.u(34), True), fill=ink)
            if note:
                nc = (BG if chosen and on_left else GREEN if note.endswith("available") or note.startswith("New engine") else DIM)
                d.text((lx0 + self.u(30), y + self.u(56)), self.fit(d, note, self.font(self.u(22)), lx1 - lx0 - self.u(50)),
                       font=self.font(self.u(22)), fill=nc)
        d.line((lx1 + self.u(40), top, lx1 + self.u(40), self.H - self.u(140)), fill=(40, 46, 34), width=self.u(2))
        # --- the chosen group's settings, on the right ---
        rx0 = lx1 + self.u(80)
        rx1 = min(self.W - self.u(90), rx0 + self.u(1180))
        if self.section < len(groups):
            name, items = groups[self.section]
            self.sel = min(self.sel, len(items) - 1)
            d.text((rx0, top + self.u(2)), name, font=self.font(self.u(40), True), fill=TEXT)
            irow = min(self.u(118), (self.H - self.u(150) - (top + self.u(74))) // max(1, len(items)))
            fl, fh, fv = self.font(self.u(32), True), self.font(self.u(22)), self.font(self.u(30), True)
            for i, it in enumerate(items):
                y = top + self.u(74) + i * irow
                sel = i == self.sel and self.focus == "items" and self.screen == "main"
                if sel:
                    d.rounded_rectangle((rx0 - self.u(24), y, rx1, y + irow - self.u(12)), radius=self.u(12), fill=(34, 48, 18))
                    d.rounded_rectangle((rx0 - self.u(24), y, rx0 - self.u(16), y + irow - self.u(12)), radius=self.u(4), fill=GREEN)
                ink = TEXT if (sel or on_left or self.focus == "items") else DIM
                val_w = 0
                if it.value is not None:
                    val = it.value + ("  ›" if it.kind == "choose" else "")
                    val_w = self.text_w(d, val, fv)
                    d.text((rx1 - self.u(30), y + self.u(32)), val, font=fv, fill=self.value_colour(it), anchor="rm")
                elif it.kind == "action" and sel:
                    d.text((rx1 - self.u(30), y + self.u(32)), "›", font=fv, fill=GREEN, anchor="rm")
                # the name beside its value: a little smaller on a narrow screen, cut only as a last resort
                room = rx1 - rx0 - self.u(40) - (val_w + self.u(30) if val_w else 0)
                f_name, size = fl, self.u(32)
                while self.text_w(d, it.label, f_name) > room and size > self.u(24):
                    size -= 1
                    f_name = self.font(size, True)
                d.text((rx0 + self.u(10), y + self.u(14) + (self.u(32) - size) // 2), self.fit(d, it.label, f_name, room),
                       font=f_name, fill=ink)
                for j, line in enumerate(self.wrap(d, it.help, fh, rx1 - rx0 - self.u(60), 2 if irow >= self.u(112) else 1)):
                    d.text((rx0 + self.u(10), y + self.u(54) + j * self.u(28)), line, font=fh, fill=DIM)
        else:
            d.text((rx0, top + self.u(2)), "Close Settings", font=self.font(self.u(40), True), fill=TEXT)
            d.text((rx0, top + self.u(74)), "Back to EmulationStation. Your changes are already saved.",
                   font=self.font(self.u(26)), fill=DIM)
        if on_left:
            hints = [("A", "Close" if self.section == len(groups) else "Open", GREEN), ("B", "Close Settings", (200, 70, 60))]
        else:
            its = self.items()
            it = its[self.sel] if its else None
            word = "Change" if it and it.kind in ("toggle", "choose") else "Select"
            hints = [("A", word, GREEN), ("B", "Back", (200, 70, 60))]
        self.footer(d, hints)

    def panel(self, im, w, h):
        shade = Image.new("RGBA", im.size, (0, 0, 0, 170))
        im.paste(Image.alpha_composite(im.convert("RGBA"), shade).convert("RGB"))
        d = ImageDraw.Draw(im)
        x0, y0 = (self.W - w) // 2, (self.H - h) // 2
        d.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=self.u(18), fill=PANEL, outline=(60, 72, 44), width=self.u(2))
        d.rectangle((x0 + self.u(18), y0, x0 + w - self.u(18), y0 + self.u(5)), fill=GREEN)
        return d, x0, y0

    def draw_choose(self, im):
        row = min(self.u(96), (self.H - self.u(40) - self.u(220)) // len(LIST_CHOICES))
        w, h = self.u(1100), min(self.H - self.u(40), self.u(130) + len(LIST_CHOICES) * row + self.u(90))
        d, x0, y0 = self.panel(im, w, h)
        d.text((x0 + self.u(50), y0 + self.u(46)), "Game list in EmulationStation", font=self.font(self.u(40), True), fill=TEXT)
        cur = str(cfg().get("game_list", "library"))
        for i, (k, name, help_) in enumerate(LIST_CHOICES):
            y = y0 + self.u(130) + i * row
            sel = i == self.choose_sel
            if sel:
                d.rounded_rectangle((x0 + self.u(30), y, x0 + w - self.u(30), y + row - self.u(10)), radius=self.u(10), fill=(34, 48, 18))
            cx, cy, r = x0 + self.u(76), y + (row - self.u(10)) // 2, self.u(14)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=GREEN if sel or k == cur else DIM, width=self.u(3))
            if k == cur:
                d.ellipse((cx - r + self.u(7), cy - r + self.u(7), cx + r - self.u(7), cy + r - self.u(7)), fill=GREEN)
            k = row / self.u(96)   # smaller text when there are many choices
            d.text((x0 + self.u(112), y + round(self.u(12) * k)), name, font=self.font(round(self.u(32) * k), True), fill=TEXT)
            d.text((x0 + self.u(112), y + round(self.u(52) * k)), self.fit(d, help_, self.font(round(self.u(22) * k)), w - self.u(160)),
                   font=self.font(round(self.u(22) * k)), fill=DIM)
        d.text((x0 + self.u(50), y0 + h - self.u(58)), "A  Choose (the list updates)      B  Back",
               font=self.font(self.u(24)), fill=DIM)

    def draw_uninstall(self, im):
        rows = self.uninstall_rows()
        row = self.u(96)
        w, h = self.u(1100), self.u(150) + len(rows) * row + self.u(90)
        d, x0, y0 = self.panel(im, w, h)
        d.text((x0 + self.u(50), y0 + self.u(46)), "Uninstall GeForce NOW", font=self.font(self.u(40), True), fill=TEXT)
        d.text((x0 + self.u(50), y0 + self.u(100)), "Choose what to keep. Settings closes and GeForce NOW is removed.", font=self.font(self.u(24)), fill=DIM)
        for i, (k, name, help_) in enumerate(rows):
            y = y0 + self.u(150) + i * row
            sel = i == self.un_sel
            if sel:
                d.rounded_rectangle((x0 + self.u(30), y, x0 + w - self.u(30), y + row - self.u(10)), radius=self.u(10),
                                    fill=(70, 26, 20) if k == "3" else (34, 48, 18))
            name_col = (235, 120, 100) if k == "3" else TEXT
            d.text((x0 + self.u(60), y + self.u(12)), name, font=self.font(self.u(32), True), fill=name_col)
            d.text((x0 + self.u(60), y + self.u(52)), self.fit(d, help_, self.font(self.u(22)), w - self.u(300)),
                   font=self.font(self.u(22)), fill=DIM)
        d.text((x0 + self.u(50), y0 + h - self.u(58)), "A  Choose      B  Back",
               font=self.font(self.u(24)), fill=DIM)

    def draw_key(self, im):
        w, h = self.u(1240), self.u(800)
        d, x0, y0 = self.panel(im, w, h)
        mode = getattr(self, "key_mode", "sgdb")
        title, sub = {"sgdb": ("SteamGridDB key", "Free: make an account on steamgriddb.com, then Preferences > API."),
                      "title": ("Title", "A few words, for example: A game won't start"),
                      "what": ("What happened?", "What did you do, and in which game? You can leave this empty.")}[mode]
        d.text((x0 + self.u(50), y0 + self.u(40)), title, font=self.font(self.u(40), True), fill=TEXT)
        d.text((x0 + self.u(50), y0 + self.u(100)), sub, font=self.font(self.u(23)), fill=DIM)
        # the key so far (shown whole while typing: it's on your own screen)
        fx0, fy0 = x0 + self.u(50), y0 + self.u(150)
        d.rounded_rectangle((fx0, fy0, x0 + w - self.u(50), fy0 + self.u(70)), radius=self.u(10), fill=(12, 14, 10),
                            outline=GREEN, width=self.u(2))
        shown = self.key_text if self.key_text else ("(no key)" if mode == "sgdb" else "(nothing yet)")
        f = self.font(self.u(30), True)
        if self.key_text and self.text_w(d, shown, f) > w - self.u(160):
            shown = "…" + shown[-max(1, int(len(shown) * (w - self.u(200)) / max(1, self.text_w(d, shown, f)))):]   # the end, while typing
        d.text((fx0 + self.u(20), fy0 + self.u(35)), self.fit(d, shown, f, w - self.u(160)) + ("▏" if self.key_text else ""),
               font=f, fill=TEXT if self.key_text else DIM, anchor="lm")
        d.text((x0 + w - self.u(70), fy0 + self.u(35)), f"{len(self.key_text)}" + ("" if mode == "sgdb" else f"/{self.key_limit()}"),
               font=self.font(self.u(22)), fill=DIM, anchor="rm")
        rows = self.key_rows()
        ky = fy0 + self.u(100)
        cell = self.u(100)
        gap = self.u(10)
        for r, row in enumerate(rows):
            n = len(row)
            cw = cell if r < len(rows) - 1 else (w - self.u(100) - gap * (n - 1)) // n
            for i, ch in enumerate(row):
                x = x0 + self.u(50) + i * (cw + gap)
                y = ky + r * (self.u(80) + gap)
                sel = r == self.key_row and i == min(self.key_col, n - 1)
                lit = ch == "Shift" and getattr(self, "key_shift", False)
                d.rounded_rectangle((x, y, x + cw, y + self.u(80)), radius=self.u(8),
                                    fill=GREEN if sel else (60, 80, 30) if lit else (34, 40, 28))
                d.text((x + cw // 2, y + self.u(40)), ch, font=self.font(self.u(30 if len(ch) == 1 else 26), True),
                       fill=BG if sel else TEXT, anchor="mm")
        d.text((x0 + self.u(50), y0 + h - self.u(52)),
               "A  Type / choose     B  Back        Keyboard: type or paste, Backspace, Enter " + ("saves" if mode == "sgdb" else "is Done") + ", Esc",
               font=self.font(self.u(22)), fill=DIM)

    def draw_report(self, im):
        w, h = self.u(1500), self.u(880)
        d, x0, y0 = self.panel(im, w, h)
        st = self.rep_step
        d.text((x0 + self.u(50), y0 + self.u(40)), "Report a problem", font=self.font(self.u(40), True), fill=TEXT)
        fx, fw = x0 + self.u(50), w - self.u(100)
        f22, f26, f30b = self.font(self.u(22)), self.font(self.u(26)), self.font(self.u(30), True)
        y = y0 + self.u(110)

        def para(text, font=f26, fill=DIM, lines=4, gap=34):
            nonlocal y
            for line in self.wrap(d, text, font, fw, lines):
                d.text((fx, y), line, font=font, fill=fill)
                y += self.u(gap)
            y += self.u(10)
        if st in ("checking", "collecting", "sending"):
            para({"checking": "Checking the connection…", "collecting": "Collecting the logs…", "sending": "Sending…"}[st], f30b, TEXT)
            hint = ""
        elif st == "notready":
            para("Not available yet", f30b, TEXT)
            para(self.rep_msg)
            hint = "A or B  Back"
        elif st == "form":
            para("This is for problems with the add-on itself: installing or updating it, signing in, the controller or "
                 "on-screen keyboard, Settings, the game list or covers, or a game from the list that won't start.", f22, DIM, 3, 30)
            para("A game that lags, freezes or looks wrong while it streams is up to GeForce NOW and the game, and can't be fixed here.",
                 f22, DIM, 2, 30)
            for i, (k, name, val) in enumerate(self.report_rows()):
                rh = self.u(96)
                sel = i == self.rep_sel
                if sel:
                    d.rounded_rectangle((fx - self.u(20), y, x0 + w - self.u(30), y + rh - self.u(10)), radius=self.u(10), fill=(34, 48, 18))
                d.text((fx, y + self.u(10)), name, font=f30b, fill=TEXT)
                filled = (k == "title" and self.rep_fields["title"]) or (k == "what" and self.rep_fields["what"])
                d.text((fx, y + self.u(50)), self.fit(d, val, f22, fw - self.u(20)), font=f22, fill=TEXT if filled else DIM)
                y += rh
            if self.rep_msg:
                d.text((fx, y + self.u(4)), self.rep_msg, font=f26, fill=(235, 120, 100))
            hint = "A  Type / choose     B  Back"
        elif st == "review":
            para("This is everything that will be sent. Logins, tokens, email, IP and MAC addresses have been blanked. "
                 "It becomes a public issue on GitHub, where anyone can read it.", f22, DIM, 3, 30)
            box_top, box_bot = y, y0 + h - self.u(80)
            d.rounded_rectangle((fx - self.u(10), box_top, x0 + w - self.u(40), box_bot), radius=self.u(8), fill=(10, 12, 9))
            fm = self.font(self.u(20))
            lh = self.u(26)
            rows_fit = max(1, (box_bot - box_top - self.u(20)) // lh)
            for j, line in enumerate(self.rep_lines[self.rep_top:self.rep_top + rows_fit]):
                d.text((fx + self.u(6), box_top + self.u(10) + j * lh), self.fit(d, line, fm, fw - self.u(40)), font=fm,
                       fill=TEXT if not line.startswith("=====") else GREEN)
            more = len(self.rep_lines) - self.rep_top - rows_fit
            hint = f"A  Send     B  Back     Up / Down: scroll" + (f"  ({more} more lines)" if more > 0 else "")
        elif st == "sent":
            para("Sent", f30b, TEXT)
            iss = self.rep_issue or {}
            para(f"Thank you. Your log is issue #{iss.get('number', '?')}:")
            para(iss.get("url", ""), f26, GREEN)
            para("The developer will answer there.")
            hint = "A or B  Done"
        else:   # failed
            para("Not sent", f30b, TEXT)
            para(self.rep_msg)
            hint = "A  Try again     B  Back"
        if hint:
            d.text((fx, y0 + h - self.u(52)), hint, font=f22, fill=DIM)

    def draw_task(self, im):
        w, h = self.u(1300), self.u(700)
        d, x0, y0 = self.panel(im, w, h)
        t = dict(self.task or {})   # one look at it, so a frame never shows both "working" and "done"
        t["lines"] = list(t.get("lines", []))
        d.text((x0 + self.u(50), y0 + self.u(46)), t.get("title", ""), font=self.font(self.u(38), True), fill=TEXT)
        if not t.get("done"):
            # a turning ring of dots while it works, with how far it's got inside
            cx, cy = x0 + w - self.u(96), y0 + self.u(84)
            k = int((time.time() - t.get("start", 0)) * 8)
            for j in range(12):
                a = (j / 12) * 2 * math.pi
                r = self.u(6)
                c = GREEN if (k - j) % 12 < 4 else (50, 60, 40)
                px, py = cx + math.cos(a) * self.u(46), cy + math.sin(a) * self.u(46)
                d.ellipse((px - r, py - r, px + r, py + r), fill=c)
            if t.get("pct") is not None:
                d.text((cx, cy), f"{t['pct']}%", font=self.font(self.u(22), True), fill=TEXT, anchor="mm")
            state, col = "Working… this can take a while.", DIM
        else:
            state, col = ("Done." if t.get("ok") else "It didn't finish: see the lines above."), (GREEN if t.get("ok") else (230, 110, 90))
        f = self.font(self.u(24))
        room = w - self.u(100)
        wrapped = []
        for line in t.get("lines", [])[-14:]:
            words, cur = line.split(" "), ""
            for wd in words:
                nxt = (cur + " " + wd) if cur else wd
                if d.textlength(nxt, font=f) <= room or not cur:
                    cur = nxt
                else:
                    wrapped.append(cur); cur = "    " + wd
            wrapped.append(cur)
        rows = max(1, (h - self.u(124) - self.u(130)) // self.u(34))
        for i, line in enumerate(wrapped[-rows:]):
            d.text((x0 + self.u(50), y0 + self.u(124) + i * self.u(34)), self.fit(d, line, f, room), font=f, fill=(200, 204, 196))
        d.text((x0 + self.u(50), y0 + h - self.u(110)), state, font=self.font(self.u(28), True), fill=col)
        if t.get("done"):
            d.text((x0 + self.u(50), y0 + h - self.u(62)), "A or B  Back to Settings", font=self.font(self.u(24)), fill=DIM)

    def log_rows(self):
        return max(5, (self.H - self.u(360)) // self.u(32))

    def draw_log(self, im, d):
        self.header(im, d, "Last launch's log")
        f = self.font(self.u(22))
        rows = self.log_rows()
        for i, line in enumerate(self.log_lines[self.log_top:self.log_top + rows]):
            d.text((self.u(90), self.u(190) + i * self.u(32)), self.fit(d, line, f, self.W - self.u(180)), font=f, fill=(205, 208, 200))
        shown = f"lines {self.log_top + 1}–{min(len(self.log_lines), self.log_top + rows)} of {len(self.log_lines)}"
        d.text((self.W - self.u(90), self.u(150)), shown, font=self.font(self.u(22)), fill=DIM, anchor="rm")
        self.footer(d, [("↕", "Scroll", (120, 130, 110)), ("B", "Back", (200, 70, 60))])


# ---------- controller: straight from /dev/input ----------
EV_KEY, EV_ABS = 1, 3
EVENT = struct.Struct("llHHi")
PAD_BUTTONS = {304: "ok", 305: "back", 544: "up", 545: "down", 546: "left", 547: "right",
               # some pads: A/B as BTN_A/BTN_B under other names, Start = ok, Select = back
               315: "ok"}
ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 0, 1, 16, 17


def absinfo(fd, axis):
    try:
        import fcntl
        buf = bytearray(24)
        fcntl.ioctl(fd, 0x80184540 + axis, buf)
        _, lo, hi = struct.unpack_from("iii", buf)
        return lo, hi
    except Exception:
        return None


class Pads:
    """Gamepads' buttons, D-pads and left sticks as up/down/left/right/ok/back."""

    def __init__(self):
        self.devs = {}        # path -> fd
        self.ranges = {}      # (fd, axis) -> (lo, hi)
        self.stick = {}       # (fd, axis) -> -1/0/1
        self.last_scan = 0
        self.holding = {}     # source -> direction held (D-pad button, hat or stick)
        self.held_since, self.last_repeat, self.held_dir = 0, 0, None

    def scan(self):
        if time.monotonic() - self.last_scan < 2:
            return
        self.last_scan = time.monotonic()
        for p in glob.glob(os.path.join(INPUT, "event*")):
            if p in self.devs:
                continue
            try:
                fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                self.devs[p] = None
                continue
            self.devs[p] = fd
            for a in (ABS_X, ABS_Y):
                r = absinfo(fd, a)
                if r and r[1] > r[0]:
                    self.ranges[(fd, a)] = r

    def read(self):
        """Buttons pressed since the last call."""
        self.scan()
        fds = [fd for fd in self.devs.values() if fd is not None]
        out = []
        if not fds:
            return out
        try:
            ready, _, _ = select.select(fds, [], [], 0)
        except (OSError, ValueError):
            return out
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                for p, f in list(self.devs.items()):
                    if f == fd:
                        del self.devs[p]
                continue
            for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, typ, code, value = EVENT.unpack_from(data, i)
                if typ == EV_KEY and code in PAD_BUTTONS and value == 1:
                    out.append(PAD_BUTTONS[code])
                    if PAD_BUTTONS[code] in ("up", "down", "left", "right"):
                        self.holding[(fd, code)] = PAD_BUTTONS[code]
                elif typ == EV_KEY and code in PAD_BUTTONS and value == 0:
                    self.holding.pop((fd, code), None)
                elif typ == EV_ABS and code in (ABS_HAT0X, ABS_HAT0Y):
                    if value != 0:
                        d_ = {(ABS_HAT0Y, -1): "up", (ABS_HAT0Y, 1): "down",
                              (ABS_HAT0X, -1): "left", (ABS_HAT0X, 1): "right"}[(code, 1 if value > 0 else -1)]
                        out.append(d_)
                        self.holding[(fd, code)] = d_
                    else:
                        self.holding.pop((fd, code), None)
                elif typ == EV_ABS and (fd, code) in self.ranges:
                    lo, hi = self.ranges[(fd, code)]
                    mid, half = (lo + hi) / 2, (hi - lo) / 2
                    pos = -1 if value < mid - half * 0.6 else 1 if value > mid + half * 0.6 else 0
                    if pos != self.stick.get((fd, code), 0) and pos != 0:
                        d_ = {(ABS_Y, -1): "up", (ABS_Y, 1): "down", (ABS_X, -1): "left", (ABS_X, 1): "right"}[(code, pos)]
                        out.append(d_)
                        self.holding[(fd, code)] = d_
                    elif pos == 0:
                        self.holding.pop((fd, code), None)
                    self.stick[(fd, code)] = pos
        return [o for o in out if o] + self.repeat(bool(out))

    def repeat(self, fresh):
        """A direction held down repeats, as a held arrow key does."""
        now = time.monotonic()
        d_ = next(iter(self.holding.values()), None)
        if d_ != self.held_dir or fresh:
            self.held_dir, self.held_since, self.last_repeat = d_, now, now
            return []
        if d_ and now - self.held_since > 0.4 and now - self.last_repeat > 0.11:
            self.last_repeat = now
            return [d_]
        return []


# ---------- testing: each screen as a picture ----------
def shots(outdir, size=(1920, 1080)):
    os.makedirs(outdir, exist_ok=True)
    a = App(size)
    time.sleep(0.5)   # let the app check finish first, so the line below stays
    a.app_status = f"GeForce NOW add-on {cfg().get('version', '')} · Electron v39.2.4"
    a.update_status = "Up to date"
    a.draw().save(os.path.join(outdir, "1-main.png"))
    a.press("down"); a.press("ok"); a.press("down")
    a.draw().save(os.path.join(outdir, "2-main-moved.png"))
    a.focus, a.section, a.sel = "sections", 0, 0
    a.press("ok"); a.press("ok")
    a.press("down")
    a.draw().save(os.path.join(outdir, "3-game-list.png"))
    a.screen = "main"
    a.task = {"title": "Updating the game list", "lines": ["Reading your GeForce NOW library...", "42 games in your library.",
              "Pictures: 38 new", "3D boxes: 42 made"], "done": True, "ok": True, "start": time.time()}
    a.screen = "task"
    a.draw().save(os.path.join(outdir, "4-task.png"))
    a.screen = "main"
    a.open_key(); a.key_text = "3f9c2a71e0b84d"; a.key_row, a.key_col = 1, 3
    a.draw().save(os.path.join(outdir, "6-key.png"))
    a.screen = "main"
    a.focus, a.section, a.sel = "items", 3, 3
    a.open_uninstall(); a.un_sel = 0
    a.draw().save(os.path.join(outdir, "7-uninstall.png"))
    a.screen = "main"
    a.open_log()
    a.draw().save(os.path.join(outdir, "5-log.png"))


# ---------- on screen ----------
def main():
    if "--shot" in sys.argv:
        shots(sys.argv[sys.argv.index("--shot") + 1])
        return 0
    os.environ.setdefault("DISPLAY", ":0")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame
    except Exception:
        print("pygame isn't here", file=sys.stderr)
        return 3
    try:
        pygame.display.init()
        info = pygame.display.Info()
        size = (info.current_w or 1920, info.current_h or 1080)
        screen = pygame.display.set_mode(size, pygame.FULLSCREEN | pygame.NOFRAME)
        pygame.display.set_caption("GeForce NOW Settings")
        pygame.mouse.set_visible(False)
    except Exception as e:
        print(f"no screen for pygame: {e}", file=sys.stderr)
        return 3
    app = App(screen.get_size())
    pads = Pads()
    keys = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
            pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok",
            pygame.K_ESCAPE: "back", pygame.K_BACKSPACE: "back", pygame.K_q: "back"}
    pygame.key.set_repeat(400, 90)
    clock = pygame.time.Clock()
    started = time.monotonic()
    drawn = 0.0
    while not app.quit:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                app.quit = True
            elif ev.type == pygame.KEYDOWN and app.screen == "key" and ev.key in (pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                app.press("delete" if ev.key == pygame.K_BACKSPACE else "save")
            elif ev.type == pygame.KEYDOWN and app.screen == "key" and ev.key == pygame.K_v and (ev.mod & pygame.KMOD_CTRL):
                try:   # paste
                    pygame.scrap.init()
                    got = pygame.scrap.get(pygame.SCRAP_TEXT) or b""
                    for ch in got.decode("utf-8", "ignore").strip():
                        app.type_char(ch)
                except Exception:
                    pass
            elif ev.type == pygame.KEYDOWN and app.screen == "key" and ev.unicode and app.key_accepts(ev.unicode):
                app.type_char(ev.unicode)
            elif ev.type == pygame.KEYDOWN and ev.key in keys:
                app.press(keys[ev.key])
        # the controller (ignoring the press that opened Settings from EmulationStation)
        for b in pads.read():
            if time.monotonic() - started > 0.6:
                app.press(b)
        if app.screen == "task" and not (app.task or {}).get("done"):
            app.dirty = True          # the turning dots
        if app.dirty or time.monotonic() - drawn > 1:   # and once a second whatever happens
            drawn = time.monotonic()
            im = app.draw()
            screen.blit(pygame.image.frombuffer(im.tobytes(), im.size, "RGB"), (0, 0))
            pygame.display.flip()
        clock.tick(30)
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
