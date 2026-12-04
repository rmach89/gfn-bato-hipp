# GeForce NOW for Batocera & HippOS

Play **GeForce NOW** from the EmulationStation carousel on [Batocera](https://batocera.org) and [HippOS](https://hippos-linux.org). This add-on installs **NVIDIA's official GeForce NOW app for Linux** and adds GeForce NOW to the carousel. It can also fill EmulationStation's list with the games in your GeForce NOW library, with their pictures and 3D game boxes. Picking a game opens NVIDIA's app straight into that game.

**Install with one line** (no zip to download):

```bash
curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash
```

> **Community project, use at your own risk.** It runs NVIDIA's official GeForce NOW app; this add-on itself is not affiliated with, endorsed by or sponsored by NVIDIA. NVIDIA, GeForce and GeForce NOW are trademarks of NVIDIA Corporation. The GeForce NOW app is NVIDIA's and is downloaded from NVIDIA; this add-on contains none of it.

What changed in each version: [CHANGELOG.md](CHANGELOG.md).

![The GeForce NOW system in the carousel](docs/images/1-carousel.jpg)

## How it works

Xcloud and Luna each run an app of their own. This add-on doesn't: **NVIDIA's own app does the streaming.** The add-on is the Batocera side around it.

| | This add-on | NVIDIA's GeForce NOW app |
|---|---|---|
| Install | Adds NVIDIA's Flatpak repository and installs `com.nvidia.geforcenow` | |
| Carousel | The GeForce NOW system, logo, background, F1 shortcuts | |
| Game list | Your games in `/userdata/roms/gfn`, with pictures and 3D boxes (art and details also from the LaunchBox Games Database) | Your library and NVIDIA's game catalog |
| Starting a game | Opens NVIDIA's app straight into that game | Sign-in, queue, streaming |
| Exiting | Hold **View + Menu** (Select + Start): the app closes | |
| Stream quality, resolution, frame rate | | NVIDIA's own Settings |

Starting a game uses the app's own direct-launch option, the one its desktop shortcuts use:
`flatpak run --command=/app/cef/GeForceNOW com.nvidia.geforcenow --url-route='#?cmsId=…&launchSource=External…'`

## Features

- **NVIDIA's official app**, installed and kept up to date from NVIDIA's own Flatpak repository. On Batocera, Flatpak keeps it in `/userdata/saves/flatpak`, so it survives reboots and Batocera updates.
- **Your games in EmulationStation's list** (Settings → Game list):
  - **Your GeForce NOW library** (the default): the games you own on the stores you've linked in the app (Steam, Epic, Ubisoft, Xbox...). They're read from the pages NVIDIA's app saves, so open the app once and visit your Library.
  - **Free-to-play games**: every game NVIDIA marks Free To Play (Fortnite-style games you don't have to buy; you still sign in to the game's store or account when it asks).
  - **Your library plus the free-to-play games**: both together.
  - **Every GeForce NOW game**: NVIDIA's whole catalog (thousands of games: slow and big).
  - **Off**: just GeForce NOW itself.
  - The list updates itself after the app closes: your library each time, the whole catalog every few days. Play counts, favourites and hidden games you set in EmulationStation are kept.
- **LaunchBox Games Database**: real box art, clear logos (EmulationStation's marquee), release dates, community ratings, player counts and ESRB ratings (E and E10+ games are marked kid-friendly). LaunchBox publishes its whole database as one daily file; the add-on downloads it every two weeks, keeps only the GeForce NOW games from it (a small `launchbox-index.json`), and deletes the download. Turn it off with `"launchbox": false`.
- **3D game boxes**: a black case with the GeForce NOW header and green line on top, and a badge in the bottom-left corner for the store the game plays from, in the same style as Xbox Cloud Gaming's control badges: Steam, Epic, Ubisoft, Xbox, EA, Battle.net and GOG logos (the store's name for any other).
  - **Art order:** NVIDIA's own art first, then SteamGridDB's (with a free key, below), then LaunchBox's. Covers also try Steam's tall cover (no key needed) before LaunchBox. Wide art is shown whole over a blurred copy of itself.
  - **SteamGridDB (optional):** fan-made covers, logos and backgrounds for the games NVIDIA has no pictures for. Make a free account on steamgriddb.com, copy the key from Preferences > API, and enter it in GeForce NOW Settings > SteamGridDB key (controller on-screen keyboard, or type/paste on a keyboard). It's checked when saved, and the list is updated with the new pictures. SteamGridDB is only asked about games missing NVIDIA art, and answers are kept 30 days.
  - **Spine:** LaunchBox's spine scan when it has one, else a black spine with the game's name.
  - **GeForce NOW stays on top:** a cover or spine that comes with another banner across its top (an Xbox or PC band, say) gets that band replaced by the GeForce NOW header.
- **Hold View + Menu (2 s)** to close NVIDIA's app and get back to EmulationStation. The buttons still reach the game too.
- **Sign-in window, no web browser needed**: when NVIDIA's app asks for its sign-in page and the system has no browser to open it (Batocera), it opens fullscreen in the add-on's own sign-in window, with the controller and an on-screen keyboard (A types, X deletes, Y capitals, LB/RB symbols, Menu is Done; hold View + Menu to close it). It opens nothing but NVIDIA's sign-in pages (and the Google, Apple, Discord, Microsoft, Battle.net, Facebook, Epic and Steam sign-ins NVIDIA offers), hands the sign-in back to NVIDIA's app and closes itself. It runs on the same engine as Xbox Cloud Gaming and Amazon Luna (Electron). **If Electron is already on the machine** (Xbox Cloud Gaming's, Luna's, or one installed on the system, on Batocera and HippOS alike), **that copy is used as it is**, whatever its version: nothing is downloaded, and it takes no extra space (the sign-in window's folder is hard links to the same files, with its own app, so the other add-on isn't touched and the window keeps working if that add-on updates or is removed). When both are there, the newer one is used. Only with no Electron on the machine does the installer get one from Electron's GitHub releases (about 100 MB, checked against Electron's checksums). It doesn't need either add-on.
- **Launch Single Game** (optional): with no games in the list, picking GeForce NOW opens the app straight away, and closing it takes you back to the carousel.

