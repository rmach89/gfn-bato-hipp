# Changelog

Every version of the GeForce NOW add-on for Batocera and HippOS. Download them from [Releases](https://github.com/rmach89/gfn-batocera-hippos/releases).

## 1.0.0

First version, built from the Xbox Cloud Gaming and Amazon Luna add-ons. Unlike those, it uses **NVIDIA's official GeForce NOW app for Linux** instead of an app of its own.

- Installs NVIDIA's app (`com.nvidia.geforcenow`) from NVIDIA's own Flatpak repository, with the runtime from Flathub, and keeps it up to date from Settings.
- GeForce NOW in the carousel, with the NVIDIA GeForce NOW logo and a background, in every theme that has system logos (and HippOS's built-in theme).
- Your games in EmulationStation's list: your GeForce NOW library (read from the app's saved pages), every GeForce NOW game (NVIDIA's catalog), or off. Each game opens NVIDIA's app straight into it.
- Box art, clear logos, release dates, ratings, players and kid-friendly flags from the LaunchBox Games Database.
- 3D game boxes in GeForce NOW green (LaunchBox's box scans, Steam's tall covers or NVIDIA's key art), with a badge for the store each game plays from (the Steam, Epic, Ubisoft and Xbox logos, the name for the others).
- Hold View + Menu (Select + Start) for 2 seconds to close NVIDIA's app.
- No web browser: NVIDIA's sign-in page opens in the add-on's own fullscreen sign-in window, with the controller and an on-screen keyboard, on its own copy of the same engine as Xbox Cloud Gaming and Amazon Luna, set up by the installer.
- GeForce NOW Settings and Uninstaller in F1 → Applications; Launch Single Game (optional).
- 64-bit PCs and Steam Deck only (NVIDIA's Linux app isn't made for ARM).
