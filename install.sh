#!/bin/bash
# One-step installer for GeForce NOW on Batocera (and HippOS).
# Run it from the extracted zip folder in a terminal (F1 > Applications >
# xterm, or SSH):
#     bash "/userdata/GeForce NOW/install.sh"
# Or on its own, with nothing else next to it: it then downloads the newest
# release from GitHub into /userdata/GeForce NOW and installs that:
#     curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-batocera-hippos/main/install.sh -o /tmp/gfn-install.sh
#     bash /tmp/gfn-install.sh
# It copies the files into place and installs everything: the gfn
# system, NVIDIA's official GeForce NOW app (from NVIDIA's Flatpak
# repository, 2-3 GB the first time), Launch Single Game if you want it (it
# asks), and the shortcuts in F1 > Applications.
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
# Launch Single Game is left off and a newer release, if any, is installed.
ASK=1
[ "$OS" = hippos ] && ASK=''
can_ask() { [ -n "$ASK" ] && [ -t 0 ]; }
# Run from BUA (Batocera Unofficial Add-ons): BUA puts in its own "dialog"
# that shows the question on its screen and hands back the answer. Plain
# terminal prompts would wait unseen there, so questions go through dialog.
BUA=
[ "$(type -t dialog 2>/dev/null)" = function ] && BUA=1
ask_bua() {   # ask_bua <title> <text>: yes / no on BUA's screen (0 = yes)
    dialog --title "$1" --yesno "$2" 0 0
}
# on its own (no package next to it): the package comes from GitHub, below
STANDALONE=
[ -f "$ROOT/system/add-ons/gfn/Launch-GeForceNOW.sh" ] || STANDALONE=1
command -v python3 >/dev/null 2>&1 || fail "Python 3 is needed and wasn't found."

# Can this device run it? NVIDIA's GeForce NOW app for Linux is made for
# 64-bit PCs (x86_64) only, and comes as a Flatpak. See "Compatibility".
case "$(uname -m)" in
    x86_64|amd64) ;;
    *) fail "This device ($(uname -m)) can't run NVIDIA's GeForce NOW app: it's made for 64-bit PCs (x86_64) only. Nothing was installed." ;;
esac
if ! command -v flatpak >/dev/null 2>&1; then
    if [ "$OS" = hippos ]; then
        fail "Flatpak isn't installed, and NVIDIA's app comes as a Flatpak. Install it (sudo apt install flatpak), then run this again. Nothing was installed."
    fi
    fail "Flatpak isn't on this Batocera, and NVIDIA's app comes as a Flatpak (Batocera has it on 64-bit PCs). Nothing was installed."
fi
free_mb="$(df -Pm "$USERDATA" 2>/dev/null | awk 'NR==2 {print $4}')"
if [ -n "$free_mb" ] && [ "$free_mb" -lt 4000 ]; then
    say "Warning: only ${free_mb} MB free in $USERDATA. NVIDIA's app and the runtime it needs take about 3 GB."
fi
mem_mb="$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo 2>/dev/null)"
say "Device: $(uname -m), ${mem_mb:-?} MB memory."
if [ -n "$mem_mb" ] && [ "$mem_mb" -lt 3800 ]; then
    say "Warning: this device has less than 4 GB of memory. NVIDIA's app may be slow."
fi