![Your games in the list](docs/images/2-game-list.jpg)
![3D game boxes (made-up sample games)](docs/images/3-3d-boxes.jpg)
![The store badges up close](docs/images/3b-store-badge-closeup.png)
![The sign-in window on its real engine (on a test page)](docs/images/7-signin-window-real.png)
![GeForce NOW Settings: a fullscreen menu for the controller and the keyboard](docs/images/9-settings.png)
![A cover's platform banner and a spine scan's top, replaced by the GeForce NOW header](docs/images/8-banner-and-spine.jpg)

## What you need

- **Batocera on a 64-bit PC or Steam Deck (x86_64)**, or HippOS with Flatpak. NVIDIA's Linux app is made for 64-bit PCs only: **ARM boards (Raspberry Pi, RK3588...) can't run it.**
- **On Batocera, the Wayland build (x86-64-v3).** That's where NVIDIA's app has been tested working; the add-on sees Wayland and starts the app on it.
- **Graphics that decode H.264/H.265 video in hardware**: roughly a GeForce GTX 10-series or newer, or a recent AMD or Intel GPU (NVIDIA recommends driver 580+ on NVIDIA cards, Mesa 24.2.8+ on AMD/Intel).
- **About 4 GB free** in `/userdata`: NVIDIA's app and the runtime it needs take 2–3 GB.
- **An NVIDIA account** with a GeForce NOW membership (free or paid), and the games on a linked store.
- **An internet connection**: 25 Mbps or more, wired or 5 GHz Wi-Fi.

## On HippOS

Everything goes in `/userdata`: nothing is put in HippOS's system area, so its updates leave the add-on alone.

