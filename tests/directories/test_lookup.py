"""FS-UAE's own directory lookup: runs the built fs-uae headless and checks the directories it
logs, the Paths.ini it reads or writes and the folders it creates.

Each run is in a temporary tree of its own, with HOME, XDG_CONFIG_HOME and XDG_DATA_HOME inside
it, and is stopped as soon as the directories it checks are logged. The shared test cases of the
lookup itself are in od-fs/tests/directories; these check what FS-UAE adds: the base_dir option and
FS_UAE_BASE_DIR, the executable's directory, the *_dir options, $BASE, the startup directories, the
errors, no Data folder, the plugin folders, and fs-uae-device-helper (found next to fs-uae).

Linux only. Skipped without FS_UAE, the path to the built fs-uae (make check sets it). Run with:

  FS_UAE=<build>/fs-uae python3 -m unittest discover -s tests/directories -v
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Dict, List, Optional

TIMEOUT = 30
# Logged after the directories and the path resolver (the *_dir options) are set up.
LAST_LINE = "[PLUGINS] Initializing"
# Logged at the end of the plugins' initialisation.
PLUGINS_LINE = "[PLUGINS] Initialized"
# Logged as the emulation starts, after the plugins.
FLOPPY_SOUNDS_LINE = '- using "Floppy Sounds" directory'
STARTUP_DIRS = ["ROMs", "Configurations", "Floppies", "Hard drives", "CD-ROMs", "Plugins"]


class Run:
    def __init__(self, returncode: Optional[int], stdout: str, stderr: str) -> None:
        # None when FS-UAE was still running and stopped.
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        # The "Directories: <key> = <value>" lines.
        self.dirs: Dict[str, str] = {}
        # The "Directories: lookup <step>, Paths.ini <status>: <path>" line.
        self.lookup = ""
        self.paths_ini_status = ""
        self.paths_ini = ""
        # The "- using "<name>" directory "<path>"" lines.
        self.used: Dict[str, str] = {}
        for line in stdout.splitlines():
            if line.startswith("Directories: lookup "):
                step, _, rest = line[len("Directories: lookup ") :].partition(", Paths.ini ")
                status, _, path = rest.partition(": ")
                self.lookup, self.paths_ini_status, self.paths_ini = step, status, path
            elif line.startswith("Directories: ") and " = " in line:
                key, _, value = line[len("Directories: ") :].partition(" = ")
                self.dirs[key] = value
            elif line.startswith('- using "'):
                name, _, rest = line[len('- using "') :].partition('" directory "')
                self.used[name] = rest.rstrip('"')


def read_lines(stream, lines: "queue.Queue[Optional[str]]") -> None:
    for line in iter(stream.readline, ""):
        lines.put(line)
    lines.put(None)


class LookupTestCase(unittest.TestCase):
    executable: Path

    @classmethod
    def setUpClass(cls) -> None:
        if not sys.platform.startswith("linux"):
            raise unittest.SkipTest("the runs are isolated on Linux only")
        executable = os.environ.get("FS_UAE", "")
        if not executable or not Path(executable).is_file():
            raise unittest.SkipTest("FS_UAE is not the path to a built fs-uae")
        cls.executable = Path(executable).resolve()

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="fs-uae-directories-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.data_dir = self.home / ".local" / "share" / "FS-UAE"

    def write(self, path: Path, text: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def isolated_env(self, env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        run_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "SDL_VIDEODRIVER": "offscreen",
            "SDL_AUDIODRIVER": "dummy",
        }
        run_env.update(env or {})
        return run_env

    def run_fs_uae(
        self,
        *args: str,
        env: Optional[Dict[str, str]] = None,
        executable: Optional[Path] = None,
        until: str = LAST_LINE,
    ) -> Run:
        """Runs fs-uae with --stdout (its log on stdout) until it logs a line starting with until
        (by default when it has logged its directories), or until it exits."""
        run_env = self.isolated_env(env)
        stderr_path = self.root / "stderr.txt"
        with stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                [str(executable or self.executable), "--stdout", *args],
                stdout=subprocess.PIPE,
                stderr=stderr,
                stdin=subprocess.DEVNULL,
                env=run_env,
                cwd=self.root,
                text=True,
                errors="replace",
            )
            lines: queue.Queue[Optional[str]] = queue.Queue()
            reader = threading.Thread(target=read_lines, args=(process.stdout, lines))
            reader.start()
            output: List[str] = []
            exited = False
            deadline = time.monotonic() + TIMEOUT
            while True:
                try:
                    line = lines.get(timeout=max(0.0, deadline - time.monotonic()))
                except queue.Empty:
                    break
                if line is None:
                    exited = True
                    break
                output.append(line)
                if line.startswith(until):
                    break
            returncode: Optional[int] = None
            if exited:
                try:
                    returncode = process.wait(TIMEOUT)
                except subprocess.TimeoutExpired:
                    pass
            if returncode is None:
                process.kill()
                process.wait()
            reader.join()
            assert process.stdout is not None
            process.stdout.close()
        return Run(returncode, "".join(output), stderr_path.read_text(errors="replace"))

    def assertLoggedDirs(self, run: Run) -> None:
        self.assertIn("settings_file", run.dirs, f"no directories logged:\n{run.stdout[-3000:]}")

    def assertFilesUnder(self, folder: Path, names: List[str]) -> None:
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(names))


class PerUserTest(LookupTestCase):
    def test_new_system_writes_paths_ini_in_the_data_dir(self) -> None:
        run = self.run_fs_uae()

        self.assertLoggedDirs(run)
        paths_ini = self.data_dir / "Paths.ini"
        self.assertEqual(
            (run.lookup, run.paths_ini_status, run.paths_ini),
            ("data_dir", "written", str(paths_ini)),
        )
        self.assertIn("base_dir = .", paths_ini.read_text())
        self.assertEqual(run.dirs["base_dir"], str(self.data_dir))
        self.assertEqual(run.dirs["roms_dir"], str(self.data_dir / "ROMs"))
        self.assertEqual(run.dirs["cache_dir"], str(self.data_dir / "Cache"))
        for name in STARTUP_DIRS:
            self.assertTrue((self.data_dir / name).is_dir(), name)
        self.assertFalse((self.home / "FS-UAE").exists())
        self.assertFalse((self.home / "Documents").exists())

    def test_legacy_base_dir_in_home_is_kept(self) -> None:
        legacy = self.home / "FS-UAE"
        (legacy / "Kickstarts").mkdir(parents=True)
        (legacy / "Hard Drives").mkdir()

        run = self.run_fs_uae()

        self.assertLoggedDirs(run)
        self.assertEqual((run.lookup, run.paths_ini_status), ("data_dir", "written"))
        self.assertIn(f"base_dir = {legacy}", (self.data_dir / "Paths.ini").read_text())
        self.assertEqual(run.dirs["base_dir"], str(legacy))
        self.assertEqual(run.used["Kickstarts"], str(legacy / "Kickstarts"))
        self.assertEqual(run.used["Hard Drives"], str(legacy / "Hard Drives"))
        self.assertFalse((legacy / "ROMs").exists())
        self.assertFalse((legacy / "Hard drives").exists())

    def test_per_directory_override_files_are_not_read(self) -> None:
        elsewhere = self.root / "Elsewhere"
        elsewhere.mkdir()
        self.write(self.home / ".config" / "fs-uae" / "kickstarts-dir", f"{elsewhere}\n")

        run = self.run_fs_uae()

        self.assertLoggedDirs(run)
        self.assertEqual(run.used["Kickstarts"], str(self.data_dir / "ROMs"))

    def test_dir_options_override_paths_ini_and_base_is_the_resolved_base_dir(self) -> None:
        self.write(self.data_dir / "Paths.ini", "[paths]\nbase_dir = Base\n")
        hard_drives = self.root / "My Hard Drives"

        run = self.run_fs_uae("--kickstarts_dir=$BASE/My ROMs", f"--hard_drives_dir={hard_drives}")

        self.assertLoggedDirs(run)
        self.assertEqual((run.lookup, run.paths_ini_status), ("data_dir", "read"))
        self.assertEqual(run.used["Kickstarts"], str(self.data_dir / "Base" / "My ROMs"))
        self.assertEqual(run.used["Hard Drives"], str(hard_drives))
        self.assertEqual(run.used["Floppies"], str(self.data_dir / "Base" / "Floppies"))


class LogsTest(LookupTestCase):
    """The log file, which FS-UAE 3 opens after the plugins are initialised: these runs go on
    until the emulation starts."""

    def test_a_new_system_logs_to_logs_in_the_base_dir(self) -> None:
        run = self.run_fs_uae(until=FLOPPY_SOUNDS_LINE)

        self.assertLoggedDirs(run)
        self.assertEqual(run.dirs["logs_dir"], str(self.data_dir / "Logs"))
        self.assertTrue((self.data_dir / "Logs" / "FS-UAE-3.log.txt").is_file())

    def test_a_legacy_base_dir_keeps_its_cache_logs(self) -> None:
        legacy = self.home / "FS-UAE"
        (legacy / "Cache" / "Logs").mkdir(parents=True)

        run = self.run_fs_uae(until=FLOPPY_SOUNDS_LINE)

        self.assertLoggedDirs(run)
        self.assertIn("logs_dir = Cache/Logs", (self.data_dir / "Paths.ini").read_text())
        self.assertTrue((legacy / "Cache" / "Logs" / "FS-UAE-3.log.txt").is_file())
        self.assertFalse((legacy / "Logs").exists())

    def test_the_logs_dir_option_overrides_paths_ini(self) -> None:
        logs = self.root / "My Logs"

        run = self.run_fs_uae(f"--logs_dir={logs}", until=FLOPPY_SOUNDS_LINE)

        self.assertLoggedDirs(run)
        self.assertTrue((logs / "FS-UAE-3.log.txt").is_file())
        self.assertFalse((self.data_dir / "Logs").exists())


class ChosenTest(LookupTestCase):
    def test_base_dir_option_over_fs_uae_base_dir(self) -> None:
        a = self.root / "A"
        b = self.root / "B"
        self.write(a / "Paths.ini", "[paths]\nbase_dir = .\nroms_dir = A ROMs\n")
        self.write(b / "Paths.ini", "[paths]\nbase_dir = .\nroms_dir = B ROMs\n")
        self.write(self.data_dir / "Paths.ini", "[paths]\nbase_dir = .\nroms_dir = Data ROMs\n")

        run = self.run_fs_uae(f"--base-dir={b}", env={"FS_UAE_BASE_DIR": str(a)})

        self.assertLoggedDirs(run)
        self.assertEqual(
            (run.lookup, run.paths_ini_status, run.paths_ini),
            ("chosen", "read", str(b / "Paths.ini")),
        )
        self.assertEqual(run.dirs["roms_dir"], str(b / "B ROMs"))
        self.assertEqual(run.used["Kickstarts"], str(b / "B ROMs"))

    def test_fs_uae_base_dir_is_detected_in_memory(self) -> None:
        a = self.root / "A"
        (a / "Kickstarts").mkdir(parents=True)

        run = self.run_fs_uae(env={"FS_UAE_BASE_DIR": str(a)})

        self.assertLoggedDirs(run)
        self.assertEqual(
            (run.lookup, run.paths_ini_status, run.paths_ini),
            ("chosen", "detected", str(a / "Paths.ini")),
        )
        self.assertFalse((a / "Paths.ini").exists())
        self.assertEqual(run.used["Kickstarts"], str(a / "Kickstarts"))
        self.assertFalse(self.data_dir.exists())


class PortableTest(LookupTestCase):
    def test_portable_ini_above_the_executable(self) -> None:
        portable = self.root / "Portable"
        self.write(portable / "Portable.ini", "")
        executable = portable / "Linux" / "x86-64" / "fs-uae"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)

        run = self.run_fs_uae(executable=executable)

        self.assertLoggedDirs(run)
        self.assertEqual(
            (run.lookup, run.paths_ini_status, run.paths_ini),
            ("portable", "written", str(portable / "Paths.ini")),
        )
        self.assertEqual(run.dirs["roms_dir"], str(portable / "ROMs"))
        self.assertTrue((portable / "ROMs").is_dir())
        self.assertFalse(self.data_dir.exists())

    def test_portable_ini_next_to_the_dist_layout(self) -> None:
        """The dist's layout: Portable.ini next to the proxy, which starts
        Libs/<triplet>/fs-uae-3 (with that path as argv[0])."""
        portable = self.root / "Portable"
        self.write(portable / "Portable.ini", "")
        executable = portable / "Libs" / "x86_64-linux-gnu" / "fs-uae-3"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)

        run = self.run_fs_uae(executable=executable)

        self.assertLoggedDirs(run)
        self.assertEqual(
            (run.lookup, run.paths_ini_status, run.paths_ini),
            ("portable", "written", str(portable / "Paths.ini")),
        )
        self.assertEqual(run.dirs["base_dir"], str(portable))


class DataFolderTest(LookupTestCase):
    def test_a_new_system_gets_no_data_folder(self) -> None:
        run = self.run_fs_uae()

        self.assertLoggedDirs(run)
        self.assertFalse((self.data_dir / "Data").exists())

    def test_shaders_keyboards_and_floppy_sounds_from_paths_ini(self) -> None:
        run = self.run_fs_uae(until=FLOPPY_SOUNDS_LINE)

        self.assertEqual(run.used["Shaders"], str(self.data_dir / "Shaders"))
        self.assertEqual(run.used["Keyboards"], str(self.data_dir / "Keyboards"))
        self.assertEqual(run.used["Floppy Sounds"], str(self.data_dir / "Floppy sounds"))
        self.assertFalse((self.data_dir / "Data").exists())

    def test_a_legacy_layout_keeps_its_shaders_keyboards_and_floppy_sounds(self) -> None:
        legacy = self.home / "FS-UAE"
        for name in ["Kickstarts", "Data/Shaders", "Data/Devs/Keyboards", "Floppy Sounds"]:
            (legacy / name).mkdir(parents=True)

        run = self.run_fs_uae(until=FLOPPY_SOUNDS_LINE)

        self.assertEqual(run.used["Shaders"], str(legacy / "Data" / "Shaders"))
        self.assertEqual(run.used["Keyboards"], str(legacy / "Data" / "Devs" / "Keyboards"))
        self.assertEqual(run.used["Floppy Sounds"], str(legacy / "Floppy Sounds"))

    def test_dir_options_override_shaders_keyboards_and_floppy_sounds(self) -> None:
        run = self.run_fs_uae(
            "--shaders_dir=$BASE/S",
            "--keyboards_dir=$BASE/K",
            "--floppy_sounds_dir=$BASE/F",
            until=FLOPPY_SOUNDS_LINE,
        )

        self.assertEqual(run.used["Shaders"], str(self.data_dir / "S"))
        self.assertEqual(run.used["Keyboards"], str(self.data_dir / "K"))
        self.assertEqual(run.used["Floppy Sounds"], str(self.data_dir / "F"))


class PluginsTest(LookupTestCase):
    def plugin_folders(self, run: Run) -> List[str]:
        prefix = "[PLUGINS] Loading plugins from "
        return [line[len(prefix) :] for line in run.stdout.splitlines() if line.startswith(prefix)]

    def test_plugins_dir_then_system_and_plugins_under_the_base_dir(self) -> None:
        self.write(self.data_dir / "Paths.ini", "[paths]\nbase_dir = .\nplugins_dir = Elsewhere\n")

        run = self.run_fs_uae(until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run),
            [
                str(self.data_dir / "Elsewhere"),
                str(self.data_dir / "System"),
                str(self.data_dir / "Plugins"),
            ],
        )

    def test_a_legacy_system_folder_is_scanned_once(self) -> None:
        legacy = self.home / "FS-UAE"
        (legacy / "Kickstarts").mkdir(parents=True)
        self.write(
            legacy / "System" / "Test" / "Plugin.ini", "[plugin]\nname = Test\nversion = 1.0\n"
        )

        run = self.run_fs_uae(until=PLUGINS_LINE)

        self.assertEqual(run.dirs["plugins_dir"], str(legacy / "System"))
        self.assertEqual(
            self.plugin_folders(run), [str(legacy / "System"), str(legacy / "Plugins")]
        )

    def install(self, plugins: bool = True) -> Path:
        """The dist's layout in Install: Libs/<triplet>/fs-uae-3 (and Plugins/)."""
        install = self.root / "Install"
        executable = install / "Libs" / "x86_64-linux-gnu" / "fs-uae-3"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)
        if plugins:
            self.write(
                install / "Plugins" / "CAPSImg" / "Plugin.ini",
                "[plugin]\nname = CAPSImg\nversion = 5.1\n",
            )
        return executable

    def test_plugins_in_the_install_folder_after_the_base_dir(self) -> None:
        executable = self.install()

        run = self.run_fs_uae(executable=executable, until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run),
            [
                str(self.data_dir / "Plugins"),
                str(self.data_dir / "System"),
                str(self.root / "Install" / "Plugins"),
            ],
        )

    def test_no_plugins_folder_in_the_install_folder(self) -> None:
        executable = self.install(plugins=False)

        run = self.run_fs_uae(executable=executable, until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run),
            [str(self.data_dir / "Plugins"), str(self.data_dir / "System")],
        )

    def test_a_portable_install_folder_is_scanned_once(self) -> None:
        executable = self.install()
        self.write(self.root / "Install" / "Portable.ini", "")

        run = self.run_fs_uae(executable=executable, until=PLUGINS_LINE)

        install = self.root / "Install"
        self.assertEqual(
            self.plugin_folders(run), [str(install / "Plugins"), str(install / "System")]
        )

    def test_the_folder_of_an_fs_uae_plugin_is_not_a_plugin_folder(self) -> None:
        """FS-UAE 3 is no longer a FS-UAE Launcher plugin: with a Plugin.ini two folders up (the
        old FS-UAE/<OS>/<arch> layout), the plugins next to its plugin folder are not loaded."""
        old = self.root / "Old"
        self.write(old / "FS-UAE" / "Plugin.ini", "[plugin]\nname = FS-UAE\nversion = 3.2.35\n")
        self.write(old / "CAPSImg" / "Plugin.ini", "[plugin]\nname = CAPSImg\nversion = 5.1\n")
        executable = old / "FS-UAE" / "Linux" / "x86-64" / "fs-uae"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)

        # Until the emulation starts, well after the plugins.
        run = self.run_fs_uae(executable=executable, until=FLOPPY_SOUNDS_LINE)

        self.assertIn(FLOPPY_SOUNDS_LINE, run.stdout)
        self.assertEqual(
            self.plugin_folders(run),
            [str(self.data_dir / "Plugins"), str(self.data_dir / "System")],
        )
        self.assertNotIn(str(old / "CAPSImg"), run.stdout)


