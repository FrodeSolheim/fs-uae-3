---
layout: docs
title: Directories
---

# Paths and directories

FS-UAE keeps the files it uses in its data folder (called the base directory before FS-UAE 3.3.0), usually `Documents/FS-UAE` or `~/FS-UAE`: CD-ROMs, Configurations, Controllers, Floppies, Hard Drives, Kickstarts, Save States, and Cache (with the log files in `Cache/Logs`). It creates these directories when it starts, if they do not exist.

In addition, if you use FS-UAE Launcher, it will create some directories of its own. The following directories can be used by FS-UAE and/or the Launcher if found in the data folder: `Covers`, `Screenshots`, `Titles`, `Themes`.

See "Referring to directories" below if you are looking for the different ways of referring to directories and files in configuration files.

## Data folder

FS-UAE uses the first of these as its data folder:

1. The [base_dir] option, usually given on the command line: `--base-dir=/path/to/dir`.
2. The `FS_UAE_BASE_DIR` environment variable (deprecated).
3. The portable directory: the folder with a file named `Portable.ini`, in the folder of the FS-UAE executable or any folder above it, the closest one. See [Portable mode](portable-mode.md).
4. The folder named in a `base-dir` file (see below).
5. `FS-UAE` in your home directory (`$HOME/FS-UAE`), if it exists. From FS-UAE 3.1.57 and onwards.
6. `FS-UAE` in your Documents directory, which is created if needed. For Linux users: if your Documents directory is not configured according to the XDG user dir spec, `$HOME/FS-UAE` is used instead.

The `base-dir` file is read by both FS-UAE and FS-UAE Launcher if it exists:

    Windows: <APPDATA>/FS-UAE/base-dir, then <LOCALAPPDATA>/fs-uae/base-dir
    macOS: ~/Library/Preferences/fs-uae/base-dir
    Linux/other: ~/.config/fs-uae/base-dir

This file must be a simple text file with (only) the full path to the desired data folder. FS-UAE Launcher 3.3.0 writes it when you choose another folder on the Folders page of its settings (on Windows, the first one; FS-UAE Launcher does not read the `<LOCALAPPDATA>` one). On Windows, `<APPDATA>/FS-UAE` is the same folder as FS-UAE 5's default data folder, which does not mind the file.

> **Note:** For Windows users, the location of this file is `C:\Users\[username]\AppData\Roaming\FS-UAE\base-dir` (FS-UAE before 3.3.0 read only `C:\Users\[username]\AppData\Local\fs-uae\base-dir`, which it still reads after the other). Also make sure that when you create this file, that it isn't created as base-dir.txt (which won't work) - a common problem if you use Notepad or similar. It is a good idea to, temporarily or permanently, change Explorer settings to show file extension for all files.

A final option to avoid all this is to simply use the [portable version](portable-mode.md) of FS-UAE. With a portable setup, both the application and data files are placed together in the same directory, and you can move this directory around at will, even between computers.

FS-UAE finds its data folder the same way as FS-UAE Launcher, and as FS-UAE 3.2.35 and earlier. It does not use FS-UAE 5's default data folder or `Paths.ini`. FS-UAE 5 can use the same data folder if you choose it there. The `Data` folder inside it is not the data folder: it holds FS-UAE Launcher's databases and some of FS-UAE's files.

## Directories in the data folder

