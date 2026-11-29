"""The shared test cases of the data directory, Paths.ini and directory detection, run against the
C implementation (od-fs/fsuae/fsuae-directories.c).

Compiles directories_driver.c with the implementation, and for each case in cases/ (the format is in
FS-UAE 5's od-fs/Docs/Development/Data directory and Paths.ini.md, "The shared test cases"): builds
the case's tree in a temporary directory, runs the driver with the case's inputs, and compares its
result, the Paths.ini it leaves and the tree with the case's expectations. Also checks the per-user
locations of the platform it runs on, from a made-up environment.

The implementation, this runner, the driver and the cases are canonical in FS-UAE 5's repository,
and copied from there into FS-UAE 3's, at the same paths, by od-fs/tests/directories/copies/sync.py.

Skipped, with the reason, when there is no C compiler ($CC, else cc, gcc or clang). Run with:

  python3 -m unittest discover -s od-fs/tests/directories -v
"""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

TEST_DIR = Path(__file__).resolve().parent
CASES_DIR = TEST_DIR / "cases"
# The implementation under test.
SOURCE_DIR = TEST_DIR.parents[1] / "fsuae"
SOURCES = [SOURCE_DIR / "fsuae-directories.c", TEST_DIR / "directories_driver.c"]

KNOWN_DIRS = [
    "roms_dir",
    "configurations_dir",
    "floppies_dir",
    "hard_drives_dir",
    "cdroms_dir",
    "save_states_dir",
    "controllers_dir",
    "keyboards_dir",
    "themes_dir",
    "shaders_dir",
    "plugins_dir",
    "floppy_sounds_dir",
    "whdload_dir",
    "saves_dir",
    "images_dir",
    "databases_dir",
    "cache_dir",
    "logs_dir",
]
ROOT_PLACEHOLDER = "{root}"

_driver: Path | None = None
_driver_error: str | None = None
_build_dir: tempfile.TemporaryDirectory[str] | None = None


def find_compiler() -> list[str] | None:
    cc = shlex.split(os.environ.get("CC", ""))
    if cc:
        path = shutil.which(cc[0])
        return [path, *cc[1:]] if path else None
    for name in ("cc", "gcc", "clang"):
        path = shutil.which(name)
        if path:
            return [path]
    return None


def get_driver(test: unittest.TestCase) -> Path:
    """The driver, compiled once for all tests; skips the test without a C compiler and fails it
    when the driver does not compile."""
    global _driver, _driver_error, _build_dir
    if _driver is None and _driver_error is None:
        compiler = find_compiler()
        if compiler is None:
            test.skipTest("no C compiler ($CC, cc, gcc or clang)")
        _build_dir = tempfile.TemporaryDirectory(prefix="directories-test-")
        executable = Path(_build_dir.name) / "directories_driver"
        command = [*compiler, "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror"]
        command += [f"-I{SOURCE_DIR}", *map(str, SOURCES), "-o", str(executable)]
        compiled = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        if compiled.returncode == 0:
            _driver = executable
        else:
            _driver_error = compiled.stdout
    if _driver_error is not None:
        test.fail(f"the driver does not compile:\n{_driver_error}")
    assert _driver is not None
    return _driver


