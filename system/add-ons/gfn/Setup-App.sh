#!/bin/bash
# Installs (or updates) NVIDIA's official GeForce NOW app, the Flatpak
# com.nvidia.geforcenow from NVIDIA's own Flatpak repository.
#   Setup-App.sh            install it if it isn't here (quick when it is)
#   Setup-App.sh --update   also update it (and the runtime it runs on)
#   Setup-App.sh --check    only say whether it's installed (exit 0 = yes)
# It needs Flatpak (Batocera has it on 64-bit PCs) and Flathub, where the
# runtime the app runs on (org.freedesktop.Platform 24.08) comes from. On
# Batocera, Flatpak keeps what it installs in /userdata/saves/flatpak, so it
# survives reboots and Batocera updates. The first install downloads about
# 2-3 GB.
FILES="${GFN_HOME:-/userdata/system/add-ons/gfn}"
APP_ID=com.nvidia.geforcenow
NV_REMOTE=GeForceNOW
NV_REPO="${GFN_FLATPAK_REPO:-https://international.download.nvidia.com/GFNLinux/flatpak/geforcenow.flatpakrepo}"
FLATHUB_REPO="${GFN_FLATHUB_REPO:-https://dl.flathub.org/repo/flathub.flatpakrepo}"

say() { echo "[GeForce NOW] $*"; }

if ! command -v flatpak >/dev/null 2>&1; then
    say "Flatpak isn't on this system, and NVIDIA's app needs it."
    say "Batocera has Flatpak on 64-bit PCs (x86_64). On HippOS, install the flatpak package first."
    exit 2
fi
# where the app goes, the way each system keeps its Flatpak apps:
#   Batocera (root): the system installation (/userdata/saves/flatpak)
#   HippOS: its user's own installation (/userdata/.local/share/flatpak),
#     like HippOS's own app installs; run as root, it's done as that user
#     (runuser, as HippOS does), so the app lands in the same place
SCOPE=--system
AS_USER=
if [ -f "${GFN_HIPPOS_VERSION:-/usr/share/hippos/version}" ]; then
    SCOPE=--user
    [ "$(id -u)" = 0 ] && AS_USER="${GFN_HIPPOS_USER:-hippos}"
elif [ "$(id -u)" != 0 ]; then
    SCOPE=--user
fi
fp() {   # flatpak, as HippOS's user when that's needed
    if [ -n "$AS_USER" ]; then
        runuser -l "$AS_USER" -c "$(printf '%q ' flatpak "$@")"
    else
        flatpak "$@"
    fi
}

installed() { fp info $SCOPE "$APP_ID" >/dev/null 2>&1 || fp info "$APP_ID" >/dev/null 2>&1; }

if [ "$1" = "--check" ]; then
    installed && { say "NVIDIA's GeForce NOW app is installed ($(fp info "$APP_ID" 2>/dev/null | sed -n 's/^ *Version: *//p' | head -n1))."; exit 0; }
    say "NVIDIA's GeForce NOW app isn't installed yet."
    exit 1
fi

if installed && [ "$1" != "--update" ]; then
    exit 0
fi

# room for it: the app and its runtime take 2-3 GB the first time
if ! installed; then
    free_mb="$(df -Pm /userdata 2>/dev/null | awk 'NR==2 {print $4}')"
    if [ -n "$free_mb" ] && [ "$free_mb" -lt 4000 ]; then
        say "Only ${free_mb} MB free in /userdata; NVIDIA's app and the runtime it needs take about 3 GB. Free some space first."
        exit 3
    fi
fi

# the repositories: Flathub (for the runtime) and NVIDIA's (for the app)
if ! fp remotes $SCOPE --columns=name 2>/dev/null | grep -qx flathub; then
    say "Adding Flathub (for the runtime NVIDIA's app runs on)..."
    fp remote-add $SCOPE --if-not-exists flathub "$FLATHUB_REPO" || { say "Couldn't add Flathub (no internet?)."; exit 4; }
fi
if ! fp remotes $SCOPE --columns=name 2>/dev/null | grep -qx "$NV_REMOTE"; then
    say "Adding NVIDIA's GeForce NOW repository..."
    fp remote-add $SCOPE --if-not-exists "$NV_REMOTE" "$NV_REPO" || { say "Couldn't add NVIDIA's repository (no internet?)."; exit 4; }
fi

if installed; then
    say "Updating NVIDIA's GeForce NOW app..."
    fp update $SCOPE -y --noninteractive "$APP_ID" || { say "The update didn't finish; the app you have still works."; exit 5; }
else
    say "Downloading and installing NVIDIA's GeForce NOW app (about 2-3 GB the first time; this takes a while)..."
    fp install $SCOPE -y --noninteractive "$NV_REMOTE" "$APP_ID" || { say "The install didn't finish (no internet, or not enough space). Run it again to carry on."; exit 5; }
fi

# what the app may reach: controllers (udev, so they show up as soon as
# they're plugged in) and, with "force_x11" (the default), X11 instead of
# Wayland (NVIDIA's own fix for a window that doesn't open)
fp override $SCOPE --filesystem=/run/udev:ro --device=all "$APP_ID" 2>/dev/null
if grep -qE '"force_x11": *false' "$FILES/config.json" 2>/dev/null; then
    fp override $SCOPE --socket=wayland "$APP_ID" 2>/dev/null
else
    fp override $SCOPE --nosocket=wayland --socket=x11 "$APP_ID" 2>/dev/null
fi
installed && { say "NVIDIA's GeForce NOW app is ready."; exit 0; }
say "NVIDIA's GeForce NOW app didn't install; see the messages above."
exit 5
