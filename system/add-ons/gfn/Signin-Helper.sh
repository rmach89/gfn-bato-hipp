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
    local url="$1" where="${1%%\?*}"
    # only NVIDIA's sign-in page opens the window: other links the app opens
    # (at start-up, say) have no browser to go to here, and are left alone
    if ! printf '%s' "$url" | grep -qiE '^https://[a-z0-9.-]*nvidia\.com/[^?]*(authorize|oauth|o-auth|login|signin|sign-in)'; then
        say "NVIDIA's app opened $where (not its sign-in page): left alone, there's no browser for it"
        return 0
    fi
    # a silent "still signed in?" check (prompt=none) shows nothing to anyone:
    # no window for it (the app carries on by itself)
    if printf '%s' "$url" | grep -qiE '[?&]prompt=none(&|$)'; then
        say "NVIDIA's app checked its sign-in in the background ($where, prompt=none): no window for that"
        return 0
    fi
    printf '%s\n' "$url" > "$URL_FILE" 2>/dev/null || say "couldn't save the address in $URL_FILE (permissions)"
    if window_on && [ -f /userdata/system/add-ons/gfn/Signin-Window.sh ]; then
        # a sign-in window still open from before (an earlier try, or one that
        # never showed): closed, so this one opens with the new page
        old="$(pgrep -f 'signin-runtime/electron' 2>/dev/null | tr '\n' ' ')"
        if [ -n "$old" ]; then
            say "a sign-in window from before was still running ($old); closing it"
            pkill -f 'signin-runtime/electron' 2>/dev/null; sleep 1
            pkill -9 -f 'signin-runtime/electron' 2>/dev/null
        fi
        setsid bash /userdata/system/add-ons/gfn/Signin-Window.sh "$url" < /dev/null > /dev/null 2>&1 &
        say "opening NVIDIA's sign-in page ($where) in the GeForce NOW sign-in window (as $(id -un), display ${WAYLAND_DISPLAY:-${DISPLAY:-none}}; its log: gfn-signin.log)"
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
