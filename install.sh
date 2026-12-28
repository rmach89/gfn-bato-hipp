#!/bin/bash
# One-step installer for GeForce NOW on Batocera (and HippOS). Everything
# comes from this one script: in a terminal (F1 > Applications > xterm, or
# SSH), run
#     curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash
# It downloads the add-on from GitHub and installs it (there are no zip
# releases to download). Run it again to update. From a copy of the
# repository (git clone), it installs that copy.
# It copies the files into place and installs everything: the gfn
# system, the GeForce NOW app (NVIDIA's GeForce NOW web player in a
# fullscreen, controller-friendly window, on the Electron engine: about 100 MB
# the first time, nothing if Xbox Cloud Gaming or Luna already has one),
# Launch Single Game if you want it (it asks), and the shortcuts in
# F1 > Applications.
# Nothing goes in the Ports menu.
# The package folder is the one this script is in. Piped in (curl ... | bash)
# it isn't in any folder, so it downloads the package (standalone, below)
# rather than taking whatever folder it happens to be run from.
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
    ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
else
    ROOT=/nonexistent
fi
USERDATA=/userdata
FILES=$USERDATA/system/add-ons/gfn
LOGDIR=$USERDATA/system/logs

say()  { echo "[GeForce NOW] $*"; }
fail() { echo "[GeForce NOW] ERROR: $*" >&2; exit 1; }

[ -d "$USERDATA/system" ] || fail "This must be run on Batocera or HippOS ($USERDATA/system not found)."
OS=batocera
[ -f "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos
# On HippOS the installer asks nothing (its content downloader can't answer):
# Launch Single Game is left off and a newer version, if any, is installed.
ASK=1
[ "$OS" = hippos ] && ASK=''
can_ask() { [ -n "$ASK" ] && [ -t 0 ]; }
# Run from BUA (Batocera Unofficial Add-ons): BUA puts in its own "dialog"
# that shows the question on its screen and hands back the answer. Plain
# terminal prompts would wait unseen there, so questions go through dialog.
# BUA (Batocera Unofficial Add-ons) is running this: its app makes dialog a
# shell function, and BUA's own installer for GeForce NOW sets GFN_VIA_BUA=1
# (GFN_FROM_BUA=1 in its first version)
BUA=
declare -F dialog >/dev/null 2>&1 && BUA=1
[ -n "${GFN_VIA_BUA:-}${GFN_FROM_BUA:-}" ] && BUA=1
ask_bua() {   # ask_bua <title> <text>: yes / no on BUA's screen (0 = yes)
    dialog --title "$1" --yesno "$2" 0 0
}
# on its own (no package next to it): the package comes from GitHub, below
STANDALONE=
[ -f "$ROOT/system/add-ons/gfn/Launch-GeForceNOW.sh" ] || STANDALONE=1
command -v python3 >/dev/null 2>&1 || fail "Python 3 is needed and wasn't found."

# Can this device run it? The app's engine (Electron) is made for 64-bit
# PCs (x86_64) and 64-bit ARM (aarch64). See "Compatibility".
case "$(uname -m)" in
    x86_64|amd64|aarch64|arm64) ;;
    *) fail "This device ($(uname -m)) can't run the GeForce NOW app: it needs a 64-bit PC or 64-bit ARM device. Nothing was installed." ;;
esac
free_mb="$(df -Pm "$USERDATA" 2>/dev/null | awk 'NR==2 {print $4}')"
if [ -n "$free_mb" ] && [ "$free_mb" -lt 500 ]; then
    say "Warning: only ${free_mb} MB free in $USERDATA. The app's engine needs about 400 MB while it's set up."
fi
mem_mb="$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null)"
say "Device: $(uname -m), ${mem_mb:-?} MB memory."
if [ -n "$mem_mb" ] && [ "$mem_mb" -lt 3800 ]; then
    say "Warning: this device has less than 4 GB of memory. GeForce NOW may be slow."
fi

