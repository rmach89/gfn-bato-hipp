# Changelog

Every version of the GeForce NOW add-on for Batocera and HippOS. Install or update with `curl -fsSL https://raw.githubusercontent.com/rmach89/gfn-bato-hipp/main/install.sh | bash`.

## 2.0.36

- **Report a problem can also say you tested something.** "What is it about?" at the top has three choices: Something is wrong, I tested this: it works, and I tested this: not right. A test's title starts with "Test (works)" or "Test (not right)". The text-mode Settings asks the same.

## 2.0.35

- **Report a problem needs no GitHub account now.** Your logs go to the relay rmach89's add-ons share (`ps5bato/relay`), which opens the issue on this project's GitHub, the same way Amazon Luna's Send to the developer does. This replaces 2.0.34's GitHub page in the GeForce NOW window, which asked you to sign in to GitHub.
  - Settings checks first that the relay takes GeForce NOW's logs ("Not available yet" if not).
  - You type a title and what happened with the controller and the on-screen keyboard. It now has capitals (Shift), spaces and punctuation, and a real keyboard works too.
  - You read everything that will be sent, and only Send sends it. Settings then shows the new issue's link.
  - Logins, tokens, sign-in codes, email, IP and MAC addresses are blanked first.
  - What's sent: the end of the add-on's logs (the app, install, game list, boot and engine logs, and Batocera's es_launch log), plus the system, CPU, graphics, memory, engine and the add-on's main choices.
  - Up to 5 a day per computer.
- The text-mode Settings' option 16 does the same in the terminal.
- **Save logs for help is gone.** Report a problem sends the logs now, so the zip isn't needed; updating removes its helper.
- The add-on's 2.0.34 report window (`--report`, `--gfn-report`) is gone.

## 2.0.34

- **Report a problem** (Settings > Add-on; option 17 in the text-mode Settings) sends a report to the developer.
  - It saves the logs as Save logs for help does, then opens a new issue on this project's GitHub in the GeForce NOW window. The title and the machine details are already filled in, with a spot for what happened.
  - The logs zip is attached to the issue by itself.
  - The user signs in to GitHub if it asks, using the controller and the on-screen keyboard, then presses Submit. The window closes and Settings shows the new issue's link. Closing the window without submitting says "Not sent" and keeps the zip in the share folder.
  - Settings waits behind the window, so EmulationStation doesn't take the controller back.
- Save logs for help now says it only saves.

## 2.0.33

- **Save logs for help** (Settings > Add-on; option 16 in the text-mode Settings), like Xbox Cloud Gaming's. It saves `gfn-logs-<date>.zip` in the share folder (`/userdata`) to send to the developer. Inside are GeForce NOW's logs (the newest 2 MB of each), its settings and `about.txt`: the add-on and engine versions, Batocera or HippOS and its version, the machine type, the display, the game list and stream choices, and whether it came from BUA. Nothing that signs you in goes in. Sign-in links' codes, tokens and IDs, email addresses and anything token-like are replaced, and the SteamGridDB key is blanked. GeForce NOW's saved pages (your library) and your sign-in are left out.

## 2.0.32

Brings GeForce NOW in line with Xbox Cloud Gaming 1.3.9 to 1.3.12.

- **A BUA install is recognised and remembered.** The installer knows Batocera Unofficial Add-ons is running it: its app's `dialog` is a shell function, or BUA's installer sets `GFN_VIA_BUA=1`. It then writes `installed-by-bua`, which was `installed-from-bua` before and is renamed on update. The add-on's own updates keep it; installing by hand from a terminal removes it.
- **BUA installs leave updates to BUA.** Settings has no Updates row and doesn't check for updates. The updater does nothing and drops any staged update, so the add-on doesn't have two updaters. The Add-on group says "Updated by BUA".
- **Uninstall GeForce NOW has four choices:** Keep everything, Keep the settings only, Remove everything, and Cancel (where it starts). Settings closes and the uninstaller runs on its own a moment later (`uninstall.sh --from-app --keep=1|2|3`), writing to the install log. Launch Single Game is kept. It's hidden for BUA installs, which uninstall from BUA.
- **Two switches for the list entries:** Settings > Game list > Show "GeForce NOW" and Show "GeForce NOW Settings". They replace 2.0.31's four-way choice, and that choice carries over, as does the older "Settings in the game list" off. GeForce NOW stays while the list has no games; with the game list Off, Settings stays if its switch is on. The list changes at once, and EmulationStation reloads it once Settings has closed (the new `Sync-GameList.py entries`). Updates and reinstalls keep the choice.
- In Settings, a group of six fits on screen (the Game list group).

## 2.0.31

- **Choose what's at the top of the game list.** Settings > Game list > **Top of the game list**: GeForce NOW and Settings (the default), GeForce NOW only, Settings only, or Neither (just the games). It replaces "Show Settings in the game list". If you had that off, you get GeForce NOW only. GeForce NOW stays while the list has no games (for example with the game list Off), so the system never disappears from the carousel. Updates keep your choice.

## 2.0.30

- **Settings is organized into groups.** The long list is now four groups down the left: **Game list**, **Streaming**, **Controller** and **Add-on** (updates, the last launch's log, sign out, uninstall), with Close Settings below them. Each group's settings show on the right in a narrower column, so each value sits next to its name, and every setting's explanation is written under it. A short line under each group shows where things stand (the list you chose, the stream quality, "Up to date"). A opens a group, B goes back, and B on the groups closes Settings.
- The add-on's version is shown once in the header, not twice.
- On narrow (4:3) screens, long setting names get a little smaller instead of running into their values.

## 2.0.29

- **Settings no longer freezes at the end of an update or other task.** If the task finished while the screen was being drawn, the screen could stop updating: the spinning ring froze and "Working…" stayed up after the work was done. The screen now always catches up, and it redraws at least once a second whatever happens.

## 2.0.28

- **Uninstalling is in Settings now.** GeForce NOW Settings > **Uninstall GeForce NOW** shows what to keep (your NVIDIA sign-in and the app's engine, Launch Single Game, the add-on's settings), with Uninstall now and Cancel. It starts on Cancel, and Settings closes when it's done. The text-mode Settings has it too.
- **No more GeForce NOW Uninstaller shortcut** in F1 > Applications or HippOS's Start menu: one less icon. Updating removes the old one.

## 2.0.27

- **Installed from Batocera Unofficial Add-ons (BUA), there's no Uninstaller shortcut.** BUA's own Uninstall removes GeForce NOW, so F1 > Applications (or HippOS's Start menu) only gets GeForce NOW and GeForce NOW Settings. The add-on remembers it came from BUA, so its own updates (Settings > Updates) keep it that way. Installs from the terminal still get the Uninstaller shortcut.

## 2.0.26

- HippOS: the installer and README now say **Start menu**, since HippOS has no F1 menu. That's where GeForce NOW, GeForce NOW Settings and GeForce NOW Uninstaller are.

## 2.0.25

- **Follows Batocera Unofficial Add-ons' (BUA) rules.** On old Batocera without services, the add-on's boot line is added to the end of custom.sh, and the file is no longer rewritten. That file holds every add-on's boot lines.
- **The uninstaller works the way BUA runs uninstallers.** BUA's no-questions uninstall (`--ignore-warning`, LB + RB in its app) removes everything without asking. Answering No in BUA's app now tells BUA nothing was removed, so GeForce NOW stays on its list.

## 2.0.24

- **Signing in with Google works.** Google turns away sign-ins from apps built on Chromium ("Couldn't sign you in. This browser or app may not be secure"), and the app is built on Electron, which is Chromium. Google's sign-in pages now get a Firefox identity, which Google accepts. That covers both what each request says (no Chromium browser hints) and what the page's scripts can see. GeForce NOW's own pages still get Edge, which the player needs.

## 2.0.23

- **No more "NVIDIA only" lists at all.** NVIDIA only free-to-play and Library + NVIDIA only free-to-play are gone too. Their games (Enlisted, War Thunder, Genshin Impact...) are all in **Free-to-play games**, which is where you're moved if you had one of them chosen (or **Library + free-to-play**). The game lists are now: Your library, Games I pick, Free-to-play, Library + free-to-play, Every GeForce NOW game, and Off.

## 2.0.22

- **The NVIDIA only lists are gone.** They held only NVIDIA's instant-play demos, which stop partway and send you to buy the game. If you had **NVIDIA only** or **Library + NVIDIA only** chosen, you now get **NVIDIA only free-to-play** or **Library + NVIDIA only free-to-play**.

## 2.0.21

- **NVIDIA only free-to-play no longer lists games that need Steam or Epic.** Caliber had no store in NVIDIA's list, so it slipped in. Games with no named store are now left out, and Caliber shows as Steam. EVE Online is labeled by NVIDIA as using its own launcher, but it signs in through Steam or Epic, so it's left out too and shown as "Steam or Epic". A short built-in list covers games NVIDIA labels wrong.
- Games that play through the publisher's own launcher (Albion Online, Wuthering Waves, Genshin Impact...) all say "Publisher's launcher" now, instead of some saying "Free to play".

## 2.0.20

- **Works cleanly with Batocera Unofficial Add-ons (BUA).** With BUA installed, the app used to put BUA's whole shared-library folder in front of Batocera's. That folder includes its own Wayland, GTK and (on ARM) video-decoding libraries, so they could replace Batocera's. On ARM it also added the PC copies and skipped the printing-library stand-in. Now the app borrows only the one printing library it needs from BUA, or uses its own stand-in. The README has a BUA section.

## 2.0.19

- **Games from the list start again (Enlisted, Legends of Runeterra, Caliber and others).** Their game list files were missing the game's short name and ID, so GeForce NOW answered "invalidParams" and showed "There was a problem starting your game". The game list now takes them from GeForce NOW's own pages that the app notes while you browse, and the app looks them up itself when a file still lacks them. After updating, run **Update the game list now** once so the files are rewritten.
- **Game lists work even when NVIDIA's catalog can't be read:** the free-to-play and NVIDIA-only lists, covers and controller badges are filled from the pages the app noted.
- **NVIDIA only** now means the games GeForce NOW plays itself with no other account (NVIDIA's instant-play demos and bundles).

## 2.0.18

- **Close means back to the list:** when GeForce NOW says "There was a problem starting your game" for a game from the list, Close (A, B or Enter) takes you straight back to EmulationStation. No more retry loop.
- **No GeForce NOW menus when starting a game from the list:** a "Starting <game>…" screen covers GeForce NOW while it gets the game going, and goes when the game's picture appears. It steps aside for anything that needs you: GeForce NOW's error message, a first-time question (Agree & Continue), a sign-in.

## 2.0.17

- **"There was a problem starting your game": Close works with the controller.** The stream page counts as a game only once the game's picture plays; before that (loading, a queue, an error), the highlight works there, and an error message's Close is highlighted by itself so A presses it.
- **Server location (regions) with the controller:** list boxes can be highlighted, and left / right step through their choices (A: the next one); GeForce NOW's own drop-down lists open with A, with the highlight on the chosen region, and A picks another.

## 2.0.16

- **Steam covers for games NVIDIA's pages didn't give a Steam ID** (Caliber, for one): the game is looked up by name in Steam's store (an exact name match only), so Steam's tall cover and its controller information are used. Kept 60 days; at most 100 lookups an update.
- **Your own covers:** put a picture in `/userdata/system/add-ons/gfn/covers/` named after the game (`Caliber.png`) or its GeForce NOW ID, then update the game list: it's used before any other cover, on the 3D box too.

## 2.0.15

- **Progress in the ring:** while Settings updates the game list (or the add-on, or LaunchBox's database), the spinning ring shows how far the current step has got, as a percentage.
- Long messages on that screen wrap onto the next line instead of being cut off.

## 2.0.14

- **New game lists: "NVIDIA only free-to-play" and "Library + NVIDIA only free-to-play":** the free-to-play games that don't play through Steam, Epic, Ubisoft, EA, Xbox, GOG or Battle.net (each from its store copy that needs none of them). The full free-to-play lists are unchanged.
- Settings' game list chooser fits all ten choices on the screen.

## 2.0.13

- The "No account needed" game lists are now called **NVIDIA only** and **Library + NVIDIA only**. The free-to-play lists are unchanged (every free-to-play game).

## 2.0.12

- **New game lists: "No account needed" and "Library + no account needed":** the games GeForce NOW plays on its own, with no store to link and no game account to sign in to (NVIDIA's catalog marks them with no store; a game whose description says it needs its own account is left out). Their description says "Plays on GeForce NOW with no other account." `gfn-gamelist.log` shows how NVIDIA's catalog splits by store.

## 2.0.11

- **Games from the list start again:** GeForce NOW sent the old "straight to the stream page" link back to its home page, and the app took that for the game ending and closed at once. Now GeForce NOW opens on its home page, and once it's ready the game is started with NVIDIA's own launch link (the one NVIDIA's app uses, with the game's short name and ID), with the stream page as the second try. If the game's page opens instead, its Play button is pressed for you.
- **Closing only after the game really ran:** the app goes back to the list when a game ends only once the game's picture has shown. If GeForce NOW won't start a game either way, a message says so and you're left in GeForce NOW to pick it (hold View + Menu to go back). Each step is in `gfn.log`.

## 2.0.10

- **One stop per game:** a game card is one stop for the highlight (it used to stop on the picture, then again on the name under it); A starts it.
- **No more green bar round a whole row:** a row of games, or any box holding several things to select, is never highlighted itself, and the page no longer slides sideways when the highlight moves.
- **The X on a game's banner:** icon-only buttons (an X drawn as a picture) can be highlighted and pressed, and B presses a panel's X to close it.

## 2.0.9

- **NVIDIA's own covers for your library and picked games:** a game with no NVIDIA pictures (Caliber, for one) now gets them from NVIDIA's game catalog, which is read when such a game is in the list (and kept a few days), matched by the game's ID or its name. Pictures in the other shape GeForce NOW's own pages use are read too.

## 2.0.8

- **Settings sees updates by itself:** when Settings opens it checks GitHub quietly, and the Updates item says "v2.0.9 available" (in green), "New engine", "Up to date" or "Couldn't check". Press A on it to get the update.

## 2.0.7

- **Controller and keyboard badges on the 3D boxes:** next to the store badge, a controller badge for games that work with a controller and a keyboard-and-mouse badge for keyboard-and-mouse games. A game with only the keyboard badge needs a keyboard and mouse. The game's description says it too (full, partial or no controller support). Where it comes from: NVIDIA's own data when its pages carry it, and Steam's store for games with a Steam copy (kept 60 days, at most 150 lookups an update, so a big list fills in over a few updates). `"control_badges": false` turns it off.

## 2.0.6

- **A game GeForce NOW can't start:** when GeForce NOW says "There was a problem starting your game" for a game from the list, the app tries once more by itself. If it fails again, the message's Close is highlighted, and Close takes you back to the list. Both tries are in `gfn.log` with the game's ID.
- **Messages on the stream page work with the controller:** before the game's picture appears, the stream page's messages (errors, queue questions) get the highlight like any other popup, and Close / Try again are highlighted by themselves.

## 2.0.5

- **Covers edge to edge:** the cover runs the whole width of the box, left to right, with nothing cut off at any side (a cover close to the box's shape is fitted to it; wide art keeps its blurred backdrop). Every box is drawn again on the next game list update.

## 2.0.4

- **A game from the list stays a game:** when a game started from EmulationStation's list ends, GeForce NOW closes and you're back in the list, never in GeForce NOW's menus. If GeForce NOW asks you to sign in first, it goes on to the game afterwards.

## 2.0.3

- **Whole covers on the 3D boxes:** a tall cover (Steam's, a box scan) is no longer trimmed to the box's shape; the whole picture shows, with a blurred copy of itself in the thin gaps at the sides. Every box is drawn again on the next game list update.

## 2.0.2

- **Same box art on every store:** a game listed for two stores (Apex Legends on Steam and the EA app) now shares its pictures, so both get a cover, not just the one whose store had art.
- **Names with ™ or ® now match the LaunchBox Games Database** ("Apex Legends™" was read as "Apex LegendsTM" and missed). LaunchBox's file is downloaded once more on the next game list update so those games are included.

## 2.0.1

- **Popups answer with A:** a popup's main button (GeForce NOW's "Agree & Continue", Accept, Continue, OK) is highlighted as soon as the popup appears, and the highlight stays inside the popup until it closes.

## 2.0.0

GeForce NOW now runs in an app of its own instead of NVIDIA's Flatpak app, like Xbox Cloud Gaming and Amazon Luna: NVIDIA's GeForce NOW web player in a fullscreen window, made for a controller.

- **The whole app with a controller:** a green highlight in GeForce NOW's menus (D-pad moves, A selects, B back or close a popup, Y search, LB/RB scroll), and an on-screen keyboard for signing in and searching. In a game the controller goes straight to the game. Settings can turn the highlight off.
- **Sign-in inside the app:** no separate sign-in window, no web browser, no link handler. The Flatpak, its runtime checks, the sign-in window and the link handler are gone.
- **Add any game to EmulationStation's list:** LB + RB + LT + RT (or F8) on a game; again takes it off. New game list choice **Games I pick**; picked games are in every list but Off.
- **Your library, reliably:** the app notes the pages of games GeForce NOW loads, so your Library's games reach the list (1.x read NVIDIA's app cache and could find none).
- **Stream resolution and frame rate** in Settings (up to what your membership allows).
- **Settings → Updates:** gets the newest add-on from this repository (settings, sign-in and picked games kept) and the newest engine, like Xbox Cloud Gaming. `GFN_TAG=<tag>` installs a pinned version that Updates then follows.
- **Settings:** stream resolution, frame rate, controller highlight, the add-to-list combo, graphics acceleration (safe mode), Updates and Sign out. NVIDIA-app and sign-in-window items removed.
- **Much smaller:** about 100 MB for the engine instead of 2–3 GB, and nothing when Xbox Cloud Gaming or Luna is installed (their engine is shared).
- **64-bit ARM** (aarch64) is allowed by the installer now (not tested yet).
- **From 1.x:** the update removes the old sign-in files and puts web links back on HippOS. NVIDIA's Flatpak app is left installed; the installer says how to remove it, and the uninstaller offers to.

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
