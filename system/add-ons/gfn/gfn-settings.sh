#!/bin/bash
# GeForce NOW Settings (F1 > Applications > GeForce NOW Settings, and in
# EmulationStation's GeForce NOW list): the add-on's own settings. It opens
# gfn-settings-ui.py, a fullscreen menu for the controller and the keyboard;
# this text menu is what's left where that can't open (no pygame).
#   gfn-settings.sh             the menu (in this terminal)
#   gfn-settings.sh --window    open it in a terminal window (the F1 shortcut)
#   gfn-settings.sh --fullscreen   the whole screen (GeForce NOW Settings in
#                                  EmulationStation's GeForce NOW list)
FILES=/userdata/system/add-ons/gfn
CONFIG="$FILES/config.json"
TITLE="GeForce NOW Settings"

if [ "$1" = "--window" ] || [ "$1" = "--fullscreen" ]; then
    export DISPLAY="${DISPLAY:-:0}"
    # the fullscreen menu (controller and keyboard); 3 = it can't open here
    # (pygame's note about AVX2 is harmless: not logged)
    python3 -W ignore::RuntimeWarning "$FILES/gfn-settings-ui.py" 2>>/userdata/system/logs/gfn.log
    rc=$?
    [ "$rc" -ne 3 ] && exit "$rc"
    echo "$(date): settings: the fullscreen menu couldn't open; the text menu instead" >> /userdata/system/logs/gfn.log
    for t in xterm lxterminal xfce4-terminal; do
        command -v $t >/dev/null 2>&1 || continue
        case $t in
            xterm)
                if [ "$1" = "--fullscreen" ]; then
                    exec xterm -T "$TITLE" -fullscreen -bg black -fg white -fa Monospace -fs 20 -e bash "$0"
                fi
                exec xterm -T "$TITLE" -geometry 100x32 -fa Monospace -fs 13 -e bash "$0" ;;
            lxterminal) exec lxterminal --title="$TITLE" -e bash "$0" ;;
            xfce4-terminal) exec xfce4-terminal --title="$TITLE" -x bash "$0" ;;
        esac
    done
    echo "$(date): settings: no terminal program found; run: bash $0" >> /userdata/system/logs/gfn.log
    exit 1
fi

get() {
    python3 - "$CONFIG" "$1" "$2" <<'PY' 2>/dev/null || echo "$2"
import json, sys
try:
    v = json.load(open(sys.argv[1])).get(sys.argv[2], sys.argv[3])
except Exception:
    v = sys.argv[3]
print(str(v).lower() if isinstance(v, bool) else v)
PY
}
set_value() {   # set_value <key> <json value>
    python3 - "$CONFIG" "$1" "$2" <<'PY'
import json, os, sys, tempfile
p, k, v = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
try:
    c = json.load(open(p))
except Exception:
    c = {}
c[k] = v
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p))
with os.fdopen(fd, "w") as f:
    f.write(json.dumps(c, indent=2) + "\n")
os.replace(tmp, p)
PY
}

update_list() {
    echo
    python3 "$FILES/Sync-GameList.py" "$@"
    echo
    read -r -p "Press Enter to go back. " _
}

