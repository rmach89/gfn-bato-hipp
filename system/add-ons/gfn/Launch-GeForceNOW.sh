#!/bin/bash
# Opens the GeForce NOW app (app/: NVIDIA's web player in a fullscreen,
# controller-friendly window, on the engine Build-Runtime.py sets up).
#   from the carousel (the gfn system):  Launch-GeForceNOW.sh --from-es <entry>
#     (a game's entry holds its GeForce NOW ID: the app goes straight to that game)
#   from F1 > Applications:               Launch-GeForceNOW.sh
# While it's open: hold View + Menu (Select + Start) for 2 seconds to close
# it (the app itself; Exit-Watcher.py as a backup). After it closes, an
# update downloaded meanwhile is installed, and the game list is brought up
# to date in the background (Sync-GameList.py --if-due).
FILES=/userdata/system/add-ons/gfn
LOGDIR=/userdata/system/logs
mkdir -p "$LOGDIR"
# (a problem report keeps the log of the launch before it)
[ "$1" = "--report" ] || : > "$LOGDIR/gfn.log"; exec >> "$LOGDIR/gfn.log" 2>&1   # appended to, so the helpers' lines aren't overwritten
echo "$(date): launching GeForce NOW${1:+ ($1${2:+ $(basename "$2")})}"
OS=batocera
[ -f "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" ] && OS=hippos

cfg() {   # cfg <key> <default>: a setting from config.json
    python3 - "$FILES/config.json" "$1" "$2" <<'PY' 2>/dev/null || echo "$2"
import json, sys
try:
    v = json.load(open(sys.argv[1])).get(sys.argv[2], sys.argv[3])
except Exception:
    v = sys.argv[3]
print(json.dumps(v) if isinstance(v, (list, dict)) else (str(v).lower() if isinstance(v, bool) else v))
PY
}

# GeForce NOW Settings from EmulationStation's list: the settings, fullscreen
if [ "$1" = "--from-es" ] && [ -f "$2" ] && grep -q '"open": *"settings"' "$2" 2>/dev/null; then
    echo "opening GeForce NOW Settings"
    exec bash "$FILES/gfn-settings.sh" --fullscreen
fi

# Report a problem (from Settings): the app opens a GitHub issue with this zip
REPORT=""
[ "$1" = "--report" ] && [ -f "$2" ] && REPORT="$2"

