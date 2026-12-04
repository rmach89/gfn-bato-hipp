#!/usr/bin/env python3
"""Closes NVIDIA's GeForce NOW app when View + Menu (Select + Start) are held
together on a controller, so you're back in EmulationStation without a
keyboard. NVIDIA's app has no exit of its own that a controller can reach
while a game streams.

  Exit-Watcher.py <pid>     watch while the process <pid> (the app) runs

It reads the controllers directly (/dev/input/event*), so it needs nothing
installed; controllers plugged in later are picked up too. The buttons are
only read, never taken: the game still gets them.

config.json:
  "exit_combo": true          false turns it off
  "exit_hold_seconds": 2      how long to hold both buttons
"""
import json, os, select, signal, struct, subprocess, sys, time

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
LOG = os.environ.get("GFN_LOG", "/userdata/system/logs/gfn.log")
APP_ID = "com.nvidia.geforcenow"
INPUT = os.environ.get("GFN_INPUT_DIR", "/dev/input")
EV_KEY = 0x01
BTN_SELECT, BTN_START, BTN_MODE = 314, 315, 316
# 64-bit: struct timeval (two longs) + type, code (unsigned short) + value (int)
EVENT = struct.Struct("llHHi")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  exit watcher: " + msg + "\n")
    except OSError:
        pass


def cfg():
    try:
        with open(os.path.join(FILES, "config.json"), encoding="utf-8") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except Exception:
        return {}


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def close_app(pid):
    log("View + Menu held: closing GeForce NOW")
    try:
        subprocess.run(["flatpak", "kill", APP_ID], timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass
    for _ in range(30):
        if not alive(pid):
            return
        time.sleep(0.1)
    # still there: the launcher's process and everything it started
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            if os.getpgid(pid) == os.getpgrp():
                raise OSError("same process group as this watcher")
            os.killpg(os.getpgid(pid), sig)
        except Exception:
            try:
                os.kill(pid, sig)
            except Exception:
                pass
        for _ in range(20):
            if not alive(pid):
                return
            time.sleep(0.1)


def signin_window_pids():
    """The GeForce NOW sign-in window's engine, if it's open (its main process)."""
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/cmdline", "rb") as f:
                argv = f.read().split(b"\0")
        except OSError:
            continue
        if any(a.startswith(b"--type=") for a in argv):
            continue      # its helper processes: the main one is enough
        try:
            exe = os.readlink(f"/proc/{d}/exe").encode()
        except OSError:
            exe = b""
        if b"signin-runtime/electron" in (argv[0] if argv else b"") or b"/signin-runtime/" in exe:
            out.append(int(d))
    return out


def close_signin_window(pids):
    for p in pids:
        try:
            os.kill(p, signal.SIGTERM)
        except OSError:
            pass
    log("View + Menu held: closed the sign-in window (NVIDIA's app stays open)")


def main():
    if len(sys.argv) < 2 or not sys.argv[1].isdigit():
        print(__doc__)
        return 2
    pid = int(sys.argv[1])
    c = cfg()
    if c.get("exit_combo", True) is False:
        return 0
    hold = float(c.get("exit_hold_seconds", 2) or 2)
    devices = {}      # path -> file descriptor
    pressed = {}      # fd -> set of buttons held
    since = None
    last_scan = 0
    warned = []
    while alive(pid):
        now = time.monotonic()
        if now - last_scan > 3:
            last_scan = now
            try:
                names = [n for n in os.listdir(INPUT) if n.startswith("event")]
            except OSError:
                names = []
            for n in names:
                p = os.path.join(INPUT, n)
                if p not in devices:
                    try:
                        devices[p] = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
                        pressed[devices[p]] = set()
                    except PermissionError:
                        devices[p] = None
                        if not warned:
                            warned.append(1)
                            # HippOS runs as a normal user: controllers need the "input" group
                            log(f"can't read {p} (no permission): View + Menu can't close the app. "
                                "Add this user to the 'input' group (sudo usermod -aG input $USER), then log in again.")
                    except OSError:
                        devices[p] = None
        fds = [fd for fd in devices.values() if fd is not None]
        try:
            ready, _, _ = select.select(fds, [], [], 0.2)
        except (OSError, ValueError):
            ready = []
            devices = {p: fd for p, fd in devices.items() if fd is None or _ok(fd)}
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                # unplugged
                for p, f in list(devices.items()):
                    if f == fd:
                        del devices[p]
                try:
                    os.close(fd)
                except OSError:
                    pass
                pressed.pop(fd, None)
                continue
            for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, typ, code, value = EVENT.unpack_from(data, i)
                if typ == EV_KEY and code in (BTN_SELECT, BTN_START):
                    if value:
                        pressed[fd].add(code)
                    else:
                        pressed[fd].discard(code)
        both = any({BTN_SELECT, BTN_START} <= s for s in pressed.values())
        if both:
            since = since or time.monotonic()
            if time.monotonic() - since >= hold:
                # the sign-in window open on top: View + Menu closes just it
                sw = signin_window_pids()
                if sw:
                    close_signin_window(sw)
                    since = None
                    for s_ in pressed.values():
                        s_.clear()
                    time.sleep(1)
                    continue
                close_app(pid)
                return 0
        else:
            since = None
    return 0


def _ok(fd):
    try:
        os.fstat(fd)
        return True
    except OSError:
        return False


if __name__ == "__main__":
    sys.exit(main())
