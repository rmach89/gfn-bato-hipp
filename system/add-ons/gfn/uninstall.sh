#!/bin/bash
# Uninstaller for the GeForce NOW add-on on Batocera (and HippOS).
# Run it in a terminal (F1 > Applications > xterm, or SSH):
#     bash /userdata/system/add-ons/gfn/uninstall.sh
# It asks whether to keep Launch Single Game, whether to keep the app's
# engine (and your NVIDIA sign-in), and whether to keep the settings for a
# reinstall. --all (or BUA's --ignore-warning) removes everything without
# asking.
# GeForce NOW Settings > Uninstall GeForce NOW runs it on its own, a moment
# after Settings closes:
#     uninstall.sh --from-app --keep=1|2|3
# (1 keep everything, 2 keep the settings, 3 remove everything; Launch Single
# Game is kept). It asks nothing.
# This file lives in the folder it may delete, so it's read whole first.
{
USERDATA=/userdata
FILES=$USERDATA/system/add-ons/gfn
ES=$USERDATA/system/configs/emulationstation
LOGDIR=$USERDATA/system/logs
ALL=0
FROM_MENU=0
FROM_APP=0
APP_KEEP=1
for arg in "$@"; do
    case "$arg" in
        # --ignore-warning: how Batocera Unofficial Add-ons (BUA) asks for an
        # uninstall without questions (its "bua uninstall" command, LB + RB
        # in its app)
        --all|--ignore-warning) ALL=1 ;;
        --from-menu) FROM_MENU=1 ;;
        --from-app) FROM_APP=1 ;;
        --keep=1|--keep=2|--keep=3) APP_KEEP="${arg#--keep=}" ;;
    esac
done

say() { echo "[GeForce NOW] $*"; }
BUA=
[ "$(type -t dialog 2>/dev/null)" = function ] && BUA=1
finish() {
    if [ "$FROM_MENU" = 1 ] && [ -z "$BUA" ] && [ -t 0 ]; then
        echo
        read -r -p "Press Enter to exit the uninstaller. " _
    fi
    exit "$1"
}
yes_no() {   # yes_no <question> <default y|n>: 0 = yes
    local q="$1" d="$2" a
    if [ -n "$BUA" ]; then
        dialog --title "GeForce NOW" --yesno "$q" 0 0; return $?
    elif [ -t 0 ]; then
        if [ "$d" = y ]; then read -r -p "$q [Y/n] " a; case "$a" in n|N|no|NO) return 1 ;; *) return 0 ;; esac
        else read -r -p "$q [y/N] " a; case "$a" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac; fi
    fi
    [ "$d" = y ]
}

[ -d "$USERDATA/system" ] || { echo "This must be run on Batocera or HippOS."; finish 1; }

if [ "$ALL" != 1 ]; then
    echo
    # (a "no" from BUA's app ends with an error, so BUA keeps GeForce NOW on
    # its list of installed apps)
    [ "$FROM_APP" = 1 ] && echo "$(date): uninstall from GeForce NOW Settings (keep $APP_KEEP)"
    [ "$FROM_APP" = 1 ] || yes_no "You are about to remove GeForce NOW from EmulationStation. Are you sure?" n || { say "Nothing was changed."; if [ -n "$BUA" ]; then finish 1; else finish 0; fi; }
fi

# Launch Single Game (came with this package): keep it for other systems?
launchsingle=keep
if [ -f "$ES/scripts/system-selected/launchsingle-arm.sh" ] || [ -f "$ES/scripts/game-selected/launchsingle-launch.sh" ]; then
    if [ "$ALL" = 1 ]; then
        launchsingle=remove
    elif [ "$FROM_APP" = 1 ]; then
        :   # Launch Single Game is kept
    else
        echo
        yes_no "Keep Launch Single Game (opens a system's only game straight away) for your other systems?" y || launchsingle=remove
    fi
fi

# the app's engine and your NVIDIA sign-in (and NVIDIA's Flatpak app from 1.x, if it's still here): keep them?
remove_app=no
old_fp=""
command -v flatpak >/dev/null 2>&1 && flatpak info com.nvidia.geforcenow >/dev/null 2>&1 && old_fp=" and NVIDIA's Flatpak app that 1.x used (2-3 GB)"
if [ -d "$FILES/runtime" ] || [ -d "$FILES/app-profile" ] || [ -n "$old_fp" ]; then
    if [ "$ALL" = 1 ]; then
        remove_app=yes
    elif [ "$FROM_APP" = 1 ]; then
        [ "$APP_KEEP" = 1 ] || remove_app=yes
    else
        echo
        yes_no "Also remove the app's engine (about 300 MB), your NVIDIA sign-in on this machine$old_fp?" n && remove_app=yes
    fi
fi

if [ -f "$FILES/Uninstall-GeForceNOW.sh" ]; then
    say "Removing GeForce NOW..."
    GFN_LAUNCHSINGLE="$launchsingle" GFN_REMOVE_APP="$remove_app" bash "$FILES/Uninstall-GeForceNOW.sh"
    cat "$LOGDIR/gfn-install.log" 2>/dev/null
else
    say "GeForce NOW's uninstaller wasn't found (it was never fully installed?); removing its files directly..."
    rm -f "$ES/es_systems_gfn.cfg"
    rm -rf "$USERDATA/roms/gfn"
    rm -f "$USERDATA"/system/.local/share/applications/gfn-*.desktop /usr/share/applications/gfn-*.desktop "$USERDATA"/.local/share/applications/gfn-*.desktop
    rm -rf "$USERDATA/system/.cache/menus"
fi

# the add-on's folder: keep the settings for a reinstall?
if [ -d "$FILES" ]; then
    keep=y
    if [ "$ALL" = 1 ]; then
        keep=n
    elif [ "$FROM_APP" = 1 ]; then
        [ "$APP_KEEP" = 3 ] && keep=n
    else
        echo
        yes_no "Keep the add-on's settings (config.json) for a later reinstall?" y || keep=n
    fi
    if [ "$keep" = n ]; then
        rm -rf "$FILES"
        say "Deleted $FILES."
    else
        ( cd "$FILES" 2>/dev/null && rm -rf launchsingle store-icons app update-staged signin-app signin-runtime signin-runtime.new signin-profile sandbox lib theme-backups ./*.sh ./*.py ./*.png ./*.jpg es_systems_gfn.cfg gamelist.xml \
            installed-from-bua installed-by-bua hippos-theme-files.txt added-to-list theme-installed.txt catalog-cache.json launchbox-index.json gamelist-state.json __pycache__ )
        cat > "$FILES/KEPT-FOR-REINSTALL.txt" <<'KEPT_EOF'
The GeForce NOW add-on was uninstalled; its settings (config.json) were
kept so a reinstall keeps your choices. Delete this folder to remove them:
    /userdata/system/add-ons/gfn
KEPT_EOF
        say "Kept the settings in $FILES."
    fi
fi

echo
say "Done. GeForce NOW has been removed from EmulationStation."
[ "$remove_app" = no ] && command -v flatpak >/dev/null 2>&1 && flatpak info com.nvidia.geforcenow >/dev/null 2>&1 \
    && say "NVIDIA's Flatpak app (from 1.x) is still installed; remove it later with: flatpak uninstall --delete-data com.nvidia.geforcenow"
if [ -z "$BUA" ] && command -v curl >/dev/null 2>&1; then
    setsid bash -c "sleep 2; curl -s -m 10 http://127.0.0.1:1234/reloadgames" < /dev/null > /dev/null 2>&1 &
    say "EmulationStation updates its carousel in a moment."
fi
finish 0
}
