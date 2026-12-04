#!/bin/bash
# Opens NVIDIA's GeForce NOW app.
#   from the carousel (the gfn system):  Launch-GeForceNOW.sh --from-es <entry>
#     (a game's entry holds its GeForce NOW ID: the app goes straight to that game)
#   from F1 > Applications:               Launch-GeForceNOW.sh
# While it's open: hold View + Menu (Select + Start) for 2 seconds to close
# it (Exit-Watcher.py). After it closes, the game list is brought up to date
# in the background (Sync-GameList.py --if-due).
FILES=/userdata/system/add-ons/gfn
APP_ID=com.nvidia.geforcenow
LOGDIR=/userdata/system/logs
mkdir -p "$LOGDIR"
: > "$LOGDIR/gfn.log"; exec >> "$LOGDIR/gfn.log" 2>&1   # appended to, so the helpers' lines aren't overwritten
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

# GeForce NOW Settings from EmulationStation's list: the settings, fullscreen,
# not NVIDIA's app
if [ "$1" = "--from-es" ] && [ -f "$2" ] && grep -q '"open": *"settings"' "$2" 2>/dev/null; then
    echo "opening GeForce NOW Settings"
    exec bash "$FILES/gfn-settings.sh" --fullscreen
fi

# a game from EmulationStation's list: what the app needs to start it
ROUTE=""
if [ "$1" = "--from-es" ] && [ -f "$2" ]; then
    ROUTE="$(python3 - "$2" <<'PY' 2>/dev/null
import json, re, sys, urllib.parse
try:
    g = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    sys.exit(0)
cms = str(g.get("cmsId", ""))
if not re.fullmatch(r"\d+", cms):
    sys.exit(0)
q = lambda s: urllib.parse.quote(str(s or ""), safe="")
print(f"#?cmsId={cms}&launchSource=External&shortName={q(g.get('shortName'))}&parentGameId={q(g.get('parentGameId'))}")
PY
)"
    [ -n "$ROUTE" ] && echo "game from the list: $(basename "$2") ($ROUTE)"
fi

# NVIDIA's app: installed by the installer; if it's missing (deleted, or the
# install was cut short), install it now
if ! bash "$FILES/Setup-App.sh" --check >/dev/null 2>&1; then
    echo "NVIDIA's GeForce NOW app isn't installed: installing it now (this takes a while the first time)"
    bash "$FILES/Setup-App.sh" || { echo "Could not install NVIDIA's app; see above."; exit 1; }
fi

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
    for f in gfn-geforce-now.desktop gfn-settings.desktop gfn-uninstall.desktop; do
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

# what NVIDIA's app is started with
ARGS=()
case "$(cfg no_sandbox auto)" in
    true) ARGS+=(--no-sandbox) ;;
    auto) [ "$(id -u)" = 0 ] && ARGS+=(--no-sandbox) ;;