- **Carousel logo:** HippOS's main theme (es-theme-hippos) ships the GeForce NOW logo itself, and the add-on never touches it. HippOS's other built-in themes (es-theme-hippos-minimal) show each system's logo in one colour, tinted to match the theme: the add-on gives them a one-colour GeForce NOW logo, placed with HippOS's password-free `sudo` and put back after HippOS updates. Themes in `/userdata/themes` get the logo too. A logo HippOS ships is never replaced or removed, not even by the uninstaller.
- **NVIDIA's app:** installed as a Flatpak for the `hippos` user (`flatpak --user`), the way HippOS installs its own Flatpaks. Flatpak must be on HippOS first (`sudo apt install flatpak`); the installer stops and says so if it isn't. HippOS lists every installed Flatpak in its own Flatpak system, so NVIDIA's app shows up there too; picking it there opens the app without the add-on's extras (View + Menu exit, game list update).
- **Service:** the `gfn` service is added through `hippos-services` (EmulationStation → Services). HippOS doesn't start services at boot, so the carousel logo is put back by an EmulationStation start script (a link to the add-on's own script) instead.
- **F1 menu:** the three shortcuts go in the desktop's applications menu.
- **Controller hotkeys:** HippOS's combos (Select + Start → Esc and so on) are switched off while NVIDIA's app is open, so they don't reach the game; they're back when it closes.
- **View + Menu exit:** it reads the controllers directly, so your user must be in the `input` group. If it isn't, `gfn.log` says so.
- **Questions:** the installer asks nothing on HippOS (Launch Single Game stays off; `GFN_SINGLE_LAUNCH=yes` adds it).

