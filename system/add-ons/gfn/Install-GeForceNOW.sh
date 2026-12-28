#!/bin/bash
# GeForce NOW for Batocera
# Adds a "gfn" system to the EmulationStation carousel that opens the
# GeForce NOW app (NVIDIA's web player in a fullscreen, controller-friendly
# window; its engine is set up by Build-Runtime.py), installs Launch Single
# Game, and adds three shortcuts to
# F1 > Applications ("GeForce NOW" and "Uninstall GeForce NOW
# Gaming"). It puts nothing in the Ports menu (and clears entries older
# versions left there). Run by install.sh:
#     bash "/userdata/GeForce NOW/install.sh"
#
# It uses the files in /userdata/system/add-ons/gfn/ (from the zip):
#   gfn.png  gfn1.png  gfn-background.jpg (optional)
#   es_systems_gfn.cfg  gamelist.xml
#   Launch-GeForceNOW.sh  app/  config.json ...
# and sets up the app's engine (Electron: the one already here, else about 100 MB).
LOGDIR=/userdata/system/logs
LOG=$LOGDIR/gfn-install.log
mkdir -p "$LOGDIR"
# one install at a time: a second copy started meanwhile (a double tap, say)
# waits for the first, so they don't trip over each other
if command -v flock >/dev/null 2>&1; then
    exec 9>/tmp/gfn-install.lock
    if ! flock -n 9; then
        echo "GeForce NOW is already being installed; waiting for that to finish..."
        flock 9
        echo "Done (by the install that was already running)."
        exit 0
    fi
fi
exec > "$LOG" 2>&1
# three logs: gfn.log (each launch), gfn-gamelist.log and this one (installs,
# updates, the service); the older ones go
rm -f "$LOGDIR/gfn-signin.log" "$LOGDIR/gfn-boot.log" "$LOGDIR/gfn-runtime.log" "$LOGDIR/gfn-settings.log" "$LOGDIR/gfn-signin-url.txt"