# a game from EmulationStation's list: its GeForce NOW ID (the app goes
# straight into it)
GAME_ID=""; GAME_SHORT=""; GAME_PARENT=""
if [ "$1" = "--from-es" ] && [ -f "$2" ]; then
    read -r GAME_ID GAME_SHORT GAME_PARENT < <(python3 -c 'import json, re, sys
try:
    g = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    sys.exit(0)
c = str(g.get("cmsId", ""))
ok = lambda v: re.sub(r"[^A-Za-z0-9._-]", "", str(v or "")) or "-"
if re.fullmatch(r"\d+", c):
    print(c, ok(g.get("shortName")), ok(g.get("parentGameId")))' "$2" 2>/dev/null)
    [ "$GAME_SHORT" = - ] && GAME_SHORT=""; [ "$GAME_PARENT" = - ] && GAME_PARENT=""
    [ -n "$GAME_ID" ] && echo "game from the list: $(basename "$2") (GeForce NOW ID $GAME_ID${GAME_SHORT:+, $GAME_SHORT}${GAME_PARENT:+, game $GAME_PARENT})"
    # its name, for the "Starting ..." screen
    [ -n "$GAME_ID" ] && export GFN_GAME_TITLE="$(python3 -c 'import json, sys
try:
    print(str(json.load(open(sys.argv[1], encoding="utf-8")).get("title", ""))[:120])
except Exception:
    pass' "$2" 2>/dev/null)"
fi

# an update finishing in the background (Settings > Updates): wait for it
for _ in $(seq 1 120); do [ -d "$FILES/update-staged.installing" ] || break; sleep 1; done

# the app's engine: set up by the installer; if it's missing (no internet
# then, or deleted), now.
BIN="$(python3 "$FILES/Build-Runtime.py" 2>>"$LOGDIR/gfn.log")"
if [ ! -x "$BIN" ]; then
    echo "The app's engine isn't here and couldn't be set up (see above)."
    exit 1
fi
echo "engine: $BIN (Electron $(python3 "$FILES/Build-Runtime.py" --version 2>/dev/null))"

# Back to the carousel afterwards: only with Launch Single Game on for gfn
# and no games in the list (with games, you come back to the list, as with
# any other system)
TRIGGER=""
GAMES="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("count",0))' "$FILES/gamelist-state.json" 2>/dev/null || echo 0)"
LS_SCRIPT=/userdata/system/configs/emulationstation/scripts/game-selected/launchsingle-launch.sh
LS_LIST=/userdata/system/launchsingle.systems
SINGLE=off
if [ -f "$LS_SCRIPT" ]; then
    if [ ! -f "$LS_LIST" ] || tr -d '\r' < "$LS_LIST" | grep -qx '[[:space:]]*gfn[[:space:]]*'; then SINGLE=on; fi
fi
if [ "$1" = "--from-es" ] && [ "$GAMES" = 0 ] && [ "$SINGLE" = on ] && [ "$(cfg return_to_carousel true)" != false ]; then
    TRIGGER="/tmp/gfn-app-closed.$$"
    rm -f "$TRIGGER"
    setsid python3 "$FILES/Return-To-Carousel.py" --armed "$TRIGGER" < /dev/null > /dev/null 2>&1 &
fi

# F1 > Applications shortcuts live in the system area, which a Batocera
# update replaces: put back any that went missing
if [ "$OS" = batocera ]; then
    APPS=/userdata/system/.local/share/applications
    restored=0
    for f in gfn-geforce-now.desktop gfn-settings.desktop; do
        if [ -f "$APPS/$f" ] && [ ! -f "/usr/share/applications/$f" ] && cp -f "$APPS/$f" "/usr/share/applications/$f" 2>/dev/null; then
            chmod 755 "/usr/share/applications/$f"; restored=$((restored+1))
        fi
    done
    [ "$restored" -gt 0 ] && { echo "Put back $restored F1 > Applications shortcut(s)."; rm -rf /userdata/system/.cache/menus; }
fi

# HippOS turns controller combos into key presses for EmulationStation;
# off while the app is open (Select+Start would reach the game as Esc)
HOTKEYS=""
if [ "$OS" = hippos ] && command -v hippos-hotkeys >/dev/null 2>&1; then
    HOTKEYS=hippos-hotkeys
    hippos-hotkeys --new-context gfn '{}' >/dev/null 2>&1 && echo "HippOS: its controller hotkeys are off while the app is open"
fi

# the engine wants the printing library, which Batocera doesn't have. Only
# that one library is added, and only when the system lacks it: Batocera
# Unofficial Add-ons' (BUA) copy for this machine when it has one, else the
# do-nothing stand-in (the same as Xbox Cloud Gaming's and Luna's). BUA's
# other libraries (its own Wayland, GTK, video decoding...) are never put in
# front of Batocera's.
case "$(uname -m)" in aarch64|arm64) LIBARCH=arm64; BUA_DEP=/userdata/system/add-ons/.dep/arm64 ;;
                      *) LIBARCH=x64; BUA_DEP=/userdata/system/add-ons/.dep ;; esac
if ldd "$BIN" 2>/dev/null | grep -q 'libcups.so.2 => not found'; then
    CUPS_DIR="$FILES/lib/$LIBARCH"
    if [ -f "$BUA_DEP/libcups.so.2" ]; then
        mkdir -p "$FILES/lib/bua-$LIBARCH" && ln -sfn "$BUA_DEP/libcups.so.2" "$FILES/lib/bua-$LIBARCH/libcups.so.2" \
            && LD_LIBRARY_PATH="$FILES/lib/bua-$LIBARCH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ldd "$BIN" 2>/dev/null | grep -q 'libcups.so.2 => /' \
            && CUPS_DIR="$FILES/lib/bua-$LIBARCH"
    fi
    export LD_LIBRARY_PATH="$CUPS_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    if [ "$CUPS_DIR" = "$FILES/lib/$LIBARCH" ]; then echo "using the stand-in printing library"; else echo "using BUA's printing library"; fi
fi

