#!/bin/bash
# Signing in to NVIDIA: GeForce NOW's app opens NVIDIA's sign-in page in a
# web browser, and a Batocera machine usually has none set up for it. This
# watches the app's log for that page's address while the app runs and
# opens it in the first browser it finds here; the sign-in comes back to
# the app by itself once it's done in the browser.
#   Signin-Helper.sh <pid of the app's launcher>
# Browsers it looks for: xdg-open, firefox, chromium, google-chrome, and the
# Flatpak browsers (Firefox, Chrome, Chromium, Brave). With none, the address
# is written to /userdata/system/logs/gfn-signin-url.txt.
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
    for b in firefox chromium chromium-browser google-chrome; do
        if command -v "$b" >/dev/null 2>&1; then
            setsid "$b" "$url" >/dev/null 2>&1 &
            say "opened NVIDIA's sign-in page with $b"
            return 0
        fi
    done
    for f in org.mozilla.firefox com.google.Chrome org.chromium.Chromium com.brave.Browser; do
        if flatpak info "$f" >/dev/null 2>&1; then
            # (--no-sandbox: Chromium-based browsers refuse to start as root without it)
            case "$f" in org.mozilla.firefox) extra="" ;; *) [ "$(id -u)" = 0 ] && extra="--no-sandbox" || extra="" ;; esac
            setsid flatpak run "$f" $extra "$url" >/dev/null 2>&1 &
            say "opened NVIDIA's sign-in page with the $f Flatpak"
            return 0
        fi
    done
    say "no web browser here to open NVIDIA's sign-in page; its address is in $URL_FILE."
    say "  To sign in on this machine, install a browser once (F1 > Applications > GeForce NOW Settings > Install a browser for signing in)."
    return 1
}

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
