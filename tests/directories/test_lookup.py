"""FS-UAE's own directory lookup: runs the built fs-uae headless and checks the base directory and
the directories it logs, and the folders it creates.

Each run is in a temporary tree of its own, with HOME, XDG_CONFIG_HOME and XDG_DATA_HOME inside
it, and is stopped as soon as the directories it checks are logged. The base directory is the
first of: the base_dir option, FS_UAE_BASE_DIR, the portable directory, the folder named in the
base-dir file, ~/FS-UAE when it exists, and Documents/FS-UAE. Also checked: the *_dir options and
their files next to base-dir, $BASE, the log file, the plugin folders, Kickstarts in Kickstarts and
ROMs, and fs-uae-device-helper (found next to fs-uae).

Linux only. Skipped without FS_UAE, the path to the built fs-uae (make check sets it). Run with:

  FS_UAE=<build>/fs-uae python3 -m unittest discover -s tests/directories -v
"""

from __future__ import annotations

import os
import platform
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
# Logged as the emulation starts, after the log file is opened and the Kickstarts are scanned.
EMULATION_LINE = "fs_uae_set_uae_paths"
BASE_DIR_LINE = '- using base ($BASE / $FSUAE) directory "'
# Created at start in a new base directory.
STARTUP_DIRS = [
    "Kickstarts",
    "Configurations",
    "Floppies",
    "Hard Drives",
    "CD-ROMs",
    "Data",
]
# The plugin folders' Libs/<triplet> and <OS>/<arch> for this host.
TRIPLET = {"x86_64": "x86_64-linux-gnu", "aarch64": "aarch64-linux-gnu"}.get(platform.machine(), "")
OS_ARCH = ("Linux", {"x86_64": "x86-64", "aarch64": "ARM64"}.get(platform.machine(), ""))
# Logged when the plugin that was looked up is not a library (the tests' plugins are not).
DLOPEN_LINE = "DLOPEN: Failed to open "
USER_DIRS_WITH_DOCUMENTS = 'XDG_DOCUMENTS_DIR="$HOME/Documents"\n'


class Run:
    def __init__(self, returncode: Optional[int], stdout: str, stderr: str) -> None:
        # None when FS-UAE was still running and stopped.
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.base_dir = ""
        # The "- using "<name>" directory "<path>"" lines.
        self.used: Dict[str, str] = {}
        for line in stdout.splitlines():
            if line.startswith(BASE_DIR_LINE):
                self.base_dir = line[len(BASE_DIR_LINE) :].rstrip('"')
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
        self.home_base_dir = self.home / "FS-UAE"
        self.documents_base_dir = self.home / "Documents" / "FS-UAE"
        # FS-UAE 5's data directory, which FS-UAE 3 does not use.
        self.fs_uae_5_data_dir = self.home / ".local" / "share" / "FS-UAE"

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

    def assertBaseDir(self, run: Run, path: Path) -> None:
        self.assertEqual(run.base_dir, str(path), f"base directory:\n{run.stdout[-3000:]}")

    def user_dirs(self, text: str) -> None:
        self.write(self.home / ".config" / "user-dirs.dirs", text)