# --- getting the add-on: straight from GitHub (there are no zip releases) ---
# Run on its own (curl ... | bash, or a downloaded install.sh with nothing
# next to it), it downloads the add-on as it is on GitHub now (the main
# branch; GFN_BRANCH=<branch> for another), unpacks it in a temporary
# folder, runs that copy's installer and deletes the folder. Running it
# again is how you update.
# Run from a copy of the repository (git clone), it installs that copy, and
# first checks whether GitHub has a newer version (config.json's "version"):
# GFN_NO_UPDATE_CHECK=1 skips the check; GFN_UPDATE=yes / no answers it ahead.
# GFN_TAG=<tag> installs that tagged version instead (for a distribution that
# wants to pin one); Settings > Updates then follows that tag, not main.
REPO="${GFN_REPO:-rmach89/gfn-bato-hipp}"
BRANCH="${GFN_BRANCH:-main}"
TAG="${GFN_TAG:-}"
case "$TAG" in *[!A-Za-z0-9._-]*) fail "GFN_TAG can only hold letters, digits, dots, dashes and underscores." ;; esac
if [ -n "$TAG" ]; then
    ARCHIVE="${GFN_ARCHIVE_URL:-https://codeload.github.com/$REPO/tar.gz/refs/tags/$TAG}"
    RAW="${GFN_RAW_URL:-https://raw.githubusercontent.com/$REPO/$TAG}"
else
    ARCHIVE="${GFN_ARCHIVE_URL:-https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH}"
    RAW="${GFN_RAW_URL:-https://raw.githubusercontent.com/$REPO/$BRANCH}"
fi

# download the add-on into a temporary folder, then run its installer
fetch_and_run() {
    command -v curl >/dev/null 2>&1 || fail "curl isn't here to download the add-on from GitHub."
    TMPD="$(mktemp -d "$USERDATA/.gfn-download.XXXXXX" 2>/dev/null)" || fail "Couldn't make a folder in $USERDATA to download into."
    say "Downloading GeForce NOW from github.com/$REPO (${TAG:+tag }${TAG:-$BRANCH})..."
    if ! curl -fL -m 900 --progress-bar -o "$TMPD/gfn.tar.gz" "$ARCHIVE" \
       || ! python3 - "$TMPD/gfn.tar.gz" "$TMPD/x" <<'UNPACK_EOF' 2>/dev/null; then
import os, sys, tarfile
t = tarfile.open(sys.argv[1])
out = os.path.realpath(sys.argv[2])
for m in t.getmembers():
    target = os.path.realpath(os.path.join(out, m.name))
    if not (target == out or target.startswith(out + os.sep)) or m.issym() or m.islnk() or m.isdev():
        if m.issym() or m.islnk() or m.isdev():
            continue
        raise SystemExit("unsafe path in the download")
    t.extract(m, out)
UNPACK_EOF
        rm -rf "$TMPD"; fail "Couldn't download or unpack the add-on from GitHub (no internet?). Nothing was installed."
    fi
    PKG="$(find "$TMPD/x" -maxdepth 2 -name install.sh -path '*/install.sh' -exec dirname {} \; | head -n1)"
    if [ -z "$PKG" ] || [ ! -f "$PKG/system/add-ons/gfn/Launch-GeForceNOW.sh" ]; then
        rm -rf "$TMPD"; fail "The download didn't look like the GeForce NOW add-on. Nothing was installed."
    fi
    NEW_VER="$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$PKG/system/add-ons/gfn/config.json" 2>/dev/null | head -n1)"
    say "Got v${NEW_VER:-?}. Running its installer..."
    if [ -n "$ASK" ] && [ -z "$BUA" ] && [ ! -t 0 ] && ( : < /dev/tty ) 2>/dev/null; then
        GFN_NO_UPDATE_CHECK=1 GFN_TAG="$TAG" bash "$PKG/install.sh" < /dev/tty; rc=$?
    else
        GFN_NO_UPDATE_CHECK=1 GFN_TAG="$TAG" bash "$PKG/install.sh"; rc=$?
    fi
    rm -rf "$TMPD"
    exit $rc
}

if [ -n "$STANDALONE" ]; then
    fetch_and_run
fi

