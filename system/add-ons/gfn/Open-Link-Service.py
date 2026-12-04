#!/usr/bin/env python3
"""Catches the web pages NVIDIA's app asks to open (its sign-in page).

NVIDIA's app (in Flatpak) opens its sign-in page with xdg-open inside its
sandbox, which looks for a web browser; Batocera has none, so the sign-in
just spins. Two ways in, both watched here while the app is open:

- sandbox/open-link: the app's "web browser" (Launch-GeForceNOW.sh sets
  BROWSER to it); it leaves the address in sandbox/inbox/. This is the way
  NVIDIA's app uses (seen on Batocera).
- the desktop's "open this link" service (org.freedesktop.portal.Desktop,
  OpenURI) on the session bus, which Flatpak apps may ask instead: played
  here when no other such service runs.

- the app's own output in gfn.log: when its xdg-open finds no browser, it
  prints "no method available for opening '<address>'" there. This is what
  NVIDIA's app does on Batocera (it starts xdg-open without the BROWSER
  setting), so it's the way that works there.

Each address is handed (once) to Signin-Helper.sh --url (which opens the GeForce NOW
sign-in window, or saves the address).

  Open-Link-Service.py <pid of the app>   (Launch-GeForceNOW.sh starts it)

Plain Python, no D-Bus libraries needed (Batocera and HippOS may not have them).
GFN_OPEN_LINK_HANDLER replaces what's run with the address (for testing).
"""
import os
import re
import select
import socket
import struct
import subprocess
import sys
import time

FILES = os.environ.get("GFN_HOME", "/userdata/system/add-ons/gfn")
HANDLER = os.environ.get("GFN_OPEN_LINK_HANDLER", "")
LOG = os.environ.get("GFN_LOG", "/userdata/system/logs/gfn.log")
INBOX = os.path.join(FILES, "sandbox", "inbox")
# left while the app is open when this system opens links itself (a desktop
# with a browser): the other ways in then leave the sign-in to it
SYSTEM_OPENS = os.path.join(FILES, "sandbox", ".system-opens-links")
# NVIDIA's sign-in address, as the app's xdg-open prints it (with its query:
# this service's own log lines stop at the "?", so they never match)
SIGNIN_RE = re.compile(r"https://[A-Za-z0-9.-]*nvidia\.com/[^\s'\"<>?]*(?:authorize|oauth|o-auth|login)[^\s'\"<>?]*\?[^\s'\"<>]+")
HANDED = set()
LOG_POS = [None]
NAME = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
OPENURI = "org.freedesktop.portal.OpenURI"


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  open-link service: " + msg + "\n")
    except OSError:
        pass


# ---------- D-Bus wire format (little-endian) ----------
ALIGN = {"y": 1, "b": 4, "n": 2, "q": 2, "i": 4, "u": 4, "x": 8, "t": 8, "d": 8,
         "s": 4, "o": 4, "g": 1, "a": 4, "(": 8, "{": 8, "v": 1, "h": 4}
FMT = {"y": "<B", "b": "<I", "n": "<h", "q": "<H", "i": "<i", "u": "<I", "x": "<q", "t": "<Q", "d": "<d", "h": "<I"}


def one_type(sig, i=0):
    """The end of the single complete type starting at sig[i]."""
    c = sig[i]
    if c == "a":
        return one_type(sig, i + 1)
    if c in "({":
        close = ")" if c == "(" else "}"
        j = i + 1
        while sig[j] != close:
            j = one_type(sig, j)
        return j + 1
    return i + 1


def split(sig):
    out, i = [], 0
    while i < len(sig):
        j = one_type(sig, i)
        out.append(sig[i:j])
        i = j
    return out


class W:
    def __init__(self):
        self.b = bytearray()

    def pad(self, n):
        self.b += b"\0" * (-len(self.b) % n)

    def put(self, t, v):
        c = t[0]
        self.pad(ALIGN[c])
        if c in FMT:
            self.b += struct.pack(FMT[c], int(v) if c != "d" else v)
        elif c in "so":
            e = v.encode()
            self.b += struct.pack("<I", len(e)) + e + b"\0"
        elif c == "g":
            e = v.encode()
            self.b += bytes([len(e)]) + e + b"\0"
        elif c == "v":
            sig, val = v
            self.put("g", sig)
            self.put(sig, val)
        elif c == "a":
            at = len(self.b)
            self.b += b"\0\0\0\0"
            inner = t[1:]
            self.pad(ALIGN[inner[0]])
            start = len(self.b)
            items = v.items() if inner[0] == "{" else v
            for it in items:
                self.put(inner, it)
            struct.pack_into("<I", self.b, at, len(self.b) - start)
        elif c in "({":
            for st, val in zip(split(t[1:-1]), v):
                self.put(st, val)