class BaseDirTest(LookupTestCase):
    def test_a_new_system_creates_fs_uae_in_documents(self) -> None:
        self.user_dirs(USER_DIRS_WITH_DOCUMENTS)

        run = self.run_fs_uae()

        self.assertBaseDir(run, self.documents_base_dir)
        for name in STARTUP_DIRS:
            self.assertTrue((self.documents_base_dir / name).is_dir(), name)
        self.assertFalse((self.documents_base_dir / "ROMs").exists())
        self.assertFalse(self.home_base_dir.exists())

    def test_without_a_documents_dir_fs_uae_in_home(self) -> None:
        run = self.run_fs_uae()

        self.assertBaseDir(run, self.home_base_dir)
        self.assertTrue((self.home_base_dir / "Kickstarts").is_dir())

    def test_fs_uae_in_home_before_documents(self) -> None:
        self.user_dirs(USER_DIRS_WITH_DOCUMENTS)
        self.home_base_dir.mkdir()

        run = self.run_fs_uae()

        self.assertBaseDir(run, self.home_base_dir)
        self.assertFalse(self.documents_base_dir.exists())

    def test_the_base_dir_file_before_fs_uae_in_home(self) -> None:
        self.home_base_dir.mkdir()
        chosen = self.root / "Chosen"
        self.write(self.home / ".config" / "fs-uae" / "base-dir", f"{chosen}\n")

        run = self.run_fs_uae()

        self.assertBaseDir(run, chosen)
        self.assertTrue((chosen / "Kickstarts").is_dir())

    def test_fs_uae_5_data_dir_and_paths_ini_are_not_used(self) -> None:
        self.home_base_dir.mkdir()
        elsewhere = self.root / "Elsewhere"
        text = f"[paths]\nbase_dir = {elsewhere}\nroms_dir = ROMs\n"
        paths_ini = self.write(self.fs_uae_5_data_dir / "Paths.ini", text)

        run = self.run_fs_uae()

        self.assertBaseDir(run, self.home_base_dir)
        self.assertEqual(run.used["Kickstarts"], str(self.home_base_dir / "Kickstarts"))
        self.assertEqual(paths_ini.read_text(), text)
        self.assertEqual(list(self.fs_uae_5_data_dir.iterdir()), [paths_ini])
        self.assertFalse(elsewhere.exists())
        self.assertFalse((self.home_base_dir / "Paths.ini").exists())

    def test_dir_files_next_to_base_dir(self) -> None:
        self.home_base_dir.mkdir()
        elsewhere = self.root / "Elsewhere"
        self.write(self.home / ".config" / "fs-uae" / "kickstarts-dir", f"{elsewhere}\n")

        run = self.run_fs_uae()

        self.assertEqual(run.used["Kickstarts"], str(elsewhere))
        self.assertTrue(elsewhere.is_dir())

    def test_dir_options_and_base(self) -> None:
        self.home_base_dir.mkdir()
        hard_drives = self.root / "My Hard Drives"

        run = self.run_fs_uae("--kickstarts_dir=$BASE/My ROMs", f"--hard_drives_dir={hard_drives}")

        self.assertEqual(run.used["Kickstarts"], str(self.home_base_dir / "My ROMs"))
        self.assertEqual(run.used["Hard Drives"], str(hard_drives))
        self.assertEqual(run.used["Floppies"], str(self.home_base_dir / "Floppies"))


class ChosenTest(LookupTestCase):
    def test_base_dir_option_over_fs_uae_base_dir(self) -> None:
        a = self.root / "A"
        b = self.root / "B"

        run = self.run_fs_uae(f"--base-dir={b}", env={"FS_UAE_BASE_DIR": str(a)})

        self.assertBaseDir(run, b)
        self.assertTrue((b / "Kickstarts").is_dir())
        self.assertFalse(a.exists())

    def test_fs_uae_base_dir_over_portable_and_fs_uae_in_home(self) -> None:
        self.home_base_dir.mkdir()
        portable = self.root / "Portable"
        self.write(portable / "Portable.ini", "")
        executable = portable / "Libs" / "x86_64-linux-gnu" / "fs-uae-3"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)
        a = self.root / "A"

        run = self.run_fs_uae(executable=executable, env={"FS_UAE_BASE_DIR": str(a)})

        self.assertBaseDir(run, a)
        self.assertEqual(run.used["Kickstarts"], str(a / "Kickstarts"))


class PortableTest(LookupTestCase):
    def test_portable_ini_above_the_executable(self) -> None:
        portable = self.root / "Portable"
        self.write(portable / "Portable.ini", "")
        executable = portable / "Linux" / "x86-64" / "fs-uae"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)

        run = self.run_fs_uae(executable=executable)

        self.assertBaseDir(run, portable)
        self.assertTrue((portable / "Kickstarts").is_dir())
        self.assertFalse(self.home_base_dir.exists())

    def test_portable_ini_next_to_the_dist_layout(self) -> None:
        """The dist's layout: Portable.ini next to the proxy, which starts
        Libs/<triplet>/fs-uae-3 (with that path as argv[0])."""
        portable = self.root / "Portable"
        self.write(portable / "Portable.ini", "")
        executable = portable / "Libs" / "x86_64-linux-gnu" / "fs-uae-3"
        executable.parent.mkdir(parents=True)
        executable.symlink_to(self.executable)
        self.home_base_dir.mkdir()
        self.write(self.home / ".config" / "fs-uae" / "base-dir", f"{self.root / 'Chosen'}\n")

        run = self.run_fs_uae(executable=executable)

        self.assertBaseDir(run, portable)
        self.assertFalse((portable / "Paths.ini").exists())


