#!/bin/bash
# Signing in to NVIDIA: GeForce NOW's app may ask for NVIDIA's sign-in page
# to open in a web browser, and Batocera has none (and none is installed).
# This watches the app's log while the app runs and notes in gfn.log whether
# it asked, with the page's address, so a first real run shows how NVIDIA's
# app signs in here.
#   Signin-Helper.sh <pid of the app's launcher>
#   Signin-Helper.sh --url <address>   the page NVIDIA's app asked to open,
#                                      caught by Open-Link-Service.py
# The address is written to /userdata/system/logs/gfn-signin-url.txt.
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

open_url() {
    local url="$1"
    printf '%s\n' "$url" > "$URL_FILE"
    say "NVIDIA's app asked to open its sign-in page: $URL_FILE has its address (no web browser is used)."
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
        if [ -n "$url" ] && [ "$url" != "$last" ]; then
            last="$url"
            open_url "$url"
        fi
    fi
    sleep 1
done
exit 0