class R:
    def __init__(self, data, pos=0):
        self.d, self.p = data, pos

    def pad(self, n):
        self.p += -self.p % n

    def get(self, t):
        c = t[0]
        self.pad(ALIGN[c])
        if c in FMT:
            n = struct.calcsize(FMT[c])
            v = struct.unpack_from(FMT[c], self.d, self.p)[0]
            self.p += n
            return v
        if c in "so":
            n = struct.unpack_from("<I", self.d, self.p)[0]
            v = self.d[self.p + 4:self.p + 4 + n].decode("utf-8", "replace")
            self.p += 4 + n + 1
            return v
        if c == "g":
            n = self.d[self.p]
            v = self.d[self.p + 1:self.p + 1 + n].decode()
            self.p += 1 + n + 1
            return v
        if c == "v":
            sig = self.get("g")
            return sig, self.get(sig)
        if c == "a":
            n = self.get("u")
            inner = t[1:]
            self.pad(ALIGN[inner[0]])
            end = self.p + n
            out = []
            while self.p < end:
                out.append(self.get(inner))
            return dict(out) if inner[0] == "{" else out
        if c in "({":
            return tuple(self.get(st) for st in split(t[1:-1]))
        raise ValueError("type " + t)


def message(kind, serial, fields, sig="", body=()):
    """kind: 1 call, 2 return, 3 error, 4 signal. fields: {code: (type, value)}."""
    bw = W()
    for t, v in zip(split(sig), body):
        bw.put(t, v)
    if sig:
        fields = {**fields, 8: ("g", sig)}
    hw = W()
    hw.b += b"l" + bytes([kind, 0, 1]) + struct.pack("<II", len(bw.b), serial)
    hw.put("a(yv)", [(k, v) for k, v in sorted(fields.items())])
    hw.pad(8)
    return bytes(hw.b + bw.b)


class Bus:
    def __init__(self, address):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        for part in address.split(";"):
            kind, _, rest = part.partition(":")
            opts = dict(x.split("=", 1) for x in rest.split(",") if "=" in x)
            if kind != "unix":
                continue
            from urllib.parse import unquote
            if "path" in opts:
                self.sock.connect(unquote(opts["path"]))
                break
            if "abstract" in opts:
                self.sock.connect("\0" + unquote(opts["abstract"]))
                break
        else:
            raise OSError("no unix address in " + address)
        self.sock.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
        line = self._line()
        if not line.startswith(b"OK"):
            raise OSError("the bus said: " + line.decode(errors="replace"))
        self.sock.sendall(b"BEGIN\r\n")
        self.buf = b""
        self.serial = 0

    def _line(self):
        out = b""
        while not out.endswith(b"\r\n"):
            ch = self.sock.recv(1)
            if not ch:
                raise OSError("bus closed")
            out += ch
        return out

    def send(self, kind, fields, sig="", body=()):
        self.serial += 1
        self.sock.sendall(message(kind, self.serial, fields, sig, body))
        return self.serial

    def recv(self, timeout):
        """One message: (kind, serial, fields, body) or None after timeout."""
        while True:
            if len(self.buf) >= 16:
                blen, serial, flen = struct.unpack_from("<III", self.buf, 4)
                hlen = 16 + flen + (-(16 + flen) % 8)
                if len(self.buf) >= hlen + blen:
                    data, self.buf = self.buf[:hlen + blen], self.buf[hlen + blen:]
                    r = R(data, 12)
                    fields = {k: v[1] for k, v in r.get("a(yv)")}
                    sig = fields.get(8, "")
                    br = R(data[hlen:])
                    try:
                        body = [br.get(t) for t in split(sig)]
                    except Exception:
                        body = []
                    return data[1], serial, fields, body
            ready, _, _ = select.select([self.sock], [], [], timeout)
            if not ready:
                return None
            chunk = self.sock.recv(65536)
            if not chunk:
                raise OSError("bus closed")
            self.buf += chunk

    def call(self, dest, path, iface, member, sig="", body=()):
        s = self.send(1, {1: ("o", path), 2: ("s", iface), 3: ("s", member), 6: ("s", dest)}, sig, body)
        while True:
            m = self.recv(10)
            if m is None:
                raise OSError(member + ": no answer")
            kind, _, fields, b = m
            if kind in (2, 3) and fields.get(5) == s:
                if kind == 3:
                    raise OSError(member + ": " + str(fields.get(4)))
                return b


INTROSPECT = """<!DOCTYPE node PUBLIC "-//freedesktop//DTD D-BUS Object Introspection 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/introspect.dtd">
<node>
 <interface name="org.freedesktop.portal.OpenURI">
  <method name="OpenURI"><arg type="s" name="parent_window" direction="in"/><arg type="s" name="uri" direction="in"/><arg type="a{sv}" name="options" direction="in"/><arg type="o" name="handle" direction="out"/></method>
  <property name="version" type="u" access="read"/>
 </interface>
</node>
"""


def hand_over(uri):
    if uri in HANDED:
        return
    HANDED.add(uri)
    if not uri.lower().startswith(("https://", "http://")):
        log("NVIDIA's app asked to open something that isn't a web page; left alone: " + uri[:80])
        return
    cmd = HANDLER.split() + [uri] if HANDLER else ["bash", os.path.join(FILES, "Signin-Helper.sh"), "--url", uri]
    try:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as e:
        log(f"couldn't hand the page over ({e})")


