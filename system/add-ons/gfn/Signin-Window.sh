#!/bin/bash
# Opens NVIDIA's sign-in page in the GeForce NOW sign-in window: fullscreen,
# with the controller and an on-screen keyboard, no web browser needed.
#   Signin-Window.sh <sign-in address>
# Run by Signin-Helper.sh when NVIDIA's app asks you to sign in (with
# "sign_in_window": true in config.json). Gets its engine ready first
# (Signin-Engine.py: the Electron already here, Xbox Cloud Gaming's, Luna's or the
# system's, used as it is; downloaded only when there's none).
FILES=/userdata/system/add-ons/gfn
LOG=/userdata/system/logs/gfn.log   # with the rest of the launch
URL="$1"
[ -n "$URL" ] || { echo "Usage: $0 <sign-in address>"; exit 2; }
mkdir -p "$(dirname "$LOG")"
# into gfn.log, marked as the sign-in window's, without the engine's routine noise
exec > >(awk '!/atom_cache|object_proxy\.cc|Fontconfig/ {print "  sign-in window: " $0; fflush()}' >> "$LOG") 2>&1
echo "starting ($(date '+%H:%M:%S'))"

BIN="$(python3 "$FILES/Signin-Engine.py")" || { echo "no engine for the sign-in window"; exit 1; }
[ -x "$BIN" ] || { echo "no engine at $BIN"; exit 1; }

# the engine wants the printing library, which Batocera doesn't have: BUA's
# libraries, else the do-nothing stand-in (the same as Xbox Cloud Gaming's and Luna's)
if [ -d /userdata/system/add-ons/.dep ]; then
    export LD_LIBRARY_PATH="/userdata/system/add-ons/.dep${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
elif ldd "$BIN" 2>/dev/null | grep -q 'libcups.so.2 => not found'; then
    export LD_LIBRARY_PATH="$FILES/lib/x64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
# the screen EmulationStation uses (X11 on PCs, sometimes Wayland)
if [ -n "$WAYLAND_DISPLAY" ]; then
    SCREEN="--ozone-platform=wayland --enable-features=UseOzonePlatform"
else
    export DISPLAY="${DISPLAY:-:0}"
    SCREEN="--ozone-platform=x11"
fi
# the display's access key stays the user's own (HippOS's X display needs it;
# it's found through HOME, which changes just below)
if [ -z "$XAUTHORITY" ] && [ -f "$HOME/.Xauthority" ]; then export XAUTHORITY="$HOME/.Xauthority"; fi
echo "as $(id -un), display ${WAYLAND_DISPLAY:-$DISPLAY}${XAUTHORITY:+, X key $XAUTHORITY}"
# its own profile (cookies of this sign-in only), kept apart from everything else
export HOME="$FILES/signin-profile"
mkdir -p "$HOME"
cd "$(dirname "$BIN")" || exit 1
"$BIN" --no-sandbox $SCREEN --user-data-dir="$HOME/electron" "$URL"
echo "closed ($?, $(date '+%H:%M:%S'))"
