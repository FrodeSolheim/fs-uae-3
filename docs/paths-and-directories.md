---
layout: docs
title: Directories
---

# Paths and directories

FS-UAE, FS-UAE 5 and FS-UAE Launcher keep your files (Kickstarts, configurations, floppies, hard drives, save states and more) in the same directories, and find them the same way: through a file named `Paths.ini` in the data directory.

See "Referring to directories" below if you are looking for the different ways of referring to directories and files in configuration files.

## The data directory and Paths.ini

The data directory is where `Paths.ini` is:

- Windows: `%APPDATA%\FS-UAE` (for example `C:\Users\<name>\AppData\Roaming\FS-UAE`)
- macOS: `~/Library/Application Support/FS-UAE`
- Linux and other systems: `~/.local/share/FS-UAE` (or `$XDG_DATA_HOME/FS-UAE` when `XDG_DATA_HOME` is set)

These folders are hidden by default. On macOS, use Go > Go to Folder in Finder; on Windows, type `%APPDATA%\FS-UAE` in Explorer's address bar.

On Windows, the data directory is in your roaming application data folder. With a roaming domain profile, Windows copies it between computers, large floppy, hard drive and cache folders included, and OneDrive's folder backup covers Documents but not AppData: move such directories elsewhere in `Paths.ini`.

`Paths.ini` says where the base directory and each of your directories are. It is a text file like this:

    [paths]
    base_dir = /home/user/FS-UAE
    roms_dir = Kickstarts
    hard_drives_dir = Hard Drives

`base_dir` is relative to the folder `Paths.ini` is in, every other path relative to `base_dir`, unless it is absolute or starts with `~/` (your home directory). A directory that `Paths.ini` does not list is the folder of its default name in the base directory:

| Key | Default folder | Earlier name |
| --- | --- | --- |
| `roms_dir` | `ROMs` | `Kickstarts` |
| `configurations_dir` | `Configurations` | |
| `floppies_dir` | `Floppies` | |
| `hard_drives_dir` | `Hard drives` | `Hard Drives` |
| `cdroms_dir` | `CD-ROMs` | |
| `save_states_dir` | `Save states` | `Save States` |
| `controllers_dir` | `Controllers` | |
| `keyboards_dir` | `Keyboards` | `Data/Devs/Keyboards` |
| `themes_dir` | `Themes` | |
| `shaders_dir` | `Shaders` | `Data/Shaders` |
| `plugins_dir` | `Plugins` | `Plugins`, `System`, `Data/Plugins` |
| `floppy_sounds_dir` | `Floppy sounds` | `Floppy Sounds` |
| `whdload_dir` | `WHDLoad` | the base directory |
| `saves_dir` | `Saves` | `Data/Saves` |
| `images_dir` | `Images` | `Data/Images` |
| `databases_dir` | `Databases` | `Data/Databases` |
| `cache_dir` | `Cache` | |
| `logs_dir` | `Logs` | `Cache/Logs` |