class LogsTest(LookupTestCase):
    """The log file, which FS-UAE 3 opens after the plugins are initialised: these runs go on
    until the emulation starts."""

    def test_the_log_file_is_in_cache_logs(self) -> None:
        self.home_base_dir.mkdir()

        run = self.run_fs_uae(until=EMULATION_LINE)

        self.assertEqual(run.used["Logs"], str(self.home_base_dir / "Cache" / "Logs"))
        self.assertTrue((self.home_base_dir / "Cache" / "Logs" / "FS-UAE-3.log.txt").is_file())
        self.assertFalse((self.home_base_dir / "Logs").exists())

    def test_the_logs_dir_option(self) -> None:
        self.home_base_dir.mkdir()
        logs = self.root / "My Logs"

        self.run_fs_uae(f"--logs_dir={logs}", until=EMULATION_LINE)

        self.assertTrue((logs / "FS-UAE-3.log.txt").is_file())
        self.assertFalse((self.home_base_dir / "Cache" / "Logs").exists())


class RomsTest(LookupTestCase):
    """Kickstarts in the Kickstarts directory, then in ROMs in the base directory."""

    def scanned(self, run: Run) -> List[str]:
        """The folders scanned for ROMs and the files found, in order."""
        result = []
        for line in run.stdout.splitlines():
            if line.startswith("fs_uae_load_rom_files "):
                result.append(line[len("fs_uae_load_rom_files ") :])
            elif line.startswith('found file "'):
                result.append(line[len('found file "') :].rstrip('"'))
        return result

    def kickstart_file(self, run: Run) -> str:
        prefix = 'set option "kickstart_rom_file" to "'
        for line in run.stdout.splitlines():
            if line.startswith(prefix):
                return line[len(prefix) :].partition('"')[0]
        self.fail(f"no kickstart_rom_file:\n{run.stdout[-3000:]}")

    def test_a_rom_in_kickstarts_and_one_in_roms(self) -> None:
        kickstarts = self.home_base_dir / "Kickstarts"
        roms = self.home_base_dir / "ROMs"
        self.write(kickstarts / "a.rom", "a")
        self.write(roms / "b.rom", "b")

        run = self.run_fs_uae("--kickstart_file=b.rom", until=EMULATION_LINE)

        self.assertEqual(run.used["ROMs"], str(roms))
        self.assertEqual(self.scanned(run)[:4], [str(kickstarts), "a.rom", str(roms), "b.rom"])
        self.assertEqual(self.kickstart_file(run), str(roms / "b.rom"))

    def test_kickstarts_before_roms(self) -> None:
        kickstarts = self.home_base_dir / "Kickstarts"
        self.write(kickstarts / "a.rom", "a")
        self.write(self.home_base_dir / "ROMs" / "a.rom", "a")

        run = self.run_fs_uae("--kickstart_file=a.rom", until=EMULATION_LINE)

        self.assertEqual(self.kickstart_file(run), str(kickstarts / "a.rom"))

    def test_roms_after_the_kickstarts_dir_option(self) -> None:
        elsewhere = self.root / "Elsewhere"
        roms = self.home_base_dir / "ROMs"
        self.write(elsewhere / "a.rom", "a")
        self.write(roms / "b.rom", "b")

        run = self.run_fs_uae(f"--kickstarts_dir={elsewhere}", until=EMULATION_LINE)

        self.assertEqual(self.scanned(run)[:4], [str(elsewhere), "a.rom", str(roms), "b.rom"])

    def test_roms_is_not_created(self) -> None:
        kickstarts = self.home_base_dir / "Kickstarts"
        self.write(kickstarts / "a.rom", "a")

        run = self.run_fs_uae(until=EMULATION_LINE)

        self.assertIn(EMULATION_LINE, run.stdout)
        self.assertNotIn("ROMs", run.used)
        self.assertEqual(self.scanned(run)[:2], [str(kickstarts), "a.rom"])
        self.assertNotIn(str(self.home_base_dir / "ROMs"), self.scanned(run))
        self.assertFalse((self.home_base_dir / "ROMs").exists())


