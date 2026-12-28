# GeForce NOW for Batocera & HippOS

Play **GeForce NOW** from the EmulationStation carousel on [Batocera](https://batocera.org) and [HippOS](https://hippos-linux.org). This add-on runs **NVIDIA's GeForce NOW web player in a fullscreen app of its own**, made for a controller: every menu, the sign-in included, works with the D-pad and A/B, with an on-screen keyboard for typing. It can also fill EmulationStation's list with your GeForce NOW games, with pictures and 3D game boxes. Picking a game opens GeForce NOW straight into it.

**Install with one line** (no zip to download):

```bash
curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash
```

> **Community project, use at your own risk.** Not affiliated with, endorsed by or sponsored by NVIDIA. NVIDIA, GeForce and GeForce NOW are trademarks of NVIDIA Corporation. The app opens NVIDIA's own GeForce NOW website (play.geforcenow.com); this add-on contains none of NVIDIA's software.

What changed in each version: [CHANGELOG.md](CHANGELOG.md).

![The GeForce NOW system in the carousel](docs/images/1-carousel.jpg)

## How it works

Like the [Xbox Cloud Gaming](https://github.com/rmach89/xcloud-batocera-hippos) and [Amazon Luna](https://github.com/rmach89/luna-batocera-hippos) add-ons, GeForce NOW runs in an app of its own on the Electron engine (the same engine those two use, shared with them when they're installed). The app opens NVIDIA's GeForce NOW web player, which does the streaming, and adds what a TV and a controller need.

Until 2.0 the add-on used NVIDIA's Flatpak app for Linux instead. Its menus were hard to use with a controller, signing in needed a separate window, and it took 2–3 GB, so 2.0 dropped it.

| | The add-on | NVIDIA's web player |
|---|---|---|
| Carousel, F1 / Start menu shortcuts, Settings | The GeForce NOW system, logo, background, GeForce NOW Settings | |
| Controller in the menus | Green highlight: D-pad moves, A selects, B back, Y search; on-screen keyboard | |
| Sign-in | In the app itself, with the on-screen keyboard | NVIDIA's sign-in page |
| Game list | Your games in `/userdata/roms/gfn`, with pictures and 3D boxes | Your library and NVIDIA's game catalog |
| Starting a game | Opens the player straight into that game | Queue and streaming |
| In a game | Out of the way: the controller goes to the game | The stream and its own in-game menu |
| Stream resolution and frame rate | Settings: asked for when a game starts (up to what your membership allows) | |
| Exiting | Hold **View + Menu** (Select + Start) | |

## Features

- **The whole app with a controller.** A popup's main button (like "Agree & Continue") is highlighted as soon as it appears, so A answers it. In GeForce NOW's menus a green highlight follows the D-pad (or left stick): **A** selects, **B** goes back (or closes a popup), **Y** searches, **LB / RB** scroll a screen. Text boxes (sign-in, search) open an **on-screen keyboard**: A types, X deletes, Y capitals, LB/RB symbols, Menu is Done. In a game, the controller goes straight to the game. A keyboard and mouse work as usual. (Settings can turn the highlight off and leave the controller to GeForce NOW's own handling.)
- **Add any game to the list: LB + RB + LT + RT** (or **F8**) on a highlighted game, or on a game's page, adds it to EmulationStation's list. Do it again to take it off. A message confirms it.
- **Your games in EmulationStation's list** (Settings → Game list):
  - **Your GeForce NOW library** (the default): the app notes your Library's games as you browse GeForce NOW, so open your Library once. Plus the games you pick.
  - **Games I pick**: only the games you add with LB + RB + LT + RT.
  - **Free-to-play games**: every game NVIDIA marks Free To Play.
  - **Your library plus the free-to-play games**.
  - **Every GeForce NOW game**: NVIDIA's whole catalog (thousands of games: slow and big).
  - **Off**: just GeForce NOW itself.
  - The games you pick are in every list except Off. The list updates itself after the app closes. Play counts, favourites and hidden games you set in EmulationStation are kept.
- **Stream resolution and frame rate** (Settings): Auto, 720p, 1080p, 1440p, 1600p, 4K or the screen's own; 30, 60 or 120 fps. GeForce NOW still gives only what your membership allows.
- **Straight into a game** from EmulationStation's list, and straight back to the list when the game ends (never GeForce NOW's menus).
- **Updates in one press** (Settings → Updates, which shows by itself when an update is out): the newest add-on from this repository (your settings, sign-in and picked games are kept) and the newest engine, the way Xbox Cloud Gaming's updates work.
- **Safe**: only NVIDIA's sites and the sign-in services NVIDIA offers (Google, Apple, Discord, Microsoft, Battle.net, Facebook, Epic, Steam, Ubisoft, EA, GOG) open in the app. Every other link and popup is blocked.
- **Google sign-in works**: Google turns away apps built on Chromium, so its sign-in pages are shown a Firefox identity, which Google accepts. GeForce NOW's own pages still get Edge.
- **Graphics**: hardware video decoding where the system has it. After two graphics crashes the app starts in safe mode (no graphics acceleration) by itself; Settings has the same switch.
- **LaunchBox Games Database**: real box art, clear logos (EmulationStation's marquee), release dates, community ratings, player counts and ESRB ratings (E and E10+ games are marked kid-friendly). LaunchBox publishes its whole database as one daily file; the add-on downloads it every two weeks, keeps only the GeForce NOW games from it (a small `launchbox-index.json`), and deletes the download. Turn it off with `"launchbox": false`.
- **3D game boxes**: a black case with the GeForce NOW header and green line on top, a badge in the bottom-left corner for the store the game plays from, and next to it a controller badge (works with a controller) and a keyboard-and-mouse badge (from NVIDIA's data and Steam's store); the store badge is, in the same style as Xbox Cloud Gaming's control badges: Steam, Epic, Ubisoft, Xbox, EA, Battle.net and GOG logos (the store's name for any other).
  - **Art order:** NVIDIA's own art first, then SteamGridDB's (with a free key, below), then LaunchBox's. Covers also try Steam's tall cover (no key needed) before LaunchBox. Wide art is shown whole over a blurred copy of itself.
  - **SteamGridDB (optional):** fan-made covers, logos and backgrounds for the games NVIDIA has no pictures for. Make a free account on steamgriddb.com, copy the key from Preferences > API, and enter it in GeForce NOW Settings > SteamGridDB key (controller on-screen keyboard, or type/paste on a keyboard). It's checked when saved, and the list is updated with the new pictures. SteamGridDB is only asked about games missing NVIDIA art, and answers are kept 30 days.
  - **Your own covers:** a picture in `/userdata/system/add-ons/gfn/covers/` named after the game (`Caliber.png`) or its GeForce NOW ID comes first. Games with no Steam ID from NVIDIA are looked up by name in Steam's store, for Steam's cover.
  - **Spine:** LaunchBox's spine scan when it has one, else a black spine with the game's name.
  - **GeForce NOW stays on top:** a cover or spine that comes with another banner across its top (an Xbox or PC band, say) gets that band replaced by the GeForce NOW header.
- **Hold View + Menu (2 s)** to close GeForce NOW and get back to EmulationStation, in the menus and in a game.
- **The engine is shared**: if Electron is already on the machine (Xbox Cloud Gaming's, Luna's, or one installed on the system), that copy is used as it is, with no download and no extra space (the app's folder is hard links to the same files, so the other add-on isn't touched). Otherwise the installer gets one from Electron's GitHub releases (about 100 MB, checked against Electron's checksums).
- **Launch Single Game** (optional): with no games in the list, picking GeForce NOW opens the app straight away, and closing it takes you back to the carousel.

![Your games in the list](docs/images/2-game-list.jpg)
![3D game boxes (made-up sample games)](docs/images/3-3d-boxes.jpg)
![The store badges up close](docs/images/3b-store-badge-closeup.png)
![The controller highlight and on-screen keyboard (on the add-on's test page, a stand-in for GeForce NOW)](docs/images/6-app-keyboard.png)
![GeForce NOW Settings: a fullscreen menu for the controller and the keyboard](docs/images/9-settings.png)
![Settings: which games are listed](docs/images/9b-settings-game-list.png)
![Settings: uninstalling, choosing what to keep](docs/images/9c-settings-uninstall.png)
![A cover's platform banner and a spine scan's top, replaced by the GeForce NOW header](docs/images/8-banner-and-spine.jpg)

## What you need

- **Batocera or HippOS on a 64-bit PC or Steam Deck (x86_64)**, or a 64-bit ARM device (aarch64; not tested yet).
- **Graphics that decode H.264/H.265 video in hardware**: roughly a GeForce GTX 10-series or newer, or a recent AMD or Intel GPU.
- **About 400 MB free** in `/userdata` (for the engine; nothing if Xbox Cloud Gaming or Luna is installed).
- **An NVIDIA account** with a GeForce NOW membership (free or paid), and the games on a linked store.
- **An internet connection**: 25 Mbps or more, wired or 5 GHz Wi-Fi.

## On HippOS

Everything goes in `/userdata`: nothing is put in HippOS's system area, so its updates leave the add-on alone.

- **Carousel logo:** HippOS's main theme (es-theme-hippos) ships the GeForce NOW logo itself, and the add-on never touches it. HippOS's other built-in themes (es-theme-hippos-minimal) show each system's logo in one colour, tinted to match the theme: the add-on gives them a one-colour GeForce NOW logo, placed with HippOS's password-free `sudo` and put back after HippOS updates. Themes in `/userdata/themes` get the logo too. A logo HippOS ships is never replaced or removed, not even by the uninstaller.
- **Service:** the `gfn` service is added through `hippos-services` (EmulationStation → Services). HippOS doesn't start services at boot, so the carousel logo is put back by an EmulationStation start script (a link to the add-on's own script) instead.
- **Start menu:** HippOS has no F1 menu. GeForce NOW and GeForce NOW Settings go in the desktop's Start menu.
- **Controller hotkeys:** HippOS's combos (Select + Start → Esc and so on) are switched off while GeForce NOW is open, so they don't reach the game; they're back when it closes.
- **View + Menu exit:** the app watches for it itself. A backup watcher reads the controllers directly, which needs your user in the `input` group; if it isn't, `gfn.log` says so.
- **Questions:** the installer asks nothing on HippOS (Launch Single Game stays off; `GFN_SINGLE_LAUNCH=yes` adds it).

![On HippOS: the logo in the theme's own colour (mock-up)](docs/images/5-hippos-teal.jpg)

## With Batocera Unofficial Add-ons (BUA)

GeForce NOW isn't in BUA's app menu yet: install it with the command under [Install](#install). It runs alongside [BUA](https://github.com/batocera-unofficial-addons/batocera-unofficial-addons), and the two don't step on each other:

- **Own names everywhere:** the add-on's folder (`add-ons/gfn`), service (`gfn`), EmulationStation system (`gfn`) and F1 shortcuts (`gfn-*`) don't clash with any BUA app, and nothing goes in Ports, BUA's Ports list or `/userdata/system/add-ons/.dep`.
- **BUA's libraries stay out of the app:** the engine needs one printing library Batocera doesn't have. If BUA has a copy for your machine, the app borrows only that file. Otherwise it uses its own do-nothing stand-in. BUA's other shared libraries (its own Wayland, GTK and video-decoding files) are never loaded in front of Batocera's, so they can't break the picture or hardware decoding.
- **BUA Doctor leaves it alone:** the add-on's service, F1 shortcuts and system file all point at files that exist, so BUA Doctor's clean-ups don't flag them. If the add-on's folder is ever deleted by hand, BUA Doctor's "removed add-on" fixes tidy up what's left.
- **Batocera 44 (Wayland):** the app opens full screen by itself, so it needs no BUA window rule.
- **Installed from BUA, BUA updates and removes it:** Settings has no Updates or Uninstall then (two updaters would fight), and the add-on doesn't update itself. It remembers this in `installed-by-bua`, which the add-on's own updates keep. Installing by hand from a terminal takes it away.
- **Follows BUA's add-on rules:** it passes BUA's automatic checks. When custom.sh is needed (old Batocera without services), the add-on only adds its own line and never rewrites the file. The uninstaller removes everything the installer added. When run from BUA's app, the uninstaller asks its questions there, takes BUA's no-questions uninstall (`--ignore-warning`), and tells BUA when you said No. Ready to list as: install `curl -L https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash`, uninstall `curl -Ls https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/system/add-ons/gfn/uninstall.sh | bash`, category Game Utilities.
- **Amazon Luna and Greenlight from BUA** are separate apps (Chrome and an AppImage). They don't share an engine with GeForce NOW, and they don't interfere with it.

## Install

> **Not in BUA or HippOS's Content Downloader yet.** For now, the command below is the only way to install GeForce NOW.

Open a terminal (Batocera: F1 → Applications → xterm; HippOS: a terminal from the desktop's Start menu; or SSH) and run:

```bash
curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash
```

It downloads the add-on straight from this repository and installs it, with the app's engine (about 100 MB, or nothing if Xbox Cloud Gaming or Luna already has one). Restart EmulationStation; GeForce NOW appears in the carousel. There are no zip files to download.

- **Updating:** GeForce NOW Settings → **Updates**, or run the same line again. Your settings, sign-in and picked games are kept.
- **Pinning a version:** `curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | GFN_TAG=v2.0.0 bash` installs that tag, and Updates then follows the tag instead of main.
- **From 1.x:** the update removes the sign-in window and NVIDIA's Flatpak setup. NVIDIA's Flatpak app itself is left installed (2–3 GB); the installer says how to remove it, and the uninstaller offers to.

### How it hooks into Batocera and HippOS

Everything lives in `/userdata/system/add-ons/gfn`; the system only gets links to it:

- **Service:** `/userdata/system/services/gfn` is a link to `gfn-service.sh`, enabled with `batocera-services` (or `hippos-services`), so it shows in System settings → Services. At boot Batocera's own service starter runs it, and it links the F1 shortcuts and carousel art back into place.
- **HippOS start script:** `/userdata/system/configs/emulationstation/scripts/start/gfn-theme-logo.sh` is a link to the add-on's logo script.
- **Older Batocera** without `batocera-services`: a line in `custom.sh` instead.

## First start

1. Pick **GeForce NOW** in the carousel. The app opens on GeForce NOW.
2. Sign in: highlight **Log In** and press A. NVIDIA's sign-in page opens with the on-screen keyboard.
3. Link your stores (GeForce NOW's Settings → Connections) and open your **Library** once.
4. Close the app (hold View + Menu). Your games appear in the GeForce NOW list a moment later. To add any other game, press LB + RB + LT + RT on it in GeForce NOW.

## Controls

| Where | Button | What it does |
|---|---|---|
| Menus | D-pad / left stick | Move the green highlight |
| Menus | A | Select (a text box opens the on-screen keyboard) |
| Menus | B | Back, or close a popup |
| Menus | Y | Search |
| Menus | LB / RB | Scroll up / down a screen |
| Menus | LB + RB + LT + RT (or F8) | Add the highlighted game to EmulationStation's list, again to take it off |
| On-screen keyboard | A / X / Y / LB-RB / Menu / B | Type / delete / capitals / symbols / done / close |
| In a game | everything | Goes to the game (GeForce NOW's own in-game menu: as GeForce NOW sets it) |
| Anywhere | hold View + Menu (Select + Start), 2 s | Close GeForce NOW, back to EmulationStation |

## Settings

**GeForce NOW Settings** is in EmulationStation's GeForce NOW list (right under GeForce NOW) and in F1 → Applications (on HippOS, the Start menu): a fullscreen menu for the controller and the keyboard. Its settings are in four groups down the left: **Game list**, **Streaming**, **Controller** and **Add-on** (updates, the log, sign out, uninstall). A opens a group, B goes back. **Something not working?** Settings → Add-on → **Report a problem** turns your logs into an issue on this project's GitHub Issues page, with no GitHub account needed. It goes through the same small relay as rmach89's other add-ons (source: [ps5bato/relay](https://github.com/rmach89/ps5bato/tree/main/relay)), which holds the GitHub key. Type a title and what happened with the controller and on-screen keyboard (or a keyboard), read everything that will be sent, and press Send; Settings shows the new issue's link. Issues are public, so logins, tokens, email, IP and MAC addresses are blanked first. Up to 5 reports a day per computer. **Save logs for help** only saves the logs as `gfn-logs-<date>.zip` in the share folder (`/userdata`).

Or edit `/userdata/system/add-ons/gfn/config.json`:

| Setting | What it does |
|---|---|
| `stream_resolution` | `auto` (GeForce NOW decides), `720p`, `1080p`, `1440p`, `1600p`, `4k` or `screen` (this screen's own) |
| `stream_fps` | `auto`, `30`, `60` or `120` |
| `controller_nav` | the green highlight and on-screen keyboard in GeForce NOW's menus (`true`); `false` leaves the controller to GeForce NOW |
| `pick_combo` | LB + RB + LT + RT (or F8) adds a game to the list (`true`) |
| `gpu_acceleration` | `false` is safe mode (no graphics acceleration) |
| `report_windows` | tell NVIDIA's stream servers this is Windows (`false`; some stream options are only offered there) |
| `game_list` | `library` (default), `picked`, `free`, `library_free`, `all` or `off` |
| `game_list_3d` | 3D game boxes (`true` by default) |
| `game_list_stores` | with `all` or `free`: only these stores, e.g. `["STEAM", "EPIC"]` |
| `game_list_refresh_days` | how often NVIDIA's catalog is fetched again for `all` and the free-to-play games (3) |
| `launchbox`, `launchbox_refresh_days` | box art, logos, dates and ratings from the LaunchBox Games Database (on), fetched again every 14 days |
| `exit_combo`, `exit_hold_seconds` | the View + Menu exit |
| `steamgriddb_api_key` | your free SteamGridDB key (empty = SteamGridDB not used) |
| `list_app_entry` / `list_settings_entry` | The GeForce NOW and GeForce NOW Settings entries at the top of EmulationStation's GeForce NOW list (both `true` by default; Settings > Game list's two switches). GeForce NOW stays while the list has no games, so the system is never empty; with the game list Off, Settings stays if its switch is on |
| `display` | `auto` (Wayland when the system runs it, else X11), `wayland` or `x11` |
| `engine_download`, `electron_version` | download the engine when no Electron is already here (on); the version to download (empty = the newest) |

Settings also has **Updates** (add-on and engine), **Sign out**, and the last launch's log.

## Not tested yet on real hardware

2.0 is new. The app was tested on a stand-in GeForce NOW page (the controller highlight, the on-screen keyboard, picking games, the stream request, View + Menu), and the game list and Settings on a stand-in system. Things to check with the real GeForce NOW:

- **The highlight on GeForce NOW's pages:** whether every tile and button can be reached. Tell us where it can't (`gfn.log`).
- **Your library:** the app notes the pages of games GeForce NOW loads. If your games don't show after you open your Library, open an issue with `gfn.log` and `gfn-gamelist.log`.
- **Resolution and frame rate:** whether GeForce NOW takes what Settings asks for.

Tried it? Let us know in an [issue](https://github.com/rmach89/gfn-bato-hipp/issues).

## Logs

`/userdata/system/logs/`: `gfn.log` (the last launch: the app, the pages it opened, what was blocked), `gfn-gamelist.log` (the game list), `gfn-install.log` (install, updates and uninstall).

## Uninstall

GeForce NOW Settings → Add-on → **Uninstall GeForce NOW**: Keep everything (your NVIDIA sign-in, the app's engine and the settings), Keep the settings only, Remove everything, or Cancel (where it starts). Settings closes and GeForce NOW is removed a moment later; what happened goes to `/userdata/system/logs/gfn-install.log`. Launch Single Game is kept. Installed from BUA? Uninstall it from BUA. There's no Uninstaller shortcut in F1 → Applications (or HippOS's Start menu).

From a terminal: `bash /userdata/system/add-ons/gfn/uninstall.sh` asks the same questions (and offers to remove NVIDIA's Flatpak app, if 1.x left it). `--all` removes everything without asking.

## Credits

- [GeForce NOW Electron](https://github.com/hmlendea/gfn-electron) (hmlendea) and [GeForce Infinity](https://github.com/astralvixen/geforce-infinity) (AstralVixen) showed how GeForce NOW's web player runs in Electron on Linux: the player's addresses, the browser it expects, direct game launch, and the stream request that carries the resolution and frame rate. This add-on's app is written from those findings; no code was copied from them.
- The public catalog address and the plain list of supported games are NVIDIA's own.
- Box art, logos and game details from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), made by the LaunchBox community.
- Built from the [Xbox Cloud Gaming](https://github.com/rmach89/xcloud-batocera-hippos) and [Amazon Luna](https://github.com/rmach89/luna-batocera-hippos) add-ons: Launch Single Game, the return to the carousel, the theme art and service, the 3D boxes, the engine setup, Updates and the "add to the list" combo.

## License

MIT: see [LICENSE](LICENSE). This covers the add-on itself. NVIDIA's GeForce NOW service and website, the GeForce NOW and NVIDIA names and logos, the store logos, and art from NVIDIA, Steam, SteamGridDB and LaunchBox belong to their owners and aren't covered by it.