class DeviceHelperTest(LookupTestCase):
    def run_device_helper(self, *args: str) -> "subprocess.CompletedProcess[str]":
        helper = self.executable.parent / "fs-uae-device-helper"
        if not helper.is_file():
            self.skipTest("no fs-uae-device-helper next to fs-uae")
        return subprocess.run(
            [str(helper), *args],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            env=self.isolated_env(),
            cwd=self.root,
            text=True,
            errors="replace",
            timeout=TIMEOUT,
        )

    def test_help_finds_no_directories(self) -> None:
        result = self.run_device_helper("--help")

        self.assertIn("Usage:", result.stdout)
        self.assertFalse(self.data_dir.exists())
        self.assertFalse((self.home / "FS-UAE").exists())

    def files_under_home(self) -> List[Path]:
        """The files and folders in the home directory, but for libfsemu's early log
        (~/.local/share/fs-uae/fs-uae.log), which every FS-UAE 3 program writes, and the
        folders it is in."""
        early_log_dir = self.home / ".local" / "share" / "fs-uae"
        return sorted(
            path
            for path in self.home.rglob("*")
            if path != early_log_dir
            and early_log_dir not in path.parents
            and path not in early_log_dir.parents
        )

    def test_list_finds_keyboards_in_a_legacy_layout_and_writes_nothing(self) -> None:
        legacy = self.home / "FS-UAE"
        (legacy / "Kickstarts").mkdir(parents=True)
        self.write(
            legacy / "Data" / "Devs" / "Keyboards" / "My Keyboard.ini",
            "[device]\ntype = keyboard\nattached = 1\n",
        )
        before = self.files_under_home()

        result = self.run_device_helper("--list")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("K: My Keyboard\n", result.stdout)
        # Detection runs in memory: no Paths.ini, and no startup directories.
        self.assertEqual(self.files_under_home(), before)

    def test_list_finds_keyboards_in_keyboards_dir(self) -> None:
        self.write(
            self.data_dir / "Paths.ini", "[paths]\nbase_dir = .\nkeyboards_dir = My Keyboards\n"
        )
        self.write(
            self.data_dir / "My Keyboards" / "My Keyboard.ini",
            "[device]\ntype = keyboard\nattached = 1\n",
        )
        before = self.files_under_home()

        result = self.run_device_helper("--list")

        self.assertIn("K: My Keyboard\n", result.stdout)
        self.assertEqual(self.files_under_home(), before)

    def test_list_on_a_new_system_writes_and_creates_nothing(self) -> None:
        result = self.run_device_helper("--list")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("# End\n", result.stdout)
        self.assertEqual(self.files_under_home(), [])

    def test_list_with_an_invalid_paths_ini_warns_and_lists_without_custom_keyboards(
        self,
    ) -> None:
        text = "[paths]\nbase_dir = .\nnot a key and value\n"
        paths_ini = self.write(self.data_dir / "Paths.ini", text)

        result = self.run_device_helper("--list")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("# End\n", result.stdout)
        self.assertIn(f"{paths_ini}, line 3", result.stderr)
        self.assertEqual(paths_ini.read_text(), text)
        self.assertEqual(self.files_under_home(), [self.data_dir, paths_ini])