Each directory can be moved with an option (see the options' pages), or with a file next to `base-dir` holding its path (`kickstarts-dir`, `hard-drives-dir` and the like):

| Directory | Option | Created |
| --- | --- | --- |
| `Kickstarts` | [kickstarts_dir] | At start |
| `Configurations` | `configurations_dir` | At start |
| `Floppies` | [floppies_dir] | At start |
| `Hard Drives` | [hard_drives_dir] | At start |
| `CD-ROMs` | [cdroms_dir] | At start |
| `Save States` | [save_states_dir] | At start |
| `Controllers` | [controllers_dir] | At start |
| `Themes` | `themes_dir` | At start |
| `Cache` | `cache_dir` | At start |
| `Cache/Logs` | [logs_dir] | At start |
| `Data` | `data_dir` | At start |
| `Plugins` | `plugins_dir` | No |
| `System` | `system_dir` | No |

The log file is `FS-UAE-3.log.txt` in the logs directory.

Custom keyboard mappings are in `Data/Devs/Keyboards`, shaders in `Data/Shaders`, and custom floppy drive sounds in `Floppy Sounds` in the data folder.

### Kickstarts

FS-UAE looks for Kickstart ROMs in the Kickstarts directory, then in `ROMs` in the data folder, if it exists, and then in Amiga Forever's ROM folder (`AmigaForever/Amiga Files/Shared/rom` in the data folder). `ROMs` is where FS-UAE 5 puts the ROMs it imports, so that they are found when FS-UAE 5 uses the same data folder. FS-UAE does not create `ROMs`.

### Plugins

Plugins are looked for in `System` and `Plugins` in the data folder, and then in `Plugins` in the folder FS-UAE is installed in (the Linux and Windows downloads: next to `Libs`). A plugin in the data folder is used before the same plugin in the installation. FS-UAE is no longer a FS-UAE Launcher plugin: plugins next to an `FS-UAE` plugin folder are not loaded.

In a plugin folder (such as `Plugins/CAPSImg`), the library is looked for in `Libs/<triplet>`, the layout of FS-UAE 5's plugins (`Libs/x86_64-linux-gnu/capsimg.so`, `Libs/x86_64-w64-mingw32/capsimg.dll`, `Libs/arm64-apple-darwin/capsimg.so`), then in `<OS>/<arch>`, the layout of older plugins (`Linux/x86-64/capsimg.so`), then in the plugin folder itself.

## Media directories

The following directories are created as default locations to hold your Amiga media:

- CD-ROMs
- Floppies
- Hard Drives

The location and names of these directories can be overridden with the following options in config files: cdroms_dir, floppies_dir, hard_drives_dir.

You do not have to store your Amiga files here, but when media are located in one of these directories (or a sub-directory), you can refer to contained files without using full paths. For example a floppy image file called Lotus2.adf stored in the Floppies directory can be inserted into the first floppy drive with this option:

    floppy_drive_0 = Lotus2.adf

If the file is located outside the Floppies directory, you must instead use an absolute path or one of the other ways to specify paths.

## Referring to directories

Paths in configuration files can be specified as either:

- Relative paths
- Absolute paths
- Paths beginning with special variables

> **Note:** On Windows, you must either use forward slashes in paths in configuration files, or you must use double backslashes. Example: `C:/Amiga/Files` and `C:\\Amiga\\Files` are both correct, but `C:\Amiga\Files` is not!

Relative paths will be looked up relative to either the current directory, or (more often) relative to a relevant default directory. For example, relative floppy image paths will be looked up relative to the Floppies directory.

Absolute paths are paths beginning with a drive letter (Windows), or a slash (Linux, Mac OS X, FreeBSD).

To avoid having to use absolute paths, and to make configuration files more portable, you can prefix paths with some special variables (Note: these are not environment variables, though $HOME looks like one):

- `$CONFIG` – The directory containing the loaded configuration file.
- `$APP` – On Mac OS X, the directory containing the currently running FS-UAE 3.app (FS-UAE.app before 3.3.0), on other platforms, it is he same as $EXE. This means that $APP should normally be preferred over EXE for portability.
- `$EXE` – The directory containing the currently running FS-UAE executable.
- `$HOME` – The user's home directory.
- `$DOCUMENTS` – The user’s documents directory.
- `$BASE` – The FS-UAE data folder, usually Documents/FS-UAE, or the root of the portable directory if using the portable version.

> **FIXME**: CONFIG, APP, EXE should perhaps be renamed to CONFIGDIR, APPDIR, EXEDIR instead. Also, is EXE/EXEDIR really needed? Path to the exe inside the app bundle isn't often useful (only in same cases with bundled configs) inside the app, so maybe make a special name for that instead.

Take note that if you are specifying these prefixes as command line arguments, you must take care to avoid the shell replacing them with environment variables. Either escape the `$` with `\$` or use single quotes around the path to prevent environment variable expansion.

## Taken screenshots

Screenshots you take go to the first of:

1. the [screenshots_output_dir] option, from the configuration or the command line (FS-UAE Launcher passes it when you have set it);
2. `screenshots_output_dir` in the `[settings]` section of FS-UAE Launcher's settings file (`Settings.ini` in the data folder if it exists, otherwise `Data/Settings.ini` there), so that FS-UAE started on its own uses the directory you chose in FS-UAE Launcher. This is the only setting FS-UAE reads from that file;
3. the default screenshots directory: `FS-UAE` in your Pictures folder.

FS-UAE creates the directory when it takes the first screenshot.

When the system gives no Pictures folder, or gives your home directory itself, the default is `Pictures/FS-UAE` in your home directory instead. On Linux, the Pictures folder is `XDG_PICTURES_DIR` in `~/.config/user-dirs.dirs`, and an entry `"$HOME/"` is how xdg-user-dirs turns the folder off; `FS-UAE` there would be `~/FS-UAE`, which earlier versions take as their data folder. Exactly:

1. The Pictures folder is none when the system gives none, or gives an empty or relative path.
2. Otherwise it is compared with the home directory, element by element, after splitting both at separators and dropping empty elements (repeated separators and separators at the end) and `.` elements. `..` is kept as an element, not resolved. On Windows, `/` and `\` are both separators, and ASCII letters are compared without case. Nothing is looked up on disk, and symbolic links are not followed.
3. A Pictures folder that is not the home directory gives `<Pictures>/FS-UAE`; otherwise the default is `<home>/Pictures/FS-UAE`.

FS-UAE 5 and FS-UAE Launcher use the same rule.

## Covers, screenshots and titles for FS-UAE Launcher

See the FS-UAE Launcher page for information about the structure of the following directories:

- Covers (front covers of game boxes)
- Screenshots
- Titles (Screenshot of the game title screen)

> **Note:** Paths for covers (etc) are subject to change for FS-UAE Launcher 4.0.