The log file is `FS-UAE-3.log.txt` in the logs directory (FS-UAE 5's is `FS-UAE-5.log.txt` next to it).

### The first start

When there is no `Paths.ini`, FS-UAE looks for the directories you already have and writes `Paths.ini` with what it found. It looks for a base directory from earlier versions:

1. the folder named in a `base-dir` file, FS-UAE Launcher's before FS-UAE's: `%APPDATA%\fs-uae-launcher\base-dir`, `%APPDATA%\fs-uae\base-dir` and `%LOCALAPPDATA%\fs-uae\base-dir` on Windows, `~/Library/Preferences/fs-uae-launcher/base-dir` and `~/Library/Preferences/fs-uae/base-dir` on macOS, `~/.config/fs-uae-launcher/base-dir` and `~/.config/fs-uae/base-dir` on Linux (in `$XDG_CONFIG_HOME` when it is set). The file holds only the full path of the folder;
2. `~/FS-UAE`;
3. `Documents/FS-UAE`.

If it finds one, `Paths.ini` points to it and to the folders in it, with the names they have (such as `Kickstarts`), so you keep using your files where they are. Otherwise the data directory itself is the base directory, and the new folders are made there.

If your base directory is on an external drive, connect it before the first start of an updated FS-UAE or FS-UAE Launcher. Otherwise your folders are not found, and `Paths.ini` gets the directories of a new system: edit it, or delete it once the drive is connected.

FS-UAE creates the ROMs, configurations, floppies, hard drives, CD-ROMs and plugins directories at start, wherever `Paths.ini` puts them, and the others when it needs them. If one cannot be created (on a drive that is not connected, for example), FS-UAE does not start: it prints the error, naming the directory and `Paths.ini`. A missing directory is created with its parents, though: one on a mount point (such as `/media/usb`) whose drive is not mounted is created on the system disk.

Earlier versions created a `Data` folder in the base directory. FS-UAE no longer does: keyboard mappings, shaders and custom floppy sounds are in `keyboards_dir`, `shaders_dir` and `floppy_sounds_dir` (with your earlier folders, `Data/Devs/Keyboards`, `Data/Shaders` and `Floppy Sounds`, found at the first start). Plugins are looked for in `plugins_dir` first, then in `System` and `Plugins` in the base directory, and then in `Plugins` in the folder FS-UAE is installed in (the Linux and Windows downloads: next to `Libs`). A plugin in the base directory is used before the same plugin in the installation. FS-UAE is no longer a FS-UAE Launcher plugin: plugins next to an `FS-UAE` plugin folder are not loaded.

After that, only you change `Paths.ini`. To detect the directories again, delete it. If `Paths.ini` is not valid (a line that is not `key = value`, a key given twice, an empty value, no `base_dir`, or a file that is not UTF-8 text), FS-UAE does not start: it prints the error, with the file and the line, and writes it in the log.

`fs-uae-device-helper`, which FS-UAE Launcher runs to list the input devices, only reads: it finds the keyboards directory the same way, but writes no `Paths.ini` and creates no directories. When `Paths.ini` is not valid, it prints a warning and lists the devices without your custom keyboards.

### Directories set by hand

Earlier versions read the location of a single directory from a file next to `base-dir` (`kickstarts-dir`, `hard-drives-dir` and the like). These files are no longer read: put the path into `Paths.ini` instead, for example:

    roms_dir = /path/to/kickstarts

The `*_dir` options (such as [kickstarts_dir], [hard_drives_dir] and [save_states_dir], and also `keyboards_dir`, `shaders_dir`, `floppy_sounds_dir` and `plugins_dir`) still override `Paths.ini` for a run.

## Base directory

The data directory, and with it `Paths.ini`, is found in this order:

1. A base directory chosen for the run: the [base_dir] option (`--base-dir=/path/to/dir` on the command line), or else the `FS_UAE_BASE_DIR` environment variable (deprecated). That folder's own `Paths.ini` is read; without one, its folders are detected for the run only, and nothing is written. A `Paths.ini` in the data directory is not used.
2. The portable directory: a file (or folder) named `Portable.ini` in the folder of the FS-UAE executable or any folder above it, the closest one. See [Portable mode](portable-mode.md).
3. The data directory above.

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
- `$APP` – On Mac OS X, the directory containing the currently running FS-UAE.app, on other platforms, it is he same as $EXE. This means that $APP should normally be preferred over EXE for portability.
- `$EXE` – The directory containing the currently running FS-UAE executable.
- `$HOME` – The user's home directory.
- `$DOCUMENTS` – The user’s documents directory.
- `$BASE` – The base directory, `base_dir` in `Paths.ini`.

> **FIXME**: CONFIG, APP, EXE should perhaps be renamed to CONFIGDIR, APPDIR, EXEDIR instead. Also, is EXE/EXEDIR really needed? Path to the exe inside the app bundle isn't often useful (only in same cases with bundled configs) inside the app, so maybe make a special name for that instead.

Take note that if you are specifying these prefixes as command line arguments, you must take care to avoid the shell replacing them with environment variables. Either escape the `$` with `\$` or use single quotes around the path to prevent environment variable expansion.

## Taken screenshots

Screenshots you take go to the first of:

1. the [screenshots_output_dir] option, from the configuration or the command line (FS-UAE Launcher passes it when you have set it);
2. `screenshots_output_dir` in the `[settings]` section of FS-UAE Launcher's settings file (`Settings.ini` in the base directory, or the file `settings_file` in `Paths.ini` names), so that FS-UAE started on its own uses the directory you chose in FS-UAE Launcher. This is the only setting FS-UAE reads from that file;
3. the default screenshots directory: `FS-UAE` in your Pictures folder.

FS-UAE creates the directory when it takes the first screenshot.

When the system gives no Pictures folder, or gives your home directory itself, the default is `Pictures/FS-UAE` in your home directory instead. On Linux, the Pictures folder is `XDG_PICTURES_DIR` in `~/.config/user-dirs.dirs`, and an entry `"$HOME/"` is how xdg-user-dirs turns the folder off; `FS-UAE` there would be `~/FS-UAE`, which earlier versions take as their base directory. Exactly:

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
