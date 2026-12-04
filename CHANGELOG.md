# Changelog

Every version of the GeForce NOW add-on for Batocera and HippOS. Install or update with `curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash`.

## 1.0.1

Fixes only.

- **HippOS sign-in:** NVIDIA's sign-in page now opens in the add-on's sign-in window. HippOS has the desktop's "open this link" service but no browser, which the add-on took for a browser, so signing in just spun. The sign-in window also keeps the display's access key it needs on HippOS, closes a leftover window from an earlier try instead of doing nothing, and logs each step.
- **Sign-in window opening by itself:** it now opens only for NVIDIA's sign-in page (when you press Log In), not for other links the app opens at start-up or its silent "still signed in?" checks.
- **HippOS logo:** HippOS's main theme (es-theme-hippos) ships the GeForce NOW logo itself, so the add-on leaves it alone; HippOS's other themes and your own themes still get the add-on's logo. A logo HippOS ships is never replaced or removed.
- **One sign-in window per press:** a press of Log In can reach the add-on two or three ways at once; it now opens one window (they used to close each other). The window opens only for NVIDIA's login servers, not the app's helper pages (`rds-assets…oauth.html`) or data addresses. View + Menu closes the sign-in window first, as it should.
- **Three logs instead of eight:** `gfn.log` (each launch, the sign-in window included), `gfn-gamelist.log` and `gfn-install.log` (installs, the service, runtime checks). The older log files are removed at install.
- **HippOS install as root:** the add-on's folders now belong to the hippos user, so GeForce NOW and Settings can save their files.
- **Game list entry:** says it's NVIDIA's official app, added to Batocera and HippOS by a community add-on.

## 1.0.0

First version, built from the Xbox Cloud Gaming and Amazon Luna add-ons. Unlike those, it uses **NVIDIA's official GeForce NOW app for Linux** instead of an app of its own.

- Installs NVIDIA's app (`com.nvidia.geforcenow`) from NVIDIA's own Flatpak repository, with the runtime from Flathub, and keeps it up to date from Settings.
- GeForce NOW in the carousel, with the NVIDIA GeForce NOW logo and a background, in every theme that has system logos (and HippOS's built-in theme).
- Your games in EmulationStation's list: your GeForce NOW library (read from the app's saved pages), the free-to-play games (NVIDIA's "Free To Play" genre), your library plus the free-to-play games, every GeForce NOW game (NVIDIA's catalog), or off. Each game opens NVIDIA's app straight into it.
- Box art, clear logos, release dates, ratings, players and kid-friendly flags from the LaunchBox Games Database.
- 3D game boxes in GeForce NOW green, with a badge for the store each game plays from (Steam, Epic, Ubisoft, Xbox, EA, Battle.net and GOG logos, the name for others). Art order: NVIDIA's first, then Steam's tall covers, then LaunchBox. LaunchBox spine scans are used when they exist; any other banner on a cover or spine top is replaced by the GeForce NOW header.
- Hold View + Menu (Select + Start) for 2 seconds to close NVIDIA's app.
- No web browser needed: where the system has no browser to open NVIDIA's sign-in page (Batocera), it opens in the add-on's own fullscreen sign-in window, with the controller and an on-screen keyboard, on the same engine as Xbox Cloud Gaming and Amazon Luna. An Electron already on the machine (theirs or the system's) is used as it is, with no download and no extra space; otherwise the installer downloads one.
- SteamGridDB for game art NVIDIA doesn't have (optional free key, set in Settings): NVIDIA first, then SteamGridDB, then LaunchBox.
- GeForce NOW Settings in EmulationStation's GeForce NOW list, right under GeForce NOW and above the games (opens fullscreen; can be turned off in Settings). Launch Single Game still starts GeForce NOW itself.
- GeForce NOW Settings is a fullscreen menu for the controller (D-pad or stick, A, B) and the keyboard (arrows, Enter, Esc), from F1 and from the game list; the text menu is left only where it can't open.
- NVIDIA's app runs on the newest Freedesktop runtime on Flathub (26.08 today, checked weekly) instead of the 24.08 it asks for, which is no longer updated.
- Sign-in: NVIDIA's app asks the desktop's "open this link" service for its sign-in page, which Batocera doesn't run; the add-on stands in for it while the app is open and catches the page's address (saved in `gfn-signin-url.txt`; the sign-in window opens it on the signin-window branch).
- Wayland: on Batocera's Wayland builds the app runs on Wayland (picked automatically; X11 elsewhere).
- Installed from this repository with one line (`install.sh`); no zip files. Run it again to update.
- A `gfn` service, linked from `/userdata/system/services` and enabled with `batocera-services` / `hippos-services`, keeps the shortcuts and carousel art in place.
- HippOS: NVIDIA's app installed for the `hippos` user, like HippOS's own Flatpaks.
- GeForce NOW Settings and Uninstaller in F1 → Applications; Launch Single Game (optional).
- 64-bit PCs and Steam Deck only (NVIDIA's Linux app isn't made for ARM).