while true; do
    clear
    gl="$(get game_list library)"; b3="$(get game_list_3d true)"; ex="$(get exit_combo true)"; lae="$(get list_app_entry true)"; lse="$(get list_settings_entry true)"; sgk="$(get steamgriddb_api_key "")"
    res="$(get stream_resolution auto)"; fps="$(get stream_fps auto)"; nav="$(get controller_nav true)"; gpu="$(get gpu_acceleration true)"
    eng="$(python3 "$FILES/Build-Runtime.py" --version 2>/dev/null)"; [ -n "$eng" ] && [ "$eng" != none ] && eng="Electron $eng" || eng="engine set up the next time GeForce NOW opens"
    case "$gl" in library) gls="your GeForce NOW library + picked games" ;; picked) gls="games I pick" ;; all) gls="every GeForce NOW game" ;; free) gls="free-to-play games" ;; library_free) gls="your library + free-to-play games" ;; nvidia|nvidia_free) gls="free-to-play games" ;; library_nvidia|library_nvidia_free) gls="your library + free-to-play games" ;; *) gls="off (just GeForce NOW itself)" ;; esac
    # installed from BUA: BUA updates and uninstalls it
    bua=; [ -f "$FILES/installed-by-bua" ] && bua=1
    upd="  9  Updates (add-on and engine)"; [ -n "$bua" ] && upd="  9  (updates come from BUA)"
    uni="  14  Uninstall GeForce NOW (asks what to keep first)"; [ -n "$bua" ] && uni="  14  (uninstall it from BUA)"
    cat <<MENU
 ===================================================================
   GeForce NOW Settings            (add-on v$(get version ?), $eng)
 ===================================================================

   1  Game list in EmulationStation:   $gls
   2  3D game boxes:                   $([ "$b3" = false ] && echo off || echo on)
   3  Update the game list now
   4  Close the app with View + Menu:  $([ "$ex" = false ] && echo off || echo "on (hold $(get exit_hold_seconds 2) s)")
   5  Stream resolution:               $res
   6  Frame rate:                      $fps
   7  Controller in GeForce NOW menus: $([ "$nav" = false ] && echo "off (NVIDIA's own)" || echo on)
   8  Graphics acceleration:           $([ "$gpu" = false ] && echo "off (safe mode)" || echo on)
$upd
  10  Show the last launch's log
  11  Show "GeForce NOW" in the list:   $([ "$lae" = false ] && echo off || echo on)
  15  Show "GeForce NOW Settings":      $([ "$lse" = false ] && echo off || echo on)
  16  Save logs for help (a zip in the share folder, no sign-in details)
  17  Report a problem (your logs become a GitHub issue; no GitHub account needed)
  12  SteamGridDB key (more game art):  $([ -n "$sgk" ] && echo set || echo not set)
  13  Sign out of GeForce NOW
$uni
   q  Quit