# the screen: Wayland when the system runs it (Batocera's Wayland builds),
# else X11 (config.json "display": auto / wayland / x11)
disp="$(cfg display auto)"
if [ "$disp" != x11 ] && [ -z "$WAYLAND_DISPLAY" ]; then
    for d in "$XDG_RUNTIME_DIR" /run /var/run "/run/user/$(id -u)"; do
        [ -n "$d" ] || continue
        s_="$(ls "$d"/wayland-[0-9] 2>/dev/null | head -n1)"
        if [ -S "$s_" ]; then export XDG_RUNTIME_DIR="$d" WAYLAND_DISPLAY="$(basename "$s_")"; break; fi
    done
fi
if [ "$disp" = x11 ]; then unset WAYLAND_DISPLAY; fi
if [ -n "$WAYLAND_DISPLAY" ]; then
    echo "display: Wayland ($WAYLAND_DISPLAY)"
else
    export DISPLAY="${DISPLAY:-:0}"
    # (the display's access key: HippOS's X display needs it)
    if [ -z "$XAUTHORITY" ] && [ -f "$HOME/.Xauthority" ]; then export XAUTHORITY="$HOME/.Xauthority"; fi
    echo "display: X11 ($DISPLAY)"
fi

ARGS=(--no-sandbox "--user-data-dir=$FILES/app-profile")
[ -n "$GAME_ID" ] && ARGS+=("--gfn-game=$GAME_ID")
[ -n "$GAME_SHORT" ] && ARGS+=("--gfn-short=$GAME_SHORT")
[ -n "$GAME_PARENT" ] && ARGS+=("--gfn-parent=$GAME_PARENT")
[ -n "$REPORT" ] && ARGS+=("--gfn-report=$REPORT")
[ "$(cfg gpu_acceleration true)" = false ] && echo "graphics acceleration: off (Settings)"
mkdir -p "$FILES/app-profile"
export GFN_HOME="$FILES" GFN_APP_LOG="$LOGDIR/gfn.log"
echo "running: $BIN ${ARGS[*]}"
cd "$(dirname "$BIN")" || exit 1
# the engine's own chatter stays out of the log, except real errors
setsid "$BIN" "${ARGS[@]}" > >(grep --line-buffered -v -E 'atom_cache|object_proxy|dbus/bus|Fontconfig|Failed to load URL|trace-warnings|^\s*$' | sed -u 's/^/  engine: /') 2>&1 &
APP=$!
setsid python3 "$FILES/Exit-Watcher.py" "$APP" < /dev/null > /dev/null 2>&1 &
wait "$APP"
echo "$(date): GeForce NOW closed (code $?)"
# a problem report: nothing else to do (Settings is still open behind it)
[ -n "$REPORT" ] && { [ -n "$HOTKEYS" ] && hippos-hotkeys --default-context >/dev/null 2>&1; exit 0; }
[ -n "$HOTKEYS" ] && hippos-hotkeys --default-context >/dev/null 2>&1

# an add-on update downloaded while it was open (Settings > Updates): installed now
if [ -f "$FILES/update-staged/.ready" ]; then
    echo "installing the update downloaded while GeForce NOW was open (in the background)"
    setsid python3 "$FILES/gfn-update.py" --apply < /dev/null > /dev/null 2>&1 &
fi

if [ -n "$TRIGGER" ]; then
    # while EmulationStation comes back, Launch Single Game mustn't start the app again
    echo gfn > /tmp/launchsingle_hold
    : > "$TRIGGER"
    setsid bash -c "sleep 5; rm -f '$TRIGGER'" < /dev/null > /dev/null 2>&1 &
fi

# the game list, brought up to date in the background (your library: each
# time; every game: every few days). EmulationStation reloads when it's done.
if [ "$(cfg game_list library)" != off ] || [ "$GAMES" != 0 ] || [ -f /tmp/gfn-picked-changed ]; then
    rm -f /tmp/gfn-picked-changed
    setsid bash -c "sleep 3; python3 '$FILES/Sync-GameList.py' --if-due" < /dev/null > /dev/null 2>&1 &
fi
if [ -f /tmp/gfn-gamelist-changed ]; then
    rm -f /tmp/gfn-gamelist-changed
    setsid bash -c "sleep 2; curl -s -m 5 http://127.0.0.1:1234/reloadgames" < /dev/null > /dev/null 2>&1 &
fi
exit 0