![On HippOS: the logo in the theme's own colour (mock-up)](docs/images/5-hippos-teal.jpg)

## Install

Open a terminal (F1 → Applications → xterm, or SSH) and run:

```bash
curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash
```

It downloads the add-on straight from this repository, installs it, then downloads NVIDIA's app (2–3 GB: this takes a while). Restart EmulationStation; GeForce NOW appears in the carousel. There are no zip files to download.

- **Updating:** run the same line again. Your settings are kept. A copy already installed also checks this repository for a newer version and offers it.

### How it hooks into Batocera and HippOS

Everything lives in `/userdata/system/add-ons/gfn`; the system only gets links to it:

- **Service:** `/userdata/system/services/gfn` is a link to `gfn-service.sh`, enabled with `batocera-services` (or `hippos-services`), so it shows in System settings → Services. At boot Batocera's own service starter runs it, and it links the F1 shortcuts and carousel art back into place.
- **HippOS start script:** `/userdata/system/configs/emulationstation/scripts/start/gfn-theme-logo.sh` is a link to the add-on's logo script.
- **Older Batocera** without `batocera-services`: a line in `custom.sh` instead.

## First start

1. Pick **GeForce NOW** in the carousel. NVIDIA's app opens.
2. Sign in to your NVIDIA account: the sign-in window opens by itself with the on-screen keyboard.
3. In the app, link your stores (Settings → Connections) and open your **Library** once.
4. Close the app (hold View + Menu). Your games appear in the GeForce NOW list a moment later.

## Controls

| Action | Controller | |
|---|---|---|
| Close NVIDIA's app, back to EmulationStation | hold View + Menu (Select + Start), 2 s | Settings can turn it off or change the time |
| NVIDIA's in-game menu | NVIDIA's own (hold Menu by default) | Set in NVIDIA's app |

## Settings

F1 → Applications → **GeForce NOW Settings** (a menu in a terminal window), or edit `/userdata/system/add-ons/gfn/config.json`:

| Setting | What it does |
|---|---|
| `game_list` | `library` (default), `free` (free-to-play games), `library_free` (your library plus the free-to-play games), `all` or `off` |
| `game_list_3d` | 3D game boxes (`true` by default) |
| `game_list_stores` | with `all` or `free`: only these stores, e.g. `["STEAM", "EPIC"]` |
| `game_list_refresh_days` | how often NVIDIA's catalog is fetched again for `all` and the free-to-play games (3) |
| `launchbox`, `launchbox_refresh_days` | box art, logos, dates and ratings from the LaunchBox Games Database (on), fetched again every 14 days |
| `exit_combo`, `exit_hold_seconds` | the View + Menu exit |
| `steamgriddb_api_key` | your free SteamGridDB key (empty = SteamGridDB not used) |
| `settings_in_list` | GeForce NOW Settings as the second entry in EmulationStation's GeForce NOW list, under GeForce NOW itself (`true`) or not (`false`); also in GeForce NOW Settings |
| `display` | `auto` (Wayland when the system runs it, as Batocera's Wayland builds do, else X11), `wayland` or `x11` |
| `runtime` | `latest`: NVIDIA's app runs on the newest `org.freedesktop.Platform` on Flathub (26.08 today), installed with its graphics drivers and checked weekly; a branch such as `26.08`; or `app` for the one NVIDIA's app asks for (24.08, no longer updated) |
| `no_sandbox` | `auto` adds `--no-sandbox` when running as root (Batocera) |
| `app_args` | extra options for NVIDIA's app |
| `sign_in_helper`, `sign_in_window`, `sign_in_engine_download`, `electron_version` | open NVIDIA's sign-in page in the sign-in window; download its engine when no Electron is already here (on); the version to download (empty = the newest; an Electron already here is used whatever its version) |

Stream quality, resolution, frame rate and codec are set in NVIDIA's app.

## Not tested yet on real hardware

This is a new add-on. It was tested end to end on a stand-in system: installing, launching the app and a game, the View + Menu exit, the game list and the uninstaller. It hasn't yet run with NVIDIA's real app on a Batocera machine. Things to check there:

- **Sign-in**: whether NVIDIA's app asks for its sign-in page the way the sign-in window catches it (`gfn-signin.log` shows what happened).
- **Fullscreen**: whether NVIDIA's app opens fullscreen on Batocera's display. If not, there's a setting for it in NVIDIA's app.
- **Root**: Batocera runs everything as root. If the app won't start, try `"no_sandbox": false` or `true`, and check `/userdata/system/logs/gfn.log`.
- **Your library**: the pages NVIDIA's app saves may change between versions. If your games don't show, open an issue with `gfn-gamelist.log`.
- **LaunchBox**: its database file is large; the first game list update takes a few minutes longer while it's downloaded and read (about 1.5 GB free is needed for that moment).

Tried it? Let us know in an [issue](https://github.com/rmach89/gfn-bato-hipp/issues).

## Logs

`/userdata/system/logs/`: `gfn.log` (the last launch), `gfn-gamelist.log` (the game list), `gfn-install.log` (install and uninstall).

## Uninstall

F1 → Applications → **GeForce NOW Uninstaller**, or `bash /userdata/system/add-ons/gfn/uninstall.sh`. It asks whether to also remove NVIDIA's app (and your NVIDIA sign-in on this machine), Launch Single Game and the settings. `--all` removes everything without asking.

## Credits

- The direct-launch option and where the app keeps its library pages were documented by the community projects [GFN Sync](https://github.com/supernebuleux/GFNOW-SYNC) and [Klay](https://github.com/gshipley/Klay); the public catalog address and the plain list of supported games are NVIDIA's own. No code was copied from them.
- Box art, logos and game details from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com), made by the LaunchBox community.
- Built from the [Xbox Cloud Gaming](https://github.com/rmach89/xcloud-batocera-hippos) and [Amazon Luna](https://github.com/rmach89/luna-batocera-hippos) add-ons: Launch Single Game, the return to the carousel, the theme art and service, and the 3D boxes.

## License

MIT: see [LICENSE](LICENSE). This covers the add-on itself. NVIDIA's GeForce NOW app, the GeForce NOW and NVIDIA names and logos, the store logos, and art from NVIDIA, Steam, SteamGridDB and LaunchBox belong to their owners and aren't covered by it.