# --- on its own: download the newest release and install that ---
# It's unpacked into /userdata/GeForce NOW, the same as unzipping it
# yourself, and its installer runs from there (asking its questions in this
# terminal, even when this script was piped into bash).
REPO="${GFN_REPO:-rmach89/gfn-batocera-hippos}"
if [ -n "$STANDALONE" ]; then
    command -v curl >/dev/null 2>&1 || fail "Nothing to install next to this script, and curl isn't here to download it. Download the zip from https://github.com/$REPO/releases/latest instead."
    say "No package next to this installer: getting the newest version from GitHub..."
    rel_json="$(curl -fsSL -m 20 -H 'Accept: application/vnd.github+json' "${GFN_RELEASE_API:-https://api.github.com/repos/$REPO/releases/latest}" 2>/dev/null)"
    read -r REL_VER REL_ZIP < <(printf '%s' "$rel_json" | python3 -c '
import json, sys
try:
    r = json.load(sys.stdin)
except Exception:
    sys.exit(0)
tag = str(r.get("tag_name", "")).lstrip("vV")
zips = [a.get("browser_download_url", "") for a in r.get("assets", []) if str(a.get("name", "")).lower().endswith(".zip")]
if tag and zips:
    print(tag, zips[0])
' 2>/dev/null)
    [ -n "$REL_ZIP" ] || fail "Couldn't get the newest release from GitHub (no internet, or no release with a zip yet). Nothing was installed."
    say "Downloading v$REL_VER..."
    TMPD="$(mktemp -d "$USERDATA/.gfn-download.XXXXXX" 2>/dev/null)" || fail "Couldn't make a folder in $USERDATA to download into."
    if ! curl -fL -m 900 --progress-bar -o "$TMPD/package.zip" "$REL_ZIP" \
       || ! python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$TMPD/package.zip" "$TMPD/x" 2>/dev/null; then
        rm -rf "$TMPD"; fail "Couldn't download or unpack v$REL_VER. Nothing was installed."
    fi
    NEW_INSTALL="$(find "$TMPD/x" -maxdepth 3 -name install.sh -path '*/install.sh' | head -n1)"
    PKG="$(dirname "$NEW_INSTALL" 2>/dev/null)"
    if [ -z "$NEW_INSTALL" ] || [ ! -f "$PKG/system/add-ons/gfn/Launch-GeForceNOW.sh" ]; then
        rm -rf "$TMPD"; fail "The download didn't look like an GeForce NOW package. Nothing was installed."
    fi
    DEST="$USERDATA/GeForce NOW"
    rm -rf "$DEST" && mv "$PKG" "$DEST" || { rm -rf "$TMPD"; fail "Couldn't put the package in $DEST."; }
    rm -rf "$TMPD"
    say "Unpacked v$REL_VER into $DEST. Running its installer..."
    if [ -n "$ASK" ] && [ -z "$BUA" ] && [ ! -t 0 ] && ( : < /dev/tty ) 2>/dev/null; then
        GFN_NO_UPDATE_CHECK=1 bash "$DEST/install.sh" < /dev/tty
    else
        GFN_NO_UPDATE_CHECK=1 bash "$DEST/install.sh"
    fi
    exit $?
fi

# --- a newer version on GitHub? ---
# The app's home: github.com/rmach89/gfn-batocera-hippos. Each version
# is a Release there with its zip. If a newer one than this package is out,
# it's offered (downloaded, unpacked and its installer run instead). No
# internet, or GitHub not answering: this package installs as usual.
# GFN_NO_UPDATE_CHECK=1 skips the check; GFN_UPDATE=yes / no answers
# the question ahead of time.
THIS_VERSION="$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$ROOT/system/add-ons/gfn/config.json" 2>/dev/null | head -n1)"
newer_than() {   # is $1 a later version than $2?
    [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n1)" = "$1" ]
}
if [ -z "$GFN_NO_UPDATE_CHECK" ] && [ -n "$THIS_VERSION" ] && command -v curl >/dev/null 2>&1; then
    say "This package: v$THIS_VERSION. Checking GitHub for a newer version..."
    latest_json="$(curl -fsSL -m 15 -H 'Accept: application/vnd.github+json' "${GFN_RELEASE_API:-https://api.github.com/repos/$REPO/releases/latest}" 2>/dev/null)"
    read -r LATEST LATEST_ZIP < <(printf '%s' "$latest_json" | python3 -c '
import json, sys
try:
    r = json.load(sys.stdin)
except Exception:
    sys.exit(0)
tag = str(r.get("tag_name", "")).lstrip("vV")
zips = [a.get("browser_download_url", "") for a in r.get("assets", []) if str(a.get("name", "")).lower().endswith(".zip")]
if tag and zips:
    print(tag, zips[0])
' 2>/dev/null)
    if [ -z "$LATEST" ]; then
        say "Couldn't reach GitHub (or no release there yet): installing this package."
    elif newer_than "$LATEST" "$THIS_VERSION"; then
        say "A newer version is out: v$LATEST (this package is v$THIS_VERSION)."
        GET="${GFN_UPDATE:-}"
        [ -z "$GET" ] && [ "$OS" = hippos ] && GET=yes   # nothing asked on HippOS: the newer one
        if [ -z "$GET" ] && [ -n "$BUA" ] && [ -n "$ASK" ]; then
            if ask_bua "GeForce NOW" "A newer version is out: v$LATEST (this package is v$THIS_VERSION). Download and install v$LATEST instead?"; then GET=yes; else GET=no; fi
        fi
        if [ -z "$GET" ]; then
            if can_ask; then
                read -r -p "Download and install v$LATEST instead? [Y/n] " a
                case "$a" in n|N|no|NO) GET=no ;; *) GET=yes ;; esac
            else
                GET=no
                say "(No one to ask here: installing this package. Run the installer in a terminal to get v$LATEST.)"
            fi
        fi
        if [ "$GET" = yes ]; then
            TMPD="$(mktemp -d "$USERDATA/.gfn-update.XXXXXX" 2>/dev/null)"
            if [ -n "$TMPD" ] && curl -fL -m 600 --progress-bar -o "$TMPD/update.zip" "$LATEST_ZIP" \
               && python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$TMPD/update.zip" "$TMPD/x" 2>/dev/null; then
                NEW_INSTALL="$(find "$TMPD/x" -maxdepth 3 -name install.sh -path '*/install.sh' | head -n1)"
                if [ -n "$NEW_INSTALL" ] && [ -f "$(dirname "$NEW_INSTALL")/system/add-ons/gfn/Launch-GeForceNOW.sh" ]; then
                    say "Running the v$LATEST installer..."
                    GFN_NO_UPDATE_CHECK=1 bash "$NEW_INSTALL"; rc=$?
                    rm -rf "$TMPD"
                    exit $rc
                fi
                say "The download didn't look like an GeForce NOW package: installing this one instead."
            else
                say "Couldn't download v$LATEST: installing this package instead."
            fi
            [ -n "$TMPD" ] && rm -rf "$TMPD"
        fi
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
for k, v in n.items():
    if k not in c or k in ("version", "_help"):
        c[k] = v
open(mine, "w").write(json.dumps(c, indent=2) + "\n")
MERGE_EOF
        continue
    fi
    cp -rf "$f" "$FILES/" || fail "Could not copy $name."
done
# fix Windows line endings on the installer, in case the zip was unpacked on a PC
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
say "NVIDIA's app downloads from NVIDIA (2-3 GB the first time): this can take a while."
GFN_SINGLE_LAUNCH="$SINGLE" bash "$FILES/Install-GeForceNOW.sh"
cat "$LOGDIR/gfn-install.log" 2>/dev/null
[ -f "$FILES/Uninstall-GeForceNOW.sh" ] || fail "GeForce NOW didn't install; see above."
if bash "$FILES/Setup-App.sh" --check >/dev/null 2>&1; then
    say "NVIDIA's GeForce NOW app is installed."
else
    say "NVIDIA's GeForce NOW app isn't installed yet; it's tried again the first time you pick GeForce NOW."
fi

echo
say "Done. GeForce NOW appears in the carousel after EmulationStation restarts."
if [ -z "$BUA" ] && can_ask; then
    say "To see it, restart EmulationStation from Main Menu > Quit > Restart EmulationStation."
    read -r -p "Press Enter to exit the installer. " _
fi
exit 0