esac
while IFS= read -r a; do [ -n "$a" ] && ARGS+=("$a"); done < <(python3 -c '
import json, sys
try:
    for a in json.load(open(sys.argv[1])).get("app_args") or []:
        print(a)
except Exception:
    pass' "$FILES/config.json" 2>/dev/null)
# Flatpak's own options: the display (Wayland when the system runs it, as
# Batocera's Wayland builds do; else X11) and the newest runtime
FP=()
disp="$(cfg display auto)"
WL=""
if [ "$disp" != x11 ]; then
    if [ -n "$WAYLAND_DISPLAY" ]; then
        WL="$WAYLAND_DISPLAY"
    else
        for d in "$XDG_RUNTIME_DIR" /run /var/run "/run/user/$(id -u)"; do
            [ -n "$d" ] || continue
            s_="$(ls "$d"/wayland-[0-9] 2>/dev/null | head -n1)"
            if [ -S "$s_" ]; then export XDG_RUNTIME_DIR="$d" WAYLAND_DISPLAY="$(basename "$s_")"; WL="$WAYLAND_DISPLAY"; break; fi
        done
    fi
fi
if [ -n "$WL" ] || [ "$disp" = wayland ]; then
    FP+=(--socket=wayland); echo "display: Wayland (${WL:-not found, asked for})"
else
    FP+=(--nosocket=wayland --socket=x11); echo "display: X11"
fi
if [ "$(cfg runtime latest)" != app ] && [ -s "$FILES/.runtime-branch" ]; then
    rt="$(cat "$FILES/.runtime-branch")"
    if flatpak info "org.freedesktop.Platform//$rt" >/dev/null 2>&1; then
        FP+=("--runtime=org.freedesktop.Platform//$rt"); echo "runtime: org.freedesktop.Platform $rt"
    fi
fi
# NVIDIA's sign-in page: the app opens it with xdg-open in its sandbox, which
# wants a web browser. Its "browser" here is sandbox/open-link, which passes
# the address out to Open-Link-Service.py (no browser is installed or used).
# XDG_CURRENT_DESKTOP=X-Generic: xdg-open goes by BROWSER, whatever desktop.
# A system with a real web browser (a desktop) gets the sign-in there.
# Without one (Batocera, HippOS) it goes to the add-on's sign-in window:
# - HippOS has the desktop's "open this link" service (xdg-desktop-portal)
#   but no browser behind it: while the app is open, the sign-in window is
#   registered as the handler for web links (Link-Handler.sh), so the
#   service opens NVIDIA's page there; taken back when the app closes.
# - the app's own "browser" setting and its printed address are caught
#   too (Open-Link-Service.py).
chmod +x "$FILES/sandbox/open-link" "$FILES/Link-Handler.sh" 2>/dev/null
LINK_HANDLER=""
if bash "$FILES/Link-Handler.sh" browser; then
    echo "sign-in: a web browser is installed; the sign-in is left to it"
    export GFN_BROWSER_HERE=1
else
    echo "sign-in: no web browser; NVIDIA's sign-in page opens in the add-on's sign-in window"
    FP+=("--filesystem=$FILES/sandbox" "--env=BROWSER=$FILES/sandbox/open-link")
    if bash "$FILES/Link-Handler.sh" portal; then
        bash "$FILES/Link-Handler.sh" add && LINK_HANDLER=1 \
            && echo "sign-in: the desktop's link service will open web links in the sign-in window while GeForce NOW is open"
    else
        FP+=("--env=XDG_CURRENT_DESKTOP=X-Generic")
    fi
fi
if [ -n "$ROUTE" ]; then
    # straight into the game: the app's own direct-launch option (what its
    # desktop shortcuts use)
    CMD=(flatpak run "${FP[@]}" --command=/app/cef/GeForceNOW "$APP_ID" "--url-route=$ROUTE" "${ARGS[@]}")
else
    CMD=(flatpak run "${FP[@]}" "$APP_ID" "${ARGS[@]}")
fi
# Flatpak apps want a session bus; EmulationStation doesn't always have one.
# Our own, for as long as the app is open, so the open-link service below
# shares it with the app.
OWN_BUS=""
if [ -z "$DBUS_SESSION_BUS_ADDRESS" ]; then
    if command -v dbus-daemon >/dev/null 2>&1 && bus="$(dbus-daemon --session --fork --print-address=1 --print-pid=1 2>/dev/null)"; then
        export DBUS_SESSION_BUS_ADDRESS="$(echo "$bus" | sed -n 1p)"
        OWN_BUS="$(echo "$bus" | sed -n 2p)"
    elif command -v dbus-run-session >/dev/null 2>&1; then
        CMD=(dbus-run-session -- "${CMD[@]}")
    fi
fi
export DISPLAY="${DISPLAY:-:0}"
echo "running: ${CMD[*]}"
setsid "${CMD[@]}" &
APP=$!
# NVIDIA's sign-in page, caught on its way out of the app (Open-Link-Service.py)
setsid python3 "$FILES/Open-Link-Service.py" "$APP" < /dev/null > /dev/null 2>&1 &
setsid python3 "$FILES/Exit-Watcher.py" "$APP" < /dev/null > /dev/null 2>&1 &
[ "$(cfg sign_in_helper true)" != false ] && setsid bash "$FILES/Signin-Helper.sh" "$APP" < /dev/null > /dev/null 2>&1 &
wait "$APP"
echo "$(date): GeForce NOW closed (code $?)"
[ -n "$OWN_BUS" ] && kill "$OWN_BUS" 2>/dev/null
# web links back to how they were
[ -n "$LINK_HANDLER" ] && bash "$FILES/Link-Handler.sh" remove
[ -n "$HOTKEYS" ] && hippos-hotkeys --default-context >/dev/null 2>&1

if [ -n "$TRIGGER" ]; then
    # while EmulationStation comes back, Launch Single Game mustn't start the app again
    echo gfn > /tmp/launchsingle_hold
    : > "$TRIGGER"
    setsid bash -c "sleep 5; rm -f '$TRIGGER'" < /dev/null > /dev/null 2>&1 &
fi

# the newest runtime, checked once a week in the background (used next time)
[ "$(cfg runtime latest)" != app ] && setsid bash "$FILES/Setup-App.sh" --runtime --if-due < /dev/null >> /userdata/system/logs/gfn-install.log 2>&1 &

# the game list, brought up to date in the background (your library: each
# time; every game: every few days). EmulationStation reloads when it's done.
if [ "$(cfg game_list library)" != off ] || [ "$GAMES" != 0 ]; then
    setsid bash -c "sleep 3; python3 '$FILES/Sync-GameList.py' --if-due" < /dev/null > /dev/null 2>&1 &
fi
if [ -f /tmp/gfn-gamelist-changed ]; then
    rm -f /tmp/gfn-gamelist-changed
    setsid bash -c "sleep 2; curl -s -m 5 http://127.0.0.1:1234/reloadgames" < /dev/null > /dev/null 2>&1 &
fi
exit 0