def check_inbox():
    """Addresses the app's "web browser" (sandbox/open-link) left."""
    try:
        names = sorted(n for n in os.listdir(INBOX) if n.startswith("link-"))
    except OSError:
        return
    for n in names:
        p = os.path.join(INBOX, n)
        try:
            with open(p) as f:
                uri = f.read().strip()
            os.remove(p)
        except OSError:
            continue
        if uri:
            log("NVIDIA's app opened " + uri.split("?")[0] + " (with its web browser setting)")
            hand_over(uri)


def check_log():
    """The sign-in address in the app's output (gfn.log), written after we started."""
    try:
        size = os.path.getsize(LOG)
    except OSError:
        return
    if LOG_POS[0] is None or size < LOG_POS[0]:
        LOG_POS[0] = size if LOG_POS[0] is None else 0
        return
    if size == LOG_POS[0]:
        return
    try:
        with open(LOG, "rb") as f:
            f.seek(LOG_POS[0])
            chunk = f.read(size - LOG_POS[0])
    except OSError:
        return
    # only whole lines: a line still being written is read next time
    end = chunk.rfind(b"\n")
    if end < 0:
        return
    LOG_POS[0] += end + 1
    for m in SIGNIN_RE.finditer(chunk[:end].decode("utf-8", "replace")):
        uri = m.group(0)
        if uri not in HANDED:
            log("NVIDIA's app printed its sign-in page " + uri.split("?")[0] + " (no browser to open it)")
            hand_over(uri)


def serve(bus, app_pid):
    tokens = 0
    while True:
        if app_pid and not os.path.exists(f"/proc/{app_pid}"):
            return
        check_inbox()
        check_log()
        if bus is None:
            time.sleep(0.5)
            continue
        try:
            m = bus.recv(0.5)
        except OSError:
            bus = None
            continue
        if m is None:
            continue
        kind, serial, f, body = m
        if kind != 1:
            continue
        sender, iface, member, path = f.get(7, ""), f.get(2, ""), f.get(3, ""), f.get(1, "")
        reply = {5: ("u", serial), 6: ("s", sender)}

        def error(name, text):
            bus.send(3, {**reply, 4: ("s", name)}, "s", (text,))

        if iface in (OPENURI, "") and member == "OpenURI" and len(body) >= 2:
            uri, opts = body[1], body[2] if len(body) > 2 else {}
            tokens += 1
            token = str((opts.get("handle_token") or ("s", f"gfn{tokens}"))[1])
            req = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender.lstrip(":").replace(".", "_"), token)
            log("NVIDIA's app asked to open " + uri.split("?")[0])
            bus.send(2, reply, "o", (req,))
            hand_over(uri)
            bus.send(4, {1: ("o", req), 2: ("s", "org.freedesktop.portal.Request"), 3: ("s", "Response"), 6: ("s", sender)},
                     "ua{sv}", (0, {}))
        elif iface == "org.freedesktop.DBus.Properties" and member in ("Get", "GetAll"):
            want = body[0] if body else ""
            if want == OPENURI and (member == "GetAll" or (len(body) > 1 and body[1] == "version")):
                if member == "Get":
                    bus.send(2, reply, "v", (("u", 4),))
                else:
                    bus.send(2, reply, "a{sv}", ({"version": ("u", 4)},))
            else:
                error("org.freedesktop.DBus.Error.UnknownInterface", "only opening links is offered here")
        elif iface == "org.freedesktop.DBus.Introspectable" and member == "Introspect":
            bus.send(2, reply, "s", (INTROSPECT,))
        elif iface == "org.freedesktop.DBus.Peer" and member == "Ping":
            bus.send(2, reply)
        else:
            error("org.freedesktop.DBus.Error.UnknownMethod", f"{iface}.{member} isn't offered here")


def main():
    app_pid = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0
    os.makedirs(INBOX, exist_ok=True)
    try:
        os.remove(SYSTEM_OPENS)
    except OSError:
        pass
    for n in os.listdir(INBOX):   # anything left from before is stale
        try:
            os.remove(os.path.join(INBOX, n))
        except OSError:
            pass
    bus = None
    address = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    if address:
        try:
            bus = Bus(address)
            bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")
            # 4: don't queue. 1 = ours, else another service has it already
            got = bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
                           "su", (NAME, 4))
            if not got or got[0] != 1:
                bus = None
                if os.environ.get("GFN_BROWSER_HERE") == "1":
                    log("a web browser is installed: NVIDIA's sign-in is left to it")
                    open(SYSTEM_OPENS, "w").close()
                else:
                    log("the desktop's link service is running (no browser): it opens the sign-in window")
        except OSError as e:
            log(f"couldn't reach the session bus ({e})")
            bus = None
    log("ready to catch NVIDIA's sign-in page")
    check_log()   # from here on
    serve(bus, app_pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
