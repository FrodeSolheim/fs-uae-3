---
layout: docs
title: GameControllerDB
---

# GameControllerDB

FS-UAE maps a game controller's buttons, sticks and d-pad to its universal gamepad (south button, left stick, d-pad and so on) with a controller file. For a controller that has no controller file, it uses SDL's mapping for the controller instead: from SDL itself, or from [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB), a community database of game controller mappings for SDL. FS-UAE Launcher and FS-UAE Arcade use the same mappings, which they get from `fs-uae-device-helper`.

## The bundled gamecontrollerdb.txt

FS-UAE bundles `gamecontrollerdb.txt` from SDL_GameControllerDB, unchanged, in `fs-uae.dat`, with its licence (zlib) in `Licenses`. One file serves all platforms: SDL keeps the lines for the platform it runs on. The commit it is from is in `share/fs-uae/gamecontrollerdb.commit` in the source code, and `util/update-gamecontrollerdb` replaces it with a newer one.

## Your own gamecontrollerdb.txt

To add mappings, or to replace bundled ones, put a file named `gamecontrollerdb.txt` in the [Controllers folder](paths-and-directories.md). FS-UAE reads it after the bundled file, and a mapping in it replaces one for the same controller. A newer `gamecontrollerdb.txt` from SDL_GameControllerDB works, and so does a file with the single line that a mapping tool (such as SDL2 Gamepad Tool) or Steam gives for your controller. SDL also reads mappings from the `SDL_GAMECONTROLLERCONFIG` environment variable.

## Which mapping is used

For each controller, FS-UAE uses the first of these that exists:

1. A controller file named after the controller's GUID, in the Controllers folder, then a bundled one. A bundled file is also found by the GUID without the CRC that SDL 2.26 and newer put in it.
2. A controller file named after the controller's name and its numbers of buttons, hats, axes and balls, then one named after its name alone.
3. SDL's mapping for the controller, translated to the universal gamepad.

The log file (`fs-uae.log`) says which was used, and how many mappings were added from each `gamecontrollerdb.txt`.