# a copy of the repository: is GitHub's newer?
THIS_VERSION="$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$ROOT/system/add-ons/gfn/config.json" 2>/dev/null | head -n1)"
newer_than() {   # is $1 a later version than $2?
    [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n1)" = "$1" ]
}
if [ -z "$GFN_NO_UPDATE_CHECK" ] && [ -n "$THIS_VERSION" ] && command -v curl >/dev/null 2>&1; then
    say "This copy: v$THIS_VERSION. Checking GitHub for a newer version..."
    LATEST="$(curl -fsSL -m 15 "$RAW/system/add-ons/gfn/config.json" 2>/dev/null | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' | head -n1)"
    if [ -z "$LATEST" ]; then
        say "Couldn't reach GitHub: installing this copy."
    elif newer_than "$LATEST" "$THIS_VERSION"; then
        say "A newer version is on GitHub: v$LATEST (this copy is v$THIS_VERSION)."
        GET="${GFN_UPDATE:-}"
        [ -z "$GET" ] && [ "$OS" = hippos ] && GET=yes   # nothing asked on HippOS: the newer one
        if [ -z "$GET" ] && [ -n "$BUA" ] && [ -n "$ASK" ]; then
            if ask_bua "GeForce NOW" "A newer version is on GitHub: v$LATEST (this copy is v$THIS_VERSION). Download and install v$LATEST instead?"; then GET=yes; else GET=no; fi
        fi
        if [ -z "$GET" ]; then
            if can_ask; then
                read -r -p "Download and install v$LATEST instead? [Y/n] " a
                case "$a" in n|N|no|NO) GET=no ;; *) GET=yes ;; esac
            else
                GET=no
                say "(No one to ask here: installing this copy. Run the installer in a terminal to get v$LATEST.)"
            fi
        fi
        [ "$GET" = yes ] && fetch_and_run
    else
        say "This is the newest version."
    fi
fi

if [ "$OS" = hippos ]; then
    say "Installing on HippOS $(head -n1 "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" 2>/dev/null): everything goes in /userdata."
else
    say "Installing on Batocera: nothing is saved into its system area; a service puts the F1 shortcuts and carousel art back at every boot."
fi
say "Copying files into place..."
mkdir -p "$FILES" "$LOGDIR" || fail "Could not create folders."
# reinstalling after an uninstall that kept the settings
if [ -f "$FILES/KEPT-FOR-REINSTALL.txt" ]; then
    rm -f "$FILES/KEPT-FOR-REINSTALL.txt"
    say "Found your kept settings; using them."
fi
# copy the package files, but keep an existing config.json (your settings)
for f in "$ROOT/system/add-ons/gfn/"*; do
    name="$(basename "$f")"
    if [ "$name" = "config.json" ] && [ -f "$FILES/config.json" ]; then
        say "Keeping your existing config.json."
        # new settings this version adds, and its version number
        python3 - "$FILES/config.json" "$f" <<'MERGE_EOF' 2>/dev/null
import json, sys
mine, new = sys.argv[1], sys.argv[2]
try:
    c, n = json.load(open(mine)), json.load(open(new))
except Exception:
    sys.exit(0)
# the two entries at the top of the list: list_app_entry and list_settings_entry
# (2.0.32), from settings_in_list (before 2.0.31) or list_entries (2.0.31)
old = str(c.pop("list_entries", "") or "").lower()
if old in ("both", "app", "settings", "none"):
    c.setdefault("list_app_entry", old in ("both", "app"))
    c.setdefault("list_settings_entry", old in ("both", "settings"))
if c.get("settings_in_list") is False:
    c.setdefault("list_settings_entry", False)
c.pop("settings_in_list", None)
for k, v in n.items():
    if k not in c or k in ("version", "_help"):
        c[k] = v
# settings this version dropped: NVIDIA's Flatpak app and its sign-in
# window are gone (2.0.0); force_x11 -> display earlier
for k in ("force_x11", "runtime", "no_sandbox", "app_args", "sign_in_helper", "sign_in_window"):
    c.pop(k, None)
if "sign_in_engine_download" in c:
    c["engine_download"] = c.pop("sign_in_engine_download")
# the "NVIDIA only" lists were dropped (2.0.22, 2.0.23): their games are all free-to-play
c["game_list"] = {"nvidia": "free", "library_nvidia": "library_free", "nvidia_free": "free", "library_nvidia_free": "library_free"}.get(c.get("game_list"), c.get("game_list", "library"))
open(mine, "w").write(json.dumps(c, indent=2) + "\n")
MERGE_EOF
        continue
    fi
    cp -rf "$f" "$FILES/" || fail "Could not copy $name."
done
# fix Windows line endings on the installer, in case the files were copied from a PC
tr -d '\r' < "$FILES/Install-GeForceNOW.sh" > "$FILES/Install-GeForceNOW.sh.tmp" \
    && mv "$FILES/Install-GeForceNOW.sh.tmp" "$FILES/Install-GeForceNOW.sh"