FILES=/userdata/system/add-ons/gfn
ES=/userdata/system/configs/emulationstation
ROMS=/userdata/roms/gfn
LIST=/userdata/system/launchsingle.systems
LS_SCRIPT=/userdata/system/configs/emulationstation/scripts/game-selected/launchsingle-launch.sh
THEMES=/usr/share/emulationstation/themes
PORTS=/userdata/roms/ports
APPS=/userdata/system/.local/share/applications
SYSAPPS=/usr/share/applications   # where Batocera's F1 > Applications looks (system area)
GAME="GeForce NOW.gfn"
# Batocera or HippOS (a Debian-based system built like Batocera: same
# /userdata, same EmulationStation family). On HippOS EmulationStation runs
# as a normal user and every update replaces the system area, so nothing
# goes there: no theme art in system themes, no shortcuts in /usr, no
# service to put them back.
OS=batocera
[ -f "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos
# HippOS's desktop Start menu reads its shortcuts from here (HOME=/userdata there)
DESK_APPS=/userdata/.local/share/applications

echo "$(date): installing GeForce NOW"
if [ "$OS" = hippos ]; then
    echo "System: HippOS $(head -n1 "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" 2>/dev/null)"
else
    echo "System: Batocera $(head -n1 /usr/share/batocera/batocera.version 2>/dev/null)"
fi

# make sure the package files were copied over
missing=""
for f in gfn.png gfn-hippos.png gfn-hippos-logo.sh gfn-icon.png gfn-settings-icon.png gfn1.png es_systems_gfn.cfg gamelist.xml Launch-GeForceNOW.sh Exit-Watcher.py gfn-settings.sh gfn-settings-ui.py gfn-update.py gfn-report.py Return-To-Carousel.py uninstall.sh Sync-GameList.py launchbox.py sgdb.py gamebox3d.py gfn-service.sh config.json launchsingle/launchsingle-arm.sh launchsingle/launchsingle-launch.sh Build-Runtime.py app/main.js app/preload.js app/page-hooks.js app/package.json lib/x64/libcups.so.2 lib/arm64/libcups.so.2 store-icons/steam.png store-icons/epic.png store-icons/ubisoft.png store-icons/xbox.png store-icons/ea.png store-icons/battlenet.png store-icons/gog.png; do
    [ -s "$FILES/$f" ] || missing="$missing $f"
done
if [ -n "$missing" ]; then
    echo "Install failed: missing from $FILES:$missing"
    echo "Copy the zip's 'system' folder onto the Batocera share, then run this again."
    exit 1
fi

mkdir -p "$ES" "$ROMS/images" "$FILES/covers" || { echo "Install failed: could not create folders."; exit 1; }
[ -f "$FILES/covers/README.txt" ] || printf "Your own covers for GeForce NOW's game list.\nPut a picture here named after the game (Caliber.png) or its GeForce NOW ID (100200011.jpg),\nthen Settings > Update the game list now. It's used before any other cover.\n" > "$FILES/covers/README.txt"

# strip any Windows line endings picked up while copying, then set permissions
for f in es_systems_gfn.cfg gamelist.xml gfn-hippos-logo.sh Launch-GeForceNOW.sh Exit-Watcher.py gfn-settings.sh gfn-settings-ui.py gfn-update.py gfn-report.py Return-To-Carousel.py uninstall.sh Sync-GameList.py launchbox.py sgdb.py gamebox3d.py gfn-service.sh config.json launchsingle/launchsingle-arm.sh launchsingle/launchsingle-launch.sh Build-Runtime.py app/main.js app/preload.js app/page-hooks.js; do
    tr -d '\r' < "$FILES/$f" > "$FILES/$f.tmp" && mv "$FILES/$f.tmp" "$FILES/$f"
done
chmod +x "$FILES/gfn-service.sh" "$FILES/gfn-hippos-logo.sh" "$FILES/Launch-GeForceNOW.sh" "$FILES/Exit-Watcher.py" "$FILES/Build-Runtime.py" "$FILES/gfn-update.py" "$FILES/gfn-report.py" "$FILES/gfn-settings.sh" "$FILES/gfn-settings-ui.py" "$FILES/Return-To-Carousel.py" "$FILES/uninstall.sh" "$FILES/Sync-GameList.py"

# --- Launch Single Game (optional: install.sh asks; GFN_SINGLE_LAUNCH=yes/no) ---
# Two EmulationStation event scripts: when you pick a system that holds
# exactly one game, that game launches straight away.
SINGLE="${GFN_SINGLE_LAUNCH:-yes}"
LS_DIR="$ES/scripts"
LS_ARM="$LS_DIR/system-selected/launchsingle-arm.sh"
LS_WAS_INSTALLED=0
[ -f "$LS_SCRIPT" ] && [ -f "$LS_ARM" ] && LS_WAS_INSTALLED=1
# remember the choice (the app and the game list leave single launch alone without it)
python3 - "$FILES/config.json" "$SINGLE" <<'CFG_EOF' || true
import json, sys
p, single = sys.argv[1], sys.argv[2] == "yes"
try:
    c = json.load(open(p))
except Exception:
    c = {}
c["single_launch"] = single
open(p, "w").write(json.dumps(c, indent=2) + "\n")
CFG_EOF
if [ "$SINGLE" != yes ]; then
    echo "Launch Single Game: not installed (you chose to skip it)."
    # gfn out of its list, if this package put it there
    if [ -f "$FILES/added-to-list" ] && [ -f "$LIST" ]; then
        tr -d '\r' < "$LIST" | grep -vx '[[:space:]]*gfn[[:space:]]*' > "$LIST.tmp" && mv "$LIST.tmp" "$LIST"
        rm -f "$FILES/added-to-list"
        echo "Took gfn out of $LIST."
    fi
    if [ "$LS_WAS_INSTALLED" = 1 ] && [ ! -f "$LIST" ]; then
        echo "Note: Launch Single Game is installed with no $LIST, so every one-game system (gfn too) still opens straight away."
    fi
else
mkdir -p "$LS_DIR/system-selected" "$LS_DIR/game-selected"
# remove copies from a manual install so the scripts don't run twice
for f in "$LS_DIR/system-selected/arm.sh" "$LS_DIR/game-selected/launch.sh"; do
    if [ -f "$f" ] && grep -q launchsingle "$f"; then rm -f "$f"; fi
done
cp -f "$FILES/launchsingle/launchsingle-arm.sh" "$LS_ARM"
cp -f "$FILES/launchsingle/launchsingle-launch.sh" "$LS_SCRIPT"
chmod +x "$LS_ARM" "$LS_SCRIPT"
if [ "$LS_WAS_INSTALLED" = 1 ]; then
    echo "Launch Single Game was already installed; updated it."
else
    echo "Installed Launch Single Game."
fi
fi
# nothing of this package goes in Ports; remove entries older versions left there
rm -f "$PORTS/Install Launch Single Game.sh" "$PORTS/Uninstall Launch Single Game.sh" \
      "$PORTS/Install GeForce NOW.sh" "$PORTS/Uninstall GeForce NOW.sh"

# the gfn system
cp -f "$FILES/es_systems_gfn.cfg" "$ES/es_systems_gfn.cfg"

# one placeholder "game", its name and your artwork
echo "Placeholder for GeForce NOW. Launching it opens the GeForce NOW app." > "$ROMS/$GAME"
# the game list: the app's entry (description, developer, genre, players...)
# replaces an older one; anything else already in the list is kept
if [ ! -f "$ROMS/gamelist.xml" ]; then
    cp "$FILES/gamelist.xml" "$ROMS/gamelist.xml"
else
    python3 - "$ROMS/gamelist.xml" "$FILES/gamelist.xml" <<'GAMELIST_EOF' || cp -f "$FILES/gamelist.xml" "$ROMS/gamelist.xml"
import re, sys
mine, ours = sys.argv[1], sys.argv[2]
text = open(mine, encoding="utf-8", errors="replace").read()
entry = re.search(r"[ \t]*<game>.*?</game>\s*", open(ours, encoding="utf-8").read(), re.S).group(0)
if "</gameList>" not in text:
    raise SystemExit(1)
# drop the old entry for the app (by its path), keep the rest
text = re.sub(r"[ \t]*<game>(?:(?!</game>).)*?<path>\./GeForce NOW\.gfn</path>.*?</game>\s*", "", text, flags=re.S)
text = text.replace("</gameList>", entry + "</gameList>", 1)
open(mine, "w", encoding="utf-8").write(text)
GAMELIST_EOF
fi
# the entry's picture (screenshot/thumbnail): the cloud icon, square, fits the tile
cp -f "$FILES/gfn-icon.png" "$ROMS/images/gfn.png"
# GeForce NOW's and GeForce NOW Settings' own entries, as Settings' switches
# say, so updates and reinstalls keep the choice (no wait, no reload here)
GFN_ENTRIES_WAIT=0 GFN_ES_RELOAD=http://127.0.0.1:1/none python3 "$FILES/Sync-GameList.py" entries >/dev/null 2>&1 || true

# launch-single-game allow-list (only when it was chosen)
if [ "$SINGLE" != yes ]; then
    :
elif [ -f "$LIST" ]; then
    if tr -d '\r' < "$LIST" | grep -qx '[[:space:]]*gfn[[:space:]]*'; then
        echo "gfn is already in $LIST."
    else
        [ -n "$(tail -c 1 "$LIST")" ] && echo >> "$LIST"
        echo gfn >> "$LIST"
        touch "$FILES/added-to-list"
        echo "Added gfn to $LIST."
    fi
elif [ "$LS_WAS_INSTALLED" = 1 ]; then
    # you deleted the list on purpose: every one-game system auto-launches
    echo "No $LIST, so every one-game system auto-launches, including gfn."
else
    cat > "$LIST" <<'LIST_EOF'
# Launch Single Game: systems that open their game straight away when they
# hold exactly one game. One system short name per line (the same as its
# folder name under /userdata/roms, e.g. ports, nes, snes).
# Lines starting with # are ignored. Delete this file to allow every system.
gfn
LIST_EOF
    touch "$FILES/added-to-list"
    echo "Created $LIST with gfn."
fi

# links from an earlier install come down first (copying onto one of
# our own links would write over the app's own picture); put back after
bash "$FILES/gfn-service.sh" stop >/dev/null 2>&1
# theme artwork (best effort; on Batocera, gfn-service.sh puts the system
# themes' copies back at every boot)
# Themes look for a system's carousel logo and background by its name
# (gfn), sometimes in per-region folders (br/ jp/ us/) and as a "-w"
# variant, so put a copy everywhere the theme might look.
[ -f "$FILES/theme-installed.txt" ] || : > "$FILES/theme-installed.txt"

theme_put() {   # theme_put <source file> <destination>
    local src="$1" dest="$2"
    [ -f "$src" ] || return 0
    # back up a file the theme already had, once (mirrored under theme-backups)
    if [ -e "$dest" ] && [ ! -e "$FILES/theme-backups$dest" ] && ! grep -qxF "$dest" "$FILES/theme-installed.txt"; then
        mkdir -p "$(dirname "$FILES/theme-backups$dest")"
        cp -a "$dest" "$FILES/theme-backups$dest"
    fi
    if cp -f "$src" "$dest" 2>/dev/null; then
        grep -qxF "$dest" "$FILES/theme-installed.txt" || echo "$dest" >> "$FILES/theme-installed.txt"
    else
        echo "Could not copy to $dest"
    fi
}

# older versions also put a second logo in themes under another name: put
# back what the theme had there (or remove it), and drop the old copy
rm -f "$FILES/greenlight.png"
# the Uninstaller shortcut's files (uninstalling is in Settings since 2.0.28)
rm -f "$FILES/Uninstall-From-Menu.sh" "$FILES/gfn-uninstall-icon.png"
# Save logs for help (2.0.33 to 2.0.34): Report a problem sends the logs instead
rm -f "$FILES/gfn-support-logs.py"
if [ -f "$FILES/theme-installed.txt" ] && grep -q '/greenlight\.png$' "$FILES/theme-installed.txt"; then
    grep '/greenlight\.png$' "$FILES/theme-installed.txt" | while IFS= read -r dest; do
        if [ -e "$FILES/theme-backups$dest" ]; then cp -af "$FILES/theme-backups$dest" "$dest" 2>/dev/null; rm -f "$FILES/theme-backups$dest"
        else rm -f "$dest"; fi
    done
    grep -v '/greenlight\.png$' "$FILES/theme-installed.txt" > "$FILES/theme-installed.txt.new"; mv -f "$FILES/theme-installed.txt.new" "$FILES/theme-installed.txt"
fi

count=0
usr_changed=0
THEME_DIRS=("$THEMES"/* /userdata/themes/*)
if [ "$OS" = hippos ]; then
    # system themes are read-only for the HippOS user and replaced by updates
    THEME_DIRS=(/userdata/themes/*)
    echo "HippOS: themes in /userdata/themes get the carousel art here; HippOS's built-in themes are handled below."
fi
for theme in "${THEME_DIRS[@]}"; do
    [ -d "$theme" ] || continue
    case "$theme" in "$THEMES"/*) under_usr=1 ;; *) under_usr=0 ;; esac
    touched=0
    # Carbon-style themes (art/logos, art/background)
    if [ -d "$theme/art" ]; then
        mkdir -p "$theme/art/logos" 2>/dev/null || { echo "Could not create $theme/art/logos"; continue; }
        # carousel logo: the main folder plus any region folders the theme has
        for dir in "$theme/art/logos" "$theme/art/logos/br" "$theme/art/logos/jp" "$theme/art/logos/us"; do
            [ -d "$dir" ] || continue
            theme_put "$FILES/gfn.png" "$dir/gfn.png"
            theme_put "$FILES/gfn.png" "$dir/gfn-w.png"
        done
        theme_put "$FILES/gfn1.png" "$theme/art/logos/gfn1.png"
        # carousel background (must be .jpg), only in themes that have per-system backgrounds
        for dir in "$theme/art/background" "$theme/art/background/br" "$theme/art/background/jp" "$theme/art/background/us"; do
            [ -d "$dir" ] || continue
            theme_put "$FILES/gfn-background.jpg" "$dir/gfn.jpg"
        done
        touched=1
    fi
    # other themes: wherever the theme keeps a PNG logo for each system (found
    # by looking for its SNES logo), put the gfn logo beside it. Themes that
    # only use SVG logos will show the system's name instead.
    while IFS= read -r ref; do
        dir="$(dirname "$ref")"
        case "$dir" in "$theme/art/logos"|"$theme/art/logos/"*) continue ;; esac
        theme_put "$FILES/gfn.png" "$dir/gfn.png"
        touched=1
    done < <(find "$theme" -maxdepth 6 -type f -iname 'snes.png' 2>/dev/null | grep -i 'logo')
    if [ "$touched" = 1 ]; then
        count=$((count+1))
        [ "$under_usr" = 1 ] && usr_changed=1
    fi
done
echo "Copied the carousel logo (and background, where the theme has them) into $count theme(s)."

# --- HippOS: the logo in its built-in themes, except its main one ---
# HippOS's main theme (es-theme-hippos, the default) ships the GeForce NOW
# logo itself: the add-on never touches it. Its other built-in themes
# (es-theme-hippos-minimal...) get the add-on's logo, as below.
# Built-in themes are in HippOS's system area: only root can write there,
# and every HippOS update replaces it. HippOS lets its user run sudo without
# a password, so the logo goes in with "sudo -n" (never asks; skipped if it
# isn't allowed), and an EmulationStation start script puts it back after
# an update. The theme shows each system's art/<system>.svg, or .png when
# there's no .svg, tinted with its colour: the logo is gfn.png in white
# (gfn-hippos.png), so it comes out in the theme's colour.
HIPPOS_MAIN_THEME="${GFN_HIPPOS_MAIN_THEME:-es-theme-hippos}"
HIPPOS_LIST="$FILES/hippos-theme-files.txt"
HIPPOS_START="$ES/scripts/start/gfn-theme-logo.sh"
if [ "$OS" = hippos ]; then
    # the 1.1.24 test build's gfn.svg would be shown instead of the PNG: take it out
    if [ -s "$HIPPOS_LIST" ] && sudo -n true 2>/dev/null; then
        while IFS=$'\t' read -r dest src; do
            case "$dest" in *.svg) [ -e "$dest" ] && cmp -s "$src" "$dest" && sudo -n rm -f "$dest" 2>/dev/null && echo "Removed the earlier gfn.svg from $(dirname "$dest")" ;; esac
        done < "$HIPPOS_LIST"
    fi
    rm -f "$FILES/gfn.svg"
    # what we placed last time (to tell our copies from a logo HippOS ships)
    HIPPOS_PREV="$(cat "$HIPPOS_LIST" 2>/dev/null)"
    : > "$HIPPOS_LIST"
    # an older version put our logo in the main theme too: take our copy out
    # (only if it's still exactly ours: HippOS's own logo is never touched)
    printf '%s\n' "$HIPPOS_PREV" | while IFS=$'\t' read -r dest src; do
        case "$dest" in "$THEMES/$HIPPOS_MAIN_THEME/"*) ;; *) continue ;; esac
        [ -e "$dest" ] && [ -f "$src" ] && cmp -s "$src" "$dest" && ! grep -aq "hippos-ships-gfn" "$dest" 2>/dev/null \
            && sudo -n rm -f "$dest" 2>/dev/null && echo "Took the add-on's logo out of $HIPPOS_MAIN_THEME (HippOS ships its own)."
    done
    if sudo -n true 2>/dev/null; then
        placed=0
        for theme in "$THEMES"/*; do
            [ -d "$theme/art" ] || continue
            # HippOS's main theme has its own GeForce NOW logo
            [ "$(basename "$theme")" = "$HIPPOS_MAIN_THEME" ] && continue
            [ -f "$theme/art/snes.svg" ] || [ -f "$theme/art/snes.png" ] || continue
            src="$FILES/gfn-hippos.png"; dest="$theme/art/gfn.png"
            # a theme that ships its own gfn.svg keeps it (it'd be shown first anyway)
            if [ -e "$theme/art/gfn.svg" ]; then echo "$(basename "$theme") has its own GeForce NOW logo; left as it is."; continue; fi
            # a theme that ships its own gfn logo keeps it: HippOS's copy is tagged
            # "hippos-ships-gfn"; any logo there that we didn't put there is theirs too
            if [ -e "$dest" ] && { grep -aq "hippos-ships-gfn" "$dest" 2>/dev/null || ! printf '%s\n' "$HIPPOS_PREV" | grep -qF "$dest"$'\t'; }; then
                echo "$(basename "$theme") ships its own GeForce NOW logo; left as it is."; continue
            fi
            printf '%s\t%s\n' "$dest" "$src" >> "$HIPPOS_LIST"
            if sudo -n cp -f "$src" "$dest" 2>/dev/null; then placed=$((placed+1)); else echo "Could not place $dest"; fi
        done
        # a link to the add-on's own script (so an update of the add-on updates it too)
        mkdir -p "$ES/scripts/start" && rm -f "$HIPPOS_START" && ln -s "$FILES/gfn-hippos-logo.sh" "$HIPPOS_START"
        echo "HippOS: $HIPPOS_MAIN_THEME has its own GeForce NOW logo; the add-on's logo placed in $placed other built-in theme(s) (with sudo), put back after HippOS updates when EmulationStation starts."
    else
        rm -f "$HIPPOS_START"
        echo "HippOS: sudo needs a password here, so the built-in theme shows \"GeForce NOW\" as text (the app works the same)."
    fi
fi

# stop here if the important parts are missing, leaving the installer in place
# (the GeForce NOW entry's file can be gone on purpose: Settings > Top of the
# game list can hide it, so the game list itself is what's checked)
if [ ! -f "$ES/es_systems_gfn.cfg" ] || [ ! -x "$FILES/Launch-GeForceNOW.sh" ] || [ ! -f "$ROMS/gamelist.xml" ]; then
    echo "Install failed: the system file, launcher or game list is missing."
    exit 1
fi

# --- from 1.x: NVIDIA's Flatpak app and the sign-in window aren't used any more ---
# Web links the sign-in window was set to handle on HippOS go back first
# (in the home of the user EmulationStation runs as), then the old files go.
if [ -f "$FILES/Link-Handler.sh" ]; then
    lu="${GFN_HIPPOS_USER:-hippos}"
    if [ "$(id -u)" = 0 ] && id "$lu" >/dev/null 2>&1 && [ "$OS" = hippos ]; then
        lh="$(getent passwd "$lu" | cut -d: -f6)"
        runuser -u "$lu" -- env HOME="$lh" GFN_HOME="$FILES" bash "$FILES/Link-Handler.sh" remove 2>/dev/null
    else
        GFN_HOME="$FILES" bash "$FILES/Link-Handler.sh" remove 2>/dev/null
    fi
fi
old=""
for f in Setup-App.sh Link-Handler.sh Open-Link-Service.py Signin-Helper.sh Signin-Window.sh Signin-Engine.py \
         sandbox signin-app signin-runtime signin-runtime.new signin-profile .runtime-branch; do
    [ -e "$FILES/$f" ] && { rm -rf "${FILES:?}/$f"; old="$old $f"; }
done
[ -n "$old" ] && echo "Removed what 1.x used and 2.0 doesn't:$old"
rm -rf "$FILES/__pycache__"
if command -v flatpak >/dev/null 2>&1 && flatpak info com.nvidia.geforcenow >/dev/null 2>&1; then
    echo "Note: NVIDIA's GeForce NOW Flatpak app (used by 1.x) is still installed. GeForce NOW doesn't use it any more."
    echo "      To free its 2-3 GB: flatpak uninstall --delete-data com.nvidia.geforcenow  (or Uninstall, which offers it)"
fi

# --- the app's engine (Electron, the same as Xbox Cloud Gaming and Amazon Luna) ---
# If one is already here (theirs, or the system's) it's used as it is,
# nothing downloaded; otherwise it comes from Electron's GitHub releases
# (about 100 MB). Without internet now, it's set up the first time
# GeForce NOW opens. GFN_SKIP_APP=1 skips it here.
if [ -z "$GFN_SKIP_APP" ]; then
    if python3 "$FILES/Build-Runtime.py" >/dev/null; then
        echo "The GeForce NOW app is ready (Electron $(python3 "$FILES/Build-Runtime.py" --version 2>/dev/null))."
    else
        echo "Note: the app's engine isn't set up yet; it's tried again the first time GeForce NOW opens."
    fi
fi

# write the uninstaller into the add-on folder (not Ports; run uninstall.sh)
cat > "$FILES/Uninstall-GeForceNOW.sh" <<'UNINSTALL_EOF'
#!/bin/bash
# Removes GeForce NOW. Run by uninstall.sh, which asks first whether
# to keep Launch Single Game and passes the answer as
#   GFN_LAUNCHSINGLE=keep   (the default)  or  GFN_LAUNCHSINGLE=remove
LOGDIR=/userdata/system/logs
mkdir -p "$LOGDIR"
exec > "$LOGDIR/gfn-install.log" 2>&1

FILES=/userdata/system/add-ons/gfn
ES=/userdata/system/configs/emulationstation
ROMS=/userdata/roms/gfn
LIST=/userdata/system/launchsingle.systems
PORTS=/userdata/roms/ports

echo "$(date): removing GeForce NOW"
# our links in the system area come down first, before a theme's own
# pictures are put back (copying onto one of our links would write over the app's)
[ -f "$FILES/gfn-service.sh" ] && bash "$FILES/gfn-service.sh" stop >/dev/null 2>&1
# the games the game list added (files, pictures, entries)
if [ -f "$FILES/gamelist-state.json" ] && [ -f "$FILES/Sync-GameList.py" ]; then
    python3 "$FILES/Sync-GameList.py" off >/dev/null 2>&1 && echo "Removed the games from Batocera's list."
fi
rm -f "$ES/es_systems_gfn.cfg"
rm -f "$ROMS/GeForce NOW.gfn" "$ROMS/_GeForce NOW Settings.gfn" "$ROMS/gamelist.xml" "$ROMS/images/gfn.png" "$ROMS/images/gfn-settings.png" "$FILES/gamelist-state.json"
rmdir "$ROMS/images" "$ROMS" 2>/dev/null

# take gfn off the allow-list, only if the installer put it there
if [ -f "$FILES/added-to-list" ] && [ -f "$LIST" ]; then
    tr -d '\r' < "$LIST" | grep -vx '[[:space:]]*gfn[[:space:]]*' > "$LIST.tmp"
    mv "$LIST.tmp" "$LIST"
fi
rm -f "$FILES/added-to-list"

# put back theme files themes had before, remove the ones we added
if [ -f "$FILES/theme-installed.txt" ]; then
    while IFS= read -r dest; do
        [ -n "$dest" ] || continue
        saved="$FILES/theme-backups$dest"
        if [ ! -f "$saved" ]; then
            # older versions kept backups as theme-backups/<theme>/<file>
            tname="$(basename "$(dirname "$(dirname "$(dirname "$dest")")")")"
            saved="$FILES/theme-backups/$tname/$(basename "$dest")"
        fi
        if [ -f "$saved" ]; then cp -a "$saved" "$dest"; else rm -f "$dest"; fi
    done < "$FILES/theme-installed.txt"
fi
rm -rf "$FILES/theme-installed.txt" "$FILES/theme-backups"

# the app's engine and your NVIDIA sign-in: removed only when asked
# (GFN_REMOVE_APP=yes); also NVIDIA's Flatpak app that 1.x used, if it's still here
if [ "${GFN_REMOVE_APP:-no}" = yes ]; then
    rm -rf "$FILES/runtime" "$FILES/runtime.next" "$FILES/app-profile" "$FILES/library-pages" "$FILES/update-staged" "$FILES/gpu-state.json"
    echo "Removed the app's engine and your NVIDIA sign-in on this machine."
fi
if [ "${GFN_REMOVE_APP:-no}" = yes ] && command -v flatpak >/dev/null 2>&1 && flatpak info com.nvidia.geforcenow >/dev/null 2>&1; then
    # where 1.x put it: Batocera's system installation, HippOS's user's own
    scope=--system; [ "$(id -u)" = 0 ] || scope=--user
    fp() { flatpak "$@"; }
    if [ -f /usr/share/hippos/version ]; then
        scope=--user
        [ "$(id -u)" = 0 ] && fp() { runuser -l hippos -c "$(printf '%q ' flatpak "$@")"; }
    fi
    fp uninstall $scope -y --noninteractive --delete-data com.nvidia.geforcenow && echo "Removed NVIDIA's GeForce NOW Flatpak app (from 1.x)."
    fp uninstall $scope -y --noninteractive --unused >/dev/null 2>&1
fi
[ "${GFN_REMOVE_APP:-no}" = yes ] || echo "Kept the app's engine and your NVIDIA sign-in."

# remove the F1 > Applications shortcuts (both places), refresh F1's menu
rm -f /userdata/system/.local/share/applications/gfn-geforce-now.desktop \
      /userdata/system/.local/share/applications/gfn-uninstall.desktop \
      /userdata/system/.local/share/applications/gfn-settings.desktop \
      /usr/share/applications/gfn-geforce-now.desktop \
      /usr/share/applications/gfn-uninstall.desktop \
      /usr/share/applications/gfn-settings.desktop
rm -f /userdata/.local/share/applications/gfn-geforce-now.desktop \
      /userdata/.local/share/applications/gfn-uninstall.desktop \
      /userdata/.local/share/applications/gfn-settings.desktop
rm -rf /userdata/system/.cache/menus

# stop whatever put the shortcuts and art back at boot
SVC=/userdata/system/services/gfn
if [ -e "$SVC" ] || [ -L "$SVC" ]; then
    for svc in batocera-services hippos-services; do
        command -v $svc >/dev/null 2>&1 && { $svc stop gfn >/dev/null 2>&1; $svc disable gfn >/dev/null 2>&1; }
    done
    rm -f "$SVC"
    echo "Removed the gfn service."
fi
CUSTOM=/userdata/system/custom.sh
if [ -f "$CUSTOM" ] && grep -q '# gfn-boot-restore' "$CUSTOM"; then
    grep -v '# gfn-boot-restore' "$CUSTOM" > "$CUSTOM.tmp" && cat "$CUSTOM.tmp" > "$CUSTOM" && rm -f "$CUSTOM.tmp"
    echo "Took GeForce NOW's line out of $CUSTOM."
    if [ -f "$FILES/created-custom-sh" ] && ! grep -vqE '^[[:space:]]*(#.*)?$' "$CUSTOM"; then
        rm -f "$CUSTOM"; echo "Removed $CUSTOM (it only had that line)."
    fi
fi
rm -f "$FILES/created-custom-sh" "$FILES/persist-mode"

# HippOS: our logo in its built-in theme, and the start script that puts it back
if [ -s "$FILES/hippos-theme-files.txt" ]; then
    while IFS=$'\t' read -r dest src; do
        # only our own copy: never a logo HippOS ships (tagged "hippos-ships-gfn")
        [ -n "$dest" ] && [ -e "$dest" ] && cmp -s "$src" "$dest" && ! grep -aq "hippos-ships-gfn" "$dest" 2>/dev/null \
            && sudo -n rm -f "$dest" 2>/dev/null
    done < "$FILES/hippos-theme-files.txt"
fi
rm -f "$ES/scripts/start/gfn-theme-logo.sh" "$FILES/hippos-theme-files.txt"
# nothing of this package in Ports (also clears entries from older versions)
rm -f "$PORTS/Install GeForce NOW.sh" "$PORTS/Uninstall GeForce NOW.sh"

# Launch Single Game: keep unless asked to remove it
if [ "${GFN_LAUNCHSINGLE:-keep}" = "remove" ]; then
    rm -f "$ES/scripts/system-selected/launchsingle-arm.sh" "$ES/scripts/game-selected/launchsingle-launch.sh" /tmp/launchsingle_armed
    rm -f "$PORTS/Install Launch Single Game.sh" "$PORTS/Uninstall Launch Single Game.sh"
    rm -rf /userdata/system/launchsingle
    echo "Removed Launch Single Game. Your launchsingle.systems list was left in place."
else
    echo "Kept Launch Single Game."
fi

echo "Removed GeForce NOW."
echo "Your settings (config.json) and the package files are still in $FILES"
echo "Delete that folder to remove everything."

( sleep 2; curl -s http://127.0.0.1:1234/reloadgames ) >/dev/null 2>&1 &
exit 0
UNINSTALL_EOF
chmod +x "$FILES/Uninstall-GeForceNOW.sh"

# --- F1 > Applications shortcuts ---
# GeForce NOW and GeForce NOW Settings. Uninstalling is in Settings
# (Uninstall GeForce NOW), so there's no Uninstaller shortcut; one an
# earlier version added goes.
# Installed from Batocera Unofficial Add-ons (BUA): BUA updates and uninstalls
# it, so Settings has no Updates or Uninstall. Remembered in installed-by-bua,
# so the add-on's own updates keep it; installing by hand from a terminal
# (no GFN_NO_UPDATE_CHECK, which only the add-on's updater sets) takes it away.
[ -f "$FILES/installed-from-bua" ] && mv -f "$FILES/installed-from-bua" "$FILES/installed-by-bua"   # its name before 2.0.32
if [ -n "$GFN_FROM_BUA" ]; then
    : > "$FILES/installed-by-bua"
elif [ -z "$GFN_NO_UPDATE_CHECK" ]; then
    rm -f "$FILES/installed-by-bua"
fi
FROM_BUA=
[ -f "$FILES/installed-by-bua" ] && FROM_BUA=1
SHORTCUTS="gfn-geforce-now.desktop gfn-settings.desktop"
SHORTCUT_NAMES='"GeForce NOW" and "GeForce NOW Settings"'
rm -f "$APPS/gfn-uninstall.desktop" "$SYSAPPS/gfn-uninstall.desktop" "$DESK_APPS/gfn-uninstall.desktop" 2>/dev/null
mkdir -p "$APPS"
cat > "$APPS/gfn-geforce-now.desktop" <<DESKTOP_EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=GeForce NOW
Comment=Play GeForce NOW with a controller
Exec=/bin/bash $FILES/Launch-GeForceNOW.sh
Icon=$FILES/gfn-icon.png
Terminal=false
Categories=Game;batocera.linux;
DESKTOP_EOF
cat > "$APPS/gfn-settings.desktop" <<DESKTOP_EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=GeForce NOW Settings
Comment=Stream quality, game list, controller and updates
Exec=/bin/bash $FILES/gfn-settings.sh --window
Icon=$FILES/gfn-settings-icon.png
Terminal=false
Categories=Utility;batocera.linux;
DESKTOP_EOF
for f in $SHORTCUTS; do chmod 755 "$APPS/$f"; done
if [ "$OS" = hippos ]; then
    # HippOS's desktop has a Start menu that reads the user's own folder:
    # no copy in the system area needed
    mkdir -p "$DESK_APPS"
    for f in $SHORTCUTS; do
        sed 's/;batocera\.linux;/;/' "$APPS/$f" > "$DESK_APPS/$f" && chmod 755 "$DESK_APPS/$f"
    done
    echo "Added $SHORTCUT_NAMES to the desktop's Start menu."
# Batocera's F1 > Applications reads the system folder, so put a copy there too
elif mkdir -p "$SYSAPPS" 2>/dev/null && ( cd "$APPS" && cp -f $SHORTCUTS "$SYSAPPS/" ) 2>/dev/null; then
    for f in $SHORTCUTS; do chmod 755 "$SYSAPPS/$f"; done
else
    echo "Could not copy the shortcuts to $SYSAPPS."
fi
# make F1 re-read its menu
rm -rf /userdata/system/.cache/menus
[ "$OS" = hippos ] || echo "Added $SHORTCUT_NAMES to F1 > Applications."

# the system area forgets changes at every reboot, so
# gfn-service.sh links the theme art and F1 shortcuts there from
# /userdata at every boot:
#   - as a service, the way Batocera and HippOS run them: a link named gfn in
#     /userdata/system/services pointing at the add-on's gfn-service.sh
#     (batocera-services and hippos-services both follow links, and an update
#     of the add-on updates the service with it); shown in System settings >
#     Services. Batocera starts it at every boot (S99userservices); on HippOS
#     it puts the carousel logo back after a HippOS update.
#   - on a Batocera too old for services, from one marked line in
#     /userdata/system/custom.sh
SVC_DIR=/userdata/system/services
CUSTOM=/userdata/system/custom.sh
if [ -e "$SVC_DIR/symlink_manager" ] || [ -f /userdata/roms/ports/bua.sh ]; then
    echo "Batocera Unofficial Add-ons (BUA) is installed."
fi
MODE=custom
SERVICES=batocera-services
[ "$OS" = hippos ] && SERVICES=hippos-services
if command -v "$SERVICES" >/dev/null 2>&1; then
    # the service is a link to the add-on's own script (a copy or older link goes)
    chmod +x "$FILES/gfn-service.sh"
    mkdir -p "$SVC_DIR" && rm -f "$SVC_DIR/gfn" && ln -s "$FILES/gfn-service.sh" "$SVC_DIR/gfn" && MODE=service
elif [ "$OS" = hippos ]; then
    MODE=none
fi
if [ "$MODE" = none ]; then
    # HippOS without its service command: the logo comes back from EmulationStation's start script
    rm -f "$SVC_DIR/gfn"
    echo "HippOS: the carousel logo is put back after HippOS updates when EmulationStation starts."
elif [ "$MODE" = service ]; then
    "$SERVICES" enable gfn >/dev/null 2>&1 || echo "Note: couldn't switch on the gfn service; turn it on in System settings > Services."
    "$SERVICES" start gfn >/dev/null 2>&1 || bash "$SVC_DIR/gfn" start
    # a boot line left by an earlier version isn't needed any more
    if [ -f "$CUSTOM" ] && grep -q '# gfn-boot-restore' "$CUSTOM"; then
        grep -v '# gfn-boot-restore' "$CUSTOM" > "$CUSTOM.tmp" && cat "$CUSTOM.tmp" > "$CUSTOM" && rm -f "$CUSTOM.tmp"
    fi
    echo "The gfn service ($SVC_DIR/gfn -> $FILES/gfn-service.sh) keeps the shortcuts and carousel art (System settings > Services)."
else
    LINE='[ "$1" = "stop" ] || bash /userdata/system/add-ons/gfn/gfn-service.sh start >/dev/null 2>&1 &  # gfn-boot-restore (GeForce NOW: links its F1 shortcuts and carousel art at boot)'
    # added the way Batocera Unofficial Add-ons asks every add-on to: the file
    # made only when missing, and the line added at the end (custom.sh holds
    # every add-on's boot lines, so it's never rewritten)
    [ -f "$CUSTOM" ] || { echo "#!/bin/bash" > "$CUSTOM"; touch "$FILES/created-custom-sh"; }
    grep -q '# gfn-boot-restore' "$CUSTOM" || echo "$LINE" >> "$CUSTOM"
    chmod +x "$CUSTOM" 2>/dev/null
    bash "$FILES/gfn-service.sh" start
    echo "This Batocera has no services: keeping the shortcuts and carousel art with a line in $CUSTOM."
fi
echo "$MODE" > "$FILES/persist-mode"

# HippOS: EmulationStation runs as its own user (hippos), which opens GeForce
# NOW and Settings: the add-on's folders are that user's, as HippOS keeps
# its own (an install run as root would leave them read-only for it)
if [ "$OS" = hippos ] && [ "$(id -u)" = 0 ]; then
    hu="${GFN_HIPPOS_USER:-hippos}"
    if id "$hu" >/dev/null 2>&1; then
        hg="$(id -gn "$hu")"
        chown -R "$hu:$hg" "$FILES" "$ROMS" 2>/dev/null
        for f in "$LOGDIR"/gfn*.log; do [ -e "$f" ] && chown "$hu:$hg" "$f"; done
        echo "HippOS: the add-on's files belong to $hu (EmulationStation's user)."
    fi
fi
echo "Installed. Restart EmulationStation to see GeForce NOW in the carousel."
if [ -n "$FROM_BUA" ]; then echo "To remove it later: uninstall GeForce NOW from BUA,"
else echo "To remove it later: GeForce NOW Settings > Uninstall GeForce NOW,"; fi
echo "or run: bash /userdata/system/add-ons/gfn/uninstall.sh"

# refresh lists (best effort)
( sleep 2; curl -s http://127.0.0.1:1234/reloadgames ) >/dev/null 2>&1 &
exit 0