def run_driver(driver: Path, args: list[str], env: dict[str, str] | None = None) -> dict[str, str]:
    """Runs the driver and returns its result lines (key=value) as a dict."""
    result = subprocess.run(
        [str(driver), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        env=env,
    )
    if result.returncode != 0:
        raise AssertionError(f"driver failed ({result.returncode}):\n{result.stdout}")
    values = {}
    for line in result.stdout.splitlines():
        key, _, value = line.partition("=")
        values[key] = value
    return values


def build_tree(root: Path, tree: dict[str, Any]) -> None:
    """Folders end with / (and have null); files have their text, or {"hex": ...} for bytes."""
    for name, content in tree.items():
        path = root / name
        if name.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            path.write_bytes(bytes.fromhex(content["hex"]))
        else:
            path.write_bytes(content.replace(ROOT_PLACEHOLDER, str(root)).encode("UTF-8"))


def list_tree(root: Path) -> set[str]:
    """Every folder (with a trailing /) and file under root, relative, with /."""
    paths = set()
    for dir_path, dir_names, file_names in os.walk(root):
        relative = Path(dir_path).relative_to(root)
        for name in dir_names:
            paths.add((relative / name).as_posix() + "/")
        for name in file_names:
            paths.add((relative / name).as_posix())
    return paths


def with_parents(path: str) -> set[str]:
    """A path in the tree and its parent folders, as list_tree() gives them."""
    parts = path.rstrip("/").split("/")
    result = {"/".join(parts[:i]) + "/" for i in range(1, len(parts))}
    result.add(path)
    return result


def parse_paths_ini(data: bytes) -> tuple[bool, dict[str, str]]:
    """Whether the file starts with a comment header, and its [paths] section's keys and values.

    Deliberately simple: the expected files are the ones detection writes, which are valid."""
    text = data.decode("UTF-8")
    lines = text.splitlines()
    has_header = bool(lines) and lines[0].startswith("#")
    values = {}
    section = None
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        key, _, value = line.partition("=")
        if section == "paths":
            values[key.strip()] = value.strip()
    return has_header, values


class Case:
    def __init__(self, path: Path) -> None:
        self.name = path.stem
        data = json.loads(path.read_text(encoding="UTF-8"))
        self.description: str = data["description"]
        self.tree: dict[str, Any] = data.get("tree", {})
        self.inputs: dict[str, Any] = data["inputs"]
        self.expected: dict[str, Any] = data["expected"]
        self.requires: list[str] = data.get("requires", [])


def driver_args(root: Path, inputs: dict[str, Any], hook_file: Path) -> list[str]:
    def path(value: str) -> str:
        return str(root / value)

    args = ["--timestamp", inputs["timestamp"]]
    if inputs.get("exe_dir") is not None:
        args += ["--exe-dir", path(inputs["exe_dir"])]
    if inputs.get("fs_uae_base_dir") is not None:
        args += ["--env-base-dir", path(inputs["fs_uae_base_dir"])]
    if inputs.get("base_dir_option") is not None:
        args += ["--base-dir-option", path(inputs["base_dir_option"])]
    if not inputs["allow_write"]:
        args += ["--no-write"]
    if inputs["home_dir"] is not None:
        args += ["--home-dir", path(inputs["home_dir"])]
    locations = inputs["user_locations"]
    if locations is not None:
        args += ["--data-dir", path(locations["data_dir"])]
        if locations["documents_dir"] is not None:
            args += ["--documents-dir", path(locations["documents_dir"])]
        for base_dir_file in locations["base_dir_files"]:
            args += ["--base-dir-file", path(base_dir_file)]
    hook = inputs.get("test_hook", {})
    if hook.get("paths_ini_before_publish") is not None:
        hook_file.write_bytes(hook["paths_ini_before_publish"].encode("UTF-8"))
        args += ["--test-paths-ini-before-publish", str(hook_file)]
    if hook.get("no_replace_rename_unsupported"):
        args += ["--test-no-replace-rename-unsupported"]
    if inputs.get("create_startup_dirs"):
        args += ["--create-startup-dirs"]
    for key in inputs.get("create_dirs", []):
        args += ["--create-dir", key]
    return args


class DirectoriesTestCase(unittest.TestCase):
    maxDiff = None

    def run_case(self, case: Case) -> None:
        driver = get_driver(self)
        with tempfile.TemporaryDirectory(prefix="directories-case-") as temp:
            root = Path(temp) / "root"
            root.mkdir()
            for requirement in case.requires:
                self.check_requirement(requirement, root)
            build_tree(root, case.tree)
            paths_ini_before = self.read_files(root)
            tree_before = list_tree(root)
            hook_file = Path(temp) / "paths-ini-before-publish"
            result = run_driver(driver, driver_args(root, case.inputs, hook_file))
            self.check_result(case, root, result, paths_ini_before, tree_before)

    def check_requirement(self, requirement: str, root: Path) -> None:
        if requirement == "case_sensitive_file_system":
            (root / "probe").mkdir()
            sensitive = not (root / "PROBE").exists()
            (root / "probe").rmdir()
            if not sensitive:
                self.skipTest("needs a case-sensitive file system")
        elif requirement == "windows":
            if sys.platform != "win32":
                self.skipTest("needs Windows")
        else:
            self.fail(f"unknown requirement: {requirement}")

    def read_files(self, root: Path) -> dict[str, bytes]:
        return {
            path: (root / path).read_bytes() for path in list_tree(root) if not path.endswith("/")
        }

    def relative(self, root: Path, value: str) -> str:
        """A result path relative to the root, with /, or the path itself when outside it."""
        path = Path(value)
        self.assertTrue(path.is_absolute(), f"not absolute: {value}")
        try:
            return path.relative_to(root).as_posix()
        except ValueError:
            return value

    def check_result(
        self,
        case: Case,
        root: Path,
        result: dict[str, str],
        files_before: dict[str, bytes],
        tree_before: set[str],
    ) -> None:
        expected = case.expected
        error = expected.get("error")
        if error is None:
            self.assertEqual(result["error"], "none", result.get("error_message"))
        else:
            actual_error: dict[str, Any] = {"code": result["error"]}
            if "path" in error:
                actual_error["path"] = self.relative(root, result["error_path"])
            if "line" in error:
                actual_error["line"] = int(result["error_line"])
            self.assertEqual(actual_error, error, result.get("error_message"))
            self.assertTrue(result["error_message"], "an error has a message")

        for key in ("lookup", "paths_ini_status"):
            if key in expected:
                self.assertEqual(result[key], expected[key], key)
        for key in ("paths_ini", "base_dir", "settings_file"):
            if key in expected:
                self.assertEqual(self.relative(root, result[key]), expected[key], key)
        if "directories" in expected:
            directories = {key: self.relative(root, result[key]) for key in KNOWN_DIRS}
            self.assertEqual(directories, expected["directories"])
        for callback, called in expected.get("called", {}).items():
            self.assertEqual(result[f"{callback}_called"], "1" if called else "0", callback)

        create_error = expected.get("create_error")
        if create_error is None:
            self.assertEqual(result.get("create_error", "none"), "none")
        else:
            actual = {
                "code": result["create_error"],
                "path": self.relative(root, result["create_error_path"]),
            }
            self.assertEqual(actual, create_error)

        self.check_paths_ini(case, root, files_before)
        self.check_hook_paths_ini(case, root)
        self.check_tree(case, root, tree_before)

    def check_paths_ini(self, case: Case, root: Path, files_before: dict[str, bytes]) -> None:
        expected = case.expected
        if expected.get("paths_ini_status") == "written":
            path = root / expected["paths_ini"]
            has_header, values = parse_paths_ini(path.read_bytes())
            self.assertTrue(has_header, "a written Paths.ini starts with its comment header")
            expected_values = {
                key: value.replace(ROOT_PLACEHOLDER, str(root))
                for key, value in expected["paths_ini_values"].items()
            }
            self.assertEqual(values, expected_values)
        # Nothing else changes a file that was there.
        files_after = self.read_files(root)
        for name, data in files_before.items():
            self.assertEqual(files_after.get(name), data, f"{name} changed")

    def hook_paths_ini(self, case: Case) -> str | None:
        """Where the test hook creates Paths.ini, relative to the root, or None."""
        if case.inputs.get("test_hook", {}).get("paths_ini_before_publish") is None:
            return None
        expected = case.expected
        path = expected["paths_ini"] if "error" not in expected else expected["error"]["path"]
        assert isinstance(path, str)
        return path

    def check_hook_paths_ini(self, case: Case, root: Path) -> None:
        """A Paths.ini the test hook created (another product's) is left as it was written."""
        path = self.hook_paths_ini(case)
        if path is not None:
            text = case.inputs["test_hook"]["paths_ini_before_publish"]
            self.assertEqual((root / path).read_bytes(), text.encode("UTF-8"), f"{path} changed")

    def check_tree(self, case: Case, root: Path, tree_before: set[str]) -> None:
        """Nothing appears in the tree but a written Paths.ini, one the test hook created and the
        created directories."""
        expected_tree = set(tree_before)
        if case.expected.get("paths_ini_status") == "written":
            expected_tree |= with_parents(case.expected["paths_ini"])
        hook_paths_ini = self.hook_paths_ini(case)
        if hook_paths_ini is not None:
            expected_tree |= with_parents(hook_paths_ini)
        for created in case.expected.get("created", []):
            expected_tree |= with_parents(created.rstrip("/") + "/")
        self.assertEqual(sorted(list_tree(root)), sorted(expected_tree))


def add_case_tests() -> None:
    for path in sorted(CASES_DIR.glob("*.json")):
        case = Case(path)

        def test(self: DirectoriesTestCase, case: Case = case) -> None:
            self.run_case(case)

        test.__doc__ = case.description
        setattr(DirectoriesTestCase, f"test_{case.name}", test)


add_case_tests()


@unittest.skipIf(sys.platform == "win32", "the made-up environment is for POSIX systems")
class UserLocationsTestCase(unittest.TestCase):
    """The per-user locations layer on the platform the test runs on, in a made-up environment."""

    def locations(self, home: Path, extra_env: dict[str, str]) -> dict[str, str]:
        driver = get_driver(self)
        env = {key: value for key, value in os.environ.items() if not key.startswith("XDG_")}
        env["HOME"] = str(home)
        env.update(extra_env)
        return run_driver(driver, ["--print-user-locations"], env)

    def test_default_locations_create_nothing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            result = self.locations(home, {})
            self.assertEqual(result["home_dir"], str(home))
            if sys.platform == "darwin":
                self.assertEqual(
                    result["data_dir"], str(home / "Library/Application Support/FS-UAE")
                )
                self.assertEqual(result["documents_dir"], str(home / "Documents"))
                config = home / "Library/Preferences"
            else:
                self.assertEqual(result["data_dir"], str(home / ".local/share/FS-UAE"))
                # Without user-dirs.dirs, Documents is the home directory, as xdg-user-dir has it.
                self.assertEqual(result["documents_dir"], str(home))
                config = home / ".config"
            self.assertEqual(
                result["base_dir_files"],
                f"{config / 'fs-uae-launcher/base-dir'};{config / 'fs-uae/base-dir'}",
            )
            self.assertEqual(list_tree(home), set())

    @unittest.skipIf(sys.platform == "darwin", "XDG directories are Linux's")
    def test_xdg_locations(self) -> None:
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            config = home / "config"
            config.mkdir()
            (config / "user-dirs.dirs").write_text(
                '# A comment\nXDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/Docs"\n'
            )
            env = {"XDG_CONFIG_HOME": str(config), "XDG_DATA_HOME": str(home / "data")}
            result = self.locations(home, env)
            self.assertEqual(result["data_dir"], str(home / "data/FS-UAE"))
            self.assertEqual(result["documents_dir"], str(home / "Docs"))
            self.assertEqual(
                result["base_dir_files"],
                f"{config / 'fs-uae-launcher/base-dir'};{config / 'fs-uae/base-dir'}",
            )
            self.assertEqual(list_tree(home), {"config/", "config/user-dirs.dirs"})

    @unittest.skipIf(sys.platform == "darwin", "XDG directories are Linux's")
    def test_xdg_relative_and_empty(self) -> None:
        """XDG_DATA_HOME as SDL_GetPrefPath() takes it: whenever it is set, also relative or empty
        (where SDL appends /FS-UAE to nothing). XDG_CONFIG_HOME as GLib and xdg-user-dir take it:
        whenever it is not empty, also relative."""
        with tempfile.TemporaryDirectory(prefix="directories-home-") as temp:
            home = Path(temp)
            env = {"XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
            result = self.locations(home, env)
            self.assertEqual(result["data_dir"], "data/FS-UAE")
            self.assertEqual(
                result["base_dir_files"], "config/fs-uae-launcher/base-dir;config/fs-uae/base-dir"
            )
            result = self.locations(home, {"XDG_CONFIG_HOME": "", "XDG_DATA_HOME": ""})
            self.assertEqual(result["data_dir"], "/FS-UAE")
            config = home / ".config"
            self.assertEqual(
                result["base_dir_files"],
                f"{config / 'fs-uae-launcher/base-dir'};{config / 'fs-uae/base-dir'}",
            )
            self.assertEqual(list_tree(home), set())


if __name__ == "__main__":
    unittest.main()
