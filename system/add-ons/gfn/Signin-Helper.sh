#!/bin/bash
# Signing in to NVIDIA: GeForce NOW's app opens NVIDIA's sign-in page in a
# web browser, and a Batocera machine usually has none set up for it. This
# watches the app's log for that page's address while the app runs and
# opens it in the GeForce NOW sign-in window (signin-app: fullscreen, with the
# controller and an on-screen keyboard). The sign-in comes back to the app
# by itself once it's done.
#   Signin-Helper.sh <pid of the app's launcher>
#   Signin-Helper.sh --url <address>   the page NVIDIA's app asked to open,
#                                      caught by Open-Link-Service.py
# No web browser is used or installed. The address is also written to
# /userdata/system/logs/gfn-signin-url.txt.
PID="$1"
APP_ID=com.nvidia.geforcenow
LOG=/userdata/system/logs/gfn.log
URL_FILE=/userdata/system/logs/gfn-signin-url.txt
CONSOLE=""
for d in "$HOME/.var/app/$APP_ID" /userdata/system/.var/app/$APP_ID /userdata/.var/app/$APP_ID; do
    [ -d "$d" ] && { CONSOLE="$d/.local/state/NVIDIA/GeForceNOW/console.log"; break; }
done
[ -n "$CONSOLE" ] || CONSOLE="$HOME/.var/app/$APP_ID/.local/state/NVIDIA/GeForceNOW/console.log"

say() { echo "$(date '+%Y-%m-%d %H:%M:%S')  sign-in helper: $*" >> "$LOG"; }

window_on() { ! grep -qE '"sign_in_window": *false' /userdata/system/add-ons/gfn/config.json 2>/dev/null; }

open_url() {
    local url="$1"
    printf '%s\n' "$url" > "$URL_FILE"
    if window_on && [ -f /userdata/system/add-ons/gfn/Signin-Window.sh ]; then
        if ! pgrep -f 'signin-runtime/electron' >/dev/null 2>&1; then
            setsid bash /userdata/system/add-ons/gfn/Signin-Window.sh "$url" < /dev/null > /dev/null 2>&1 &
            say "opened NVIDIA's sign-in page in the GeForce NOW sign-in window"
        fi
        return 0
    fi
    say "NVIDIA's app asked to open its sign-in page; the sign-in window is off, so its address is only saved in $URL_FILE."
    return 1
}

if [ "$1" = "--url" ]; then
    open_url "$2"
    exit 0
fi

# only addresses written after the app started count (an old one would be stale)
start_size=0
[ -f "$CONSOLE" ] && start_size="$(stat -c %s "$CONSOLE" 2>/dev/null || echo 0)"
last=""
while kill -0 "$PID" 2>/dev/null; do
    if [ -f "$CONSOLE" ]; then
        size="$(stat -c %s "$CONSOLE" 2>/dev/null || echo 0)"
        [ "$size" -lt "$start_size" ] && start_size=0   # the app started a new log
        url="$(tail -c +$((start_size + 1)) "$CONSOLE" 2>/dev/null \
               | grep -oE 'https://[A-Za-z0-9.-]*nvidia\.com/[^"'"'"' <>]*(o-auth|oauth|authorize|login)[^"'"'"' <>]*' | tail -n1)"
        # a system that opens links itself (a browser) has the sign-in already
        if [ -n "$url" ] && [ "$url" != "$last" ] && [ -f /userdata/system/add-ons/gfn/sandbox/.system-opens-links ]; then
            last="$url"
        elif [ -n "$url" ] && [ "$url" != "$last" ]; then
            last="$url"
            open_url "$url"
        fi
    fi
    sleep 1
done
exit 0