MENU
    read -r -p " Choose: " c
    case "$c" in
        1)
            echo
            echo "   l  Your GeForce NOW library (open Library in GeForce NOW once), plus the games you pick"
            echo "   p  Only the games you pick (LB + RB + LT + RT, or F8, in GeForce NOW)"
            echo "   f  Free-to-play games (no store account with the game needed)"
            echo "   b  Both: your library plus the free-to-play games"
            echo "   a  Every GeForce NOW game (thousands: takes a long time and a lot of space)"
            echo "   o  Off (just GeForce NOW itself)"
            read -r -p "   Game list: " g
            case "$g" in l|L) v=library ;; p|P) v=picked ;; f|F) v=free ;; b|B) v=library_free ;; a|A) v=all ;; o|O) v=off ;; *) continue ;; esac
            set_value game_list "\"$v\""
            update_list "$v"
            ;;
        2)
            if [ "$b3" = false ]; then set_value game_list_3d true; else set_value game_list_3d false; fi
            [ "$gl" != off ] && update_list "$gl"
            ;;
        3) update_list "$gl" ;;
        4) if [ "$ex" = false ]; then set_value exit_combo true; else set_value exit_combo false; fi ;;
        5)
            read -r -p "   Resolution (auto, 720p, 1080p, 1440p, 1600p, 4k, screen): " v
            case "$v" in auto|720p|1080p|1440p|1600p|4k|screen) set_value stream_resolution "\"$v\"" ;; esac
            ;;
        6)
            read -r -p "   Frame rate (auto, 30, 60, 120): " v
            case "$v" in auto) set_value stream_fps '"auto"' ;; 30|60|120) set_value stream_fps "$v" ;; esac
            ;;
        7) if [ "$nav" = false ]; then set_value controller_nav true; else set_value controller_nav false; fi ;;
        8) if [ "$gpu" = false ]; then set_value gpu_acceleration true; else set_value gpu_acceleration false; fi; rm -f "$FILES/gpu-state.json" ;;
        9) [ -n "$bua" ] && continue; echo; python3 "$FILES/gfn-update.py"; echo; read -r -p "Press Enter to go back. " _ ;;
        10) echo; tail -n 40 /userdata/system/logs/gfn.log 2>/dev/null || echo "(no log yet)"; echo; read -r -p "Press Enter to go back. " _ ;;
        11|15)
            if [ "$c" = 11 ]; then k=list_app_entry; v="$lae"; else k=list_settings_entry; v="$lse"; fi
            if [ "$v" = false ]; then set_value "$k" true; else set_value "$k" false; fi
            # EmulationStation shows it once Settings has closed
            setsid python3 "$FILES/Sync-GameList.py" entries < /dev/null > /dev/null 2>&1 &
            ;;
        12)
            echo "A free key: steamgriddb.com > Preferences > API. Empty = no key."
            read -r -p "SteamGridDB key: " k
            k="$(echo "$k" | tr -cd 'A-Za-z0-9')"
            set_value steamgriddb_api_key "\"$k\""
            [ -n "$k" ] && python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import sgdb; print(sgdb.check_key(sys.argv[2])[1])" "$FILES" "$k"
            read -r -p "Enter to go on..." _
            ;;
        13)
            read -r -p "   Sign out of GeForce NOW on this machine? [y/N] " a
            case "$a" in y|Y) rm -rf "$FILES/app-profile"; echo "   Signed out." ; sleep 1 ;; esac
            ;;
        14)
            [ -n "$bua" ] && continue
            # the uninstaller asks its own questions here; once it's done
            # there's nothing left to set
            bash "$FILES/uninstall.sh"
            [ -f "$FILES/Launch-GeForceNOW.sh" ] || { echo; read -r -p "Press Enter to close. " _; exit 0; }
            read -r -p "Press Enter to go back. " _
            ;;
        16)
            echo; n="$(python3 "$FILES/gfn-support-logs.py")" && echo "   Saved: /userdata/$n (the share folder). Send it to the developer." || echo "   Couldn't save the logs."
            echo; read -r -p "Press Enter to go back. " _
            ;;
        17)
            echo
            if ! r="$(python3 "$FILES/gfn-report.py" --ready 2>&1)"; then echo "   $r"; read -r -p "Press Enter to go back. " _; continue; fi
            if [ "$r" != true ]; then echo "   Not available yet: sending logs isn't set up yet. Please try again another day."; read -r -p "Press Enter to go back. " _; continue; fi
            echo "   For problems with the add-on itself (installing, signing in, the controller, Settings, the game list)."
            echo "   A game that lags or looks wrong while it streams is up to GeForce NOW and can't be fixed here."
            read -r -p "   Title (a few words): " t
            [ -n "$t" ] || { echo "   Nothing sent."; read -r -p "Press Enter to go back. " _; continue; }
            read -r -p "   What happened? (you can leave this empty): " w
            echo; echo "   This is everything that will be sent (logins, tokens, email, IP and MAC addresses blanked)."
            echo "   It becomes a public issue on GitHub."; echo
            python3 "$FILES/gfn-report.py" --preview "$t" "$w" | ${PAGER:-less} 2>/dev/null || python3 "$FILES/gfn-report.py" --preview "$t" "$w"
            read -r -p "   Send it? [y/N] " a
            case "$a" in
                y|Y) if u="$(python3 "$FILES/gfn-report.py" --send 2>&1)"; then echo "   Thank you. Your log is $u"; else echo "   Not sent: $u"; fi ;;
                *) echo "   Nothing sent." ;;
            esac
            read -r -p "Press Enter to go back. " _
            ;;
        q|Q) exit 0 ;;
    esac
done