class ErrorTest(LookupTestCase):
    def early_log(self) -> str:
        return (self.home / ".local" / "share" / "fs-uae" / "fs-uae.log").read_text()

    def test_invalid_paths_ini_exits_with_the_error(self) -> None:
        text = "[paths]\nbase_dir = .\nnot a key and value\n"
        paths_ini = self.write(self.data_dir / "Paths.ini", text)

        run = self.run_fs_uae()

        self.assertEqual(run.returncode, 1, run.stdout[-3000:])
        self.assertIn("Paths.ini is not valid", run.stderr)
        self.assertIn(f"{paths_ini}, line 3: ", run.stderr)
        self.assertIn(f"{paths_ini}, line 3: ", self.early_log())
        self.assertEqual(paths_ini.read_text(), text)
        self.assertFilesUnder(self.data_dir, ["Paths.ini"])

    def test_a_startup_dir_that_cannot_be_created_exits_naming_it_and_paths_ini(self) -> None:
        paths_ini = self.write(self.data_dir / "Paths.ini", "[paths]\nbase_dir = .\n")
        self.write(self.data_dir / "Floppies", "a file in the way")

        run = self.run_fs_uae()

        self.assertEqual(run.returncode, 1, run.stdout[-3000:])
        self.assertIn(str(self.data_dir / "Floppies"), run.stderr)
        self.assertIn(str(paths_ini), run.stderr)
        self.assertIn(str(self.data_dir / "Floppies"), self.early_log())

    def test_a_known_dir_that_cannot_be_created_exits_naming_it_and_paths_ini(self) -> None:
        # Created when first used, not at start; never replaced by the base directory.
        for key in ("save_states_dir", "controllers_dir", "themes_dir", "cache_dir"):
            with self.subTest(key=key):
                paths_ini = self.write(
                    self.data_dir / "Paths.ini", f"[paths]\nbase_dir = .\n{key} = Blocker/Dir\n"
                )
                self.write(self.data_dir / "Blocker", "a file in the way")

                run = self.run_fs_uae(until=FLOPPY_SOUNDS_LINE)

                self.assertEqual(run.returncode, 1, run.stdout[-3000:])
                self.assertIn(str(self.data_dir / "Blocker" / "Dir"), run.stderr)
                self.assertIn(str(paths_ini), run.stderr)


if __name__ == "__main__":
    unittest.main()
