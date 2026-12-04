#!/bin/bash
# Who opens web links on this system, while GeForce NOW is open.
#
#   Link-Handler.sh browser   exit 0 when a real web browser is installed
#   Link-Handler.sh portal    exit 0 when the desktop's "open this link"
#                             service (xdg-desktop-portal) is there
#   Link-Handler.sh add       no browser: GeForce NOW's sign-in window handles
#                             http/https links for now (for the link service)
#   Link-Handler.sh remove    take that back (when the app closes)
#
# Why: HippOS runs a desktop session with xdg-desktop-portal. NVIDIA's app
# asks it to open the sign-in page; with no browser installed, the portal
# has nothing to open it with and the app's sign-in just spins. While the
# app is open, and only when there's no browser, the add-on registers its
# sign-in window as the handler for web links (in the user's own
# ~/.local/share/applications and ~/.config/mimeapps.list), so the portal
# opens NVIDIA's page there. A default someone already set is never changed,
# and everything added is taken out again when the app closes.
FILES="${GFN_HOME:-/userdata/system/add-ons/gfn}"
ID="gfn-signin-link.desktop"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MIMEAPPS="${XDG_CONFIG_HOME:-$HOME/.config}/mimeapps.list"
MARK="$FILES/sandbox/.link-handler-added"
SCHEMES="x-scheme-handler/http x-scheme-handler/https"

# the app that opens https links now, as the desktop sees it ("" = none)
default_handler() {
    local h=""
    if command -v xdg-mime >/dev/null 2>&1; then
        h="$(xdg-mime query default x-scheme-handler/https 2>/dev/null)"
    elif command -v gio >/dev/null 2>&1; then
        h="$(gio mime x-scheme-handler/https 2>/dev/null | sed -n 's/^Default application for .*: *//p')"
    fi
    echo "$h"
}

browser() {
    local h
    h="$(default_handler)"
    [ -n "$h" ] && [ "$h" != "$ID" ] && return 0
    for b in firefox firefox-esr chromium chromium-browser google-chrome google-chrome-stable brave-browser \
             microsoft-edge vivaldi opera falkon epiphany konqueror midori qutebrowser librewolf; do
        command -v "$b" >/dev/null 2>&1 && return 0
    done
    if command -v flatpak >/dev/null 2>&1; then
        flatpak list --app --columns=application 2>/dev/null | grep -qiE \
            '^(org\.mozilla\.firefox|org\.chromium\.Chromium|com\.google\.Chrome|com\.brave\.Browser|com\.microsoft\.Edge|com\.vivaldi\.Vivaldi|com\.opera\.Opera|io\.gitlab\.librewolf-community|org\.gnome\.Epiphany|io\.github\.ungoogled_software\.ungoogled_chromium)$' \
            && return 0
    fi
    return 1
}

portal() {
    [ -n "$DBUS_SESSION_BUS_ADDRESS" ] || return 1
    command -v dbus-send >/dev/null 2>&1 || return 1
    dbus-send --session --print-reply --dest=org.freedesktop.DBus /org/freedesktop/DBus \
        org.freedesktop.DBus.NameHasOwner string:org.freedesktop.portal.Desktop 2>/dev/null | grep -q "boolean true" && return 0
    dbus-send --session --print-reply --dest=org.freedesktop.DBus /org/freedesktop/DBus \
        org.freedesktop.DBus.ListActivatableNames 2>/dev/null | grep -q '"org.freedesktop.portal.Desktop"'
}

remove() {
    [ -f "$MARK" ] || { rm -f "$APPS/$ID"; return 0; }
    if [ -f "$MIMEAPPS" ]; then
        # only the lines we added
        tmp="$(mktemp "$MIMEAPPS.XXXXXX")" && grep -vxF -f "$MARK" "$MIMEAPPS" > "$tmp"; mv -f "$tmp" "$MIMEAPPS"
    fi
    rm -f "$APPS/$ID" "$MARK"
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1
    return 0
}

add() {
    remove   # anything left from a launch that didn't close cleanly
    mkdir -p "$APPS" "$(dirname "$MIMEAPPS")" "$(dirname "$MARK")" || return 1
    cat > "$APPS/$ID" <<EOF
[Desktop Entry]
Type=Application
Name=GeForce NOW sign-in
Comment=Opens NVIDIA's sign-in page in the GeForce NOW sign-in window (while GeForce NOW is open, with no browser installed)
Exec=bash $FILES/Signin-Helper.sh --url %u
NoDisplay=true
Terminal=false
MimeType=x-scheme-handler/http;x-scheme-handler/https;
EOF
    : > "$MARK"
    [ -f "$MIMEAPPS" ] || printf '[Default Applications]\n' > "$MIMEAPPS"
    grep -q '^\[Default Applications\]' "$MIMEAPPS" || printf '\n[Default Applications]\n' >> "$MIMEAPPS"
    for s in $SCHEMES; do
        # a default that's already set (someone's choice) stays
        if ! grep -q "^$s=" "$MIMEAPPS"; then
            line="$s=$ID"
            # right under [Default Applications]
            tmp="$(mktemp "$MIMEAPPS.XXXXXX")" && awk -v l="$line" '{print} /^\[Default Applications\]$/ && !d {print l; d=1}' "$MIMEAPPS" > "$tmp" \
                && mv -f "$tmp" "$MIMEAPPS" && echo "$line" >> "$MARK"
        fi
    done
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1
    return 0
}

case "$1" in
    browser) browser ;;
    portal) portal ;;
    add) add ;;
    remove) remove ;;
    *) echo "usage: $0 browser|portal|add|remove" >&2; exit 2 ;;
esac