class PluginsTest(LookupTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.home_base_dir.mkdir()

    def plugin_folders(self, run: Run) -> List[str]:
        prefix = "[PLUGINS] Loading plugins from "
        return [line[len(prefix) :] for line in run.stdout.splitlines() if line.startswith(prefix)]

    def test_system_then_plugins_under_the_base_dir(self) -> None:
        run = self.run_fs_uae(until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run),
            [str(self.home_base_dir / "System"), str(self.home_base_dir / "Plugins")],
        )

    def test_plugins_dir_instead_of_plugins(self) -> None:
        elsewhere = self.root / "Elsewhere"

        run = self.run_fs_uae(f"--plugins_dir={elsewhere}", until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run), [str(self.home_base_dir / "System"), str(elsewhere)]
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
                str(self.home_base_dir / "System"),
                str(self.home_base_dir / "Plugins"),
                str(self.root / "Install" / "Plugins"),
            ],
        )

    def test_no_plugins_folder_in_the_install_folder(self) -> None:
        executable = self.install(plugins=False)

        run = self.run_fs_uae(executable=executable, until=PLUGINS_LINE)

        self.assertEqual(
            self.plugin_folders(run),
            [str(self.home_base_dir / "System"), str(self.home_base_dir / "Plugins")],
        )

    def test_a_portable_install_folder_is_scanned_once(self) -> None:
        executable = self.install()
        self.write(self.root / "Install" / "Portable.ini", "")

        run = self.run_fs_uae(executable=executable, until=PLUGINS_LINE)

        install = self.root / "Install"
        self.assertEqual(
            self.plugin_folders(run), [str(install / "System"), str(install / "Plugins")]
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
        run = self.run_fs_uae(executable=executable, until=EMULATION_LINE)

        self.assertIn(EMULATION_LINE, run.stdout)
        self.assertEqual(
            self.plugin_folders(run),
            [str(self.home_base_dir / "System"), str(self.home_base_dir / "Plugins")],
        )
        self.assertNotIn(str(old / "CAPSImg"), run.stdout)


class PluginLookupTest(LookupTestCase):
    """Where CAPSImg's library is found in a plugin folder, looked up as an IPF image is inserted:
    in Libs/<triplet>, FS-UAE 5's layout, then in <OS>/<arch>, then in the folder itself."""

    def setUp(self) -> None:
        super().setUp()
        if not TRIPLET:
            self.skipTest(f"no triplet for {platform.machine()}")
        self.plugin = self.home_base_dir / "Plugins" / "CAPSImg"
        self.write(self.plugin / "Plugin.ini", "[plugin]\nname = CAPSImg\nversion = 5.1\n")
        self.ipf = self.write(self.root / "Disk.ipf", "CAPS" + "\0" * 60)

    def found(self, run: Run) -> str:
        for line in run.stdout.splitlines():
            if line.startswith(DLOPEN_LINE):
                return line[len(DLOPEN_LINE) :]
        self.fail(f"capsimg was not looked up:\n{run.stdout[-3000:]}")

    def run_with_ipf(self) -> Run:
        return self.run_fs_uae(f"--floppy_drive_0={self.ipf}", until=DLOPEN_LINE)

    def test_libs_triplet(self) -> None:
        library = self.write(self.plugin / "Libs" / TRIPLET / "capsimg.so", "")

        self.assertEqual(self.found(self.run_with_ipf()), str(library))

    def test_libs_triplet_before_os_arch(self) -> None:
        library = self.write(self.plugin / "Libs" / TRIPLET / "capsimg.so", "")
        self.write(self.plugin.joinpath(*OS_ARCH) / "capsimg.so", "")

        self.assertEqual(self.found(self.run_with_ipf()), str(library))

    def test_os_arch(self) -> None:
        library = self.write(self.plugin.joinpath(*OS_ARCH) / "capsimg.so", "")

        self.assertEqual(self.found(self.run_with_ipf()), str(library))

    def test_the_plugin_folder_itself(self) -> None:
        library = self.write(self.plugin / "capsimg.so", "")

        self.assertEqual(self.found(self.run_with_ipf()), str(library))

    def test_a_plugin_folder_before_the_next(self) -> None:
        """A plugin in the base directory's System is found before one in Plugins, whatever their
        layouts."""
        system_plugin = self.home_base_dir / "System" / "CAPSImg"
        self.write(system_plugin / "Plugin.ini", "[plugin]\nname = CAPSImg\nversion = 5.0\n")
        library = self.write(system_plugin.joinpath(*OS_ARCH) / "capsimg.so", "")
        self.write(self.plugin / "Libs" / TRIPLET / "capsimg.so", "")

        self.assertEqual(self.found(self.run_with_ipf()), str(library))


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

    def test_list_finds_keyboards_in_data_devs_keyboards(self) -> None:
        self.write(
            self.home_base_dir / "Data" / "Devs" / "Keyboards" / "My Keyboard.ini",
            "[device]\ntype = keyboard\nattached = 1\n",
        )

        result = self.run_device_helper("--list")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("K: My Keyboard\n", result.stdout)
        self.assertFalse(self.fs_uae_5_data_dir.exists())


if __name__ == "__main__":
    unittest.main()