# Launch Single Game (optional): picking GeForce NOW in the carousel
# opens the app straight away instead of showing its game list first.
# Asked here; GFN_SINGLE_LAUNCH=yes or =no answers it ahead of time.
SINGLE="${GFN_SINGLE_LAUNCH:-}"
if [ -z "$SINGLE" ]; then
    # optional on both systems: off unless you ask for it. Installing again
    # keeps what you chose before (gfn already in launchsingle.systems).
    SINGLE=no
    tr -d '\r' 2>/dev/null < "$USERDATA/system/launchsingle.systems" | grep -qx '[[:space:]]*gfn[[:space:]]*' && SINGLE=yes
    if [ "$OS" = hippos ]; then
        # nothing asked on HippOS: no Launch Single Game (GFN_SINGLE_LAUNCH=yes adds it)
        SINGLE=no
        say "HippOS: Launch Single Game is left off (GFN_SINGLE_LAUNCH=yes bash install.sh adds it)."
    elif [ -n "$BUA" ]; then
        if ask_bua "Launch Single Game (optional)" "With it, picking GeForce NOW in the carousel opens the app straight away, and closing the app takes you back to the carousel. Without it, you see GeForce NOW's list first and press A on it. It only acts on GeForce NOW; your other systems behave as before. GeForce NOW works the same either way.

Install Launch Single Game?"; then SINGLE=yes; else SINGLE=no; fi
    elif can_ask; then
        cat <<'SINGLE_EOF'

------------------------------------------------------------------------
 Launch Single Game (optional)
------------------------------------------------------------------------
 What it is: a small add-on for EmulationStation. When you pick a system
 in the carousel that holds exactly one game, it starts that game for you
 instead of showing a list with one entry in it.

 With it (Yes):
   - Pick GeForce NOW in the carousel: the app opens straight away.
   - Close the app: you're back on the carousel.

 Without it (No):
   - Pick GeForce NOW in the carousel: you see its list, with one
     entry, "GeForce NOW". Press A on it to open the app.
   - Close the app: you're back on that list (B goes to the carousel).

 Good to know:
   - It only acts on the systems named in
     /userdata/system/launchsingle.systems. This installer adds just
     gfn, so your other systems behave as before. If you already use
     Launch Single Game for other systems, they're left as they are.
   - Once your games are in the GeForce NOW list (the game list is on
     by default and fills in after you've opened the app and your
     Library once), single launch is switched off for it automatically,
     so you see your games; it comes back if the list is turned off.
   - It's entirely up to you; GeForce NOW works the same either
     way. Pressing Enter keeps what you have now (No on a first install).
   - Changed your mind? Run this installer again and answer the other
     way. Your settings are kept.
------------------------------------------------------------------------
SINGLE_EOF
        if [ "$SINGLE" = yes ]; then
            read -r -p "Keep Launch Single Game? [Y/n] " a
            case "$a" in n|N|no|NO) SINGLE=no ;; esac
        else
            read -r -p "Install Launch Single Game? [y/N] " a
            case "$a" in y|Y|yes|YES) SINGLE=yes ;; esac
        fi
    fi
fi
case "$SINGLE" in no|n|N|NO|0|false) SINGLE=no ;; *) SINGLE=yes ;; esac
if [ "$SINGLE" = yes ]; then
    say "Installing GeForce NOW and Launch Single Game..."
else
    say "Installing GeForce NOW without Launch Single Game..."
fi
# Settings > Updates follows the tag this was installed from (GFN_TAG), else main
if [ -n "$TAG" ]; then echo "tag $TAG" > "$FILES/update-ref"; else rm -f "$FILES/update-ref"; fi
# GFN_FROM_BUA: installed from BUA (Install-GeForceNOW.sh writes installed-by-bua)
GFN_FROM_BUA="$BUA" GFN_SINGLE_LAUNCH="$SINGLE" bash "$FILES/Install-GeForceNOW.sh"
cat "$LOGDIR/gfn-install.log" 2>/dev/null
[ -f "$FILES/Uninstall-GeForceNOW.sh" ] || fail "GeForce NOW didn't install; see above."
if [ -x "$FILES/runtime/electron" ]; then
    say "The GeForce NOW app is ready (Electron $(python3 "$FILES/Build-Runtime.py" --version 2>/dev/null))."
else
    say "The GeForce NOW app's engine isn't set up yet; it's tried again the first time you pick GeForce NOW."
fi

echo
say "Done. GeForce NOW appears in the carousel after EmulationStation restarts."
if [ -z "$BUA" ] && can_ask; then
    say "To see it, restart EmulationStation from Main Menu > Quit > Restart EmulationStation."
    read -r -p "Press Enter to exit the installer. " _
fi
exit 0
