"""Where FS-UAE's taken screenshots go: screenshots_output_dir from the configuration or the
command line, else from FS-UAE Launcher's settings file (Settings.ini in the base directory, else
Data/Settings.ini there),
else the default screenshots directory (FS-UAE in the Pictures folder, or ~/Pictures/FS-UAE when
there is none or it is the home directory). Runs the built fs-uae headless as test_lookup.py does and checks the directory it logs;
nothing is created before a screenshot is taken.

Linux only. Skipped without FS_UAE, the path to the built fs-uae (make check sets it). Run with:

  FS_UAE=<build>/fs-uae python3 -m unittest discover -s tests/directories -v
"""

from __future__ import annotations

import unittest
from typing import Optional

import test_lookup

USER_DIRS_WITHOUT_PICTURES = (
    'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/Documents"\n'
)


class ScreenshotsDirTestCase(test_lookup.LookupTestCase):
    def screenshots_dir(self, run: test_lookup.Run) -> str:
        """The "Screenshots: <source>: <path>" line's source and path."""
        for line in run.stdout.splitlines():
            if line.startswith("Screenshots: "):
                return line[len("Screenshots: ") :]
        self.fail(f"no screenshots directory logged:\n{run.stdout[-3000:]}")

    def user_dirs(self, text: Optional[str]) -> None:
        if text is not None:
            self.write(self.home / ".config" / "user-dirs.dirs", text)

    def assertNothingCreatedInHome(self) -> None:
        self.assertFalse((self.home / "Pictures").exists())


class DefaultDirTest(ScreenshotsDirTestCase):
    def test_no_pictures_entry(self) -> None:
        self.user_dirs(USER_DIRS_WITHOUT_PICTURES)

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"the default directory: {self.home}/Pictures/FS-UAE"
        )
        self.assertNothingCreatedInHome()

    def test_pictures_entry_is_the_home_directory(self) -> None:
        self.user_dirs('XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_PICTURES_DIR="$HOME/"\n')

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"the default directory: {self.home}/Pictures/FS-UAE"
        )
        self.assertNothingCreatedInHome()

    def test_pictures_entry_in_the_home_directory(self) -> None:
        self.user_dirs('XDG_PICTURES_DIR="$HOME/Bilder"\n')

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"the default directory: {self.home}/Bilder/FS-UAE"
        )
        self.assertFalse((self.home / "Bilder").exists())
        self.assertNothingCreatedInHome()

    def test_absolute_pictures_entry(self) -> None:
        pictures = self.root / "media" / "Pictures"
        self.user_dirs(f'XDG_PICTURES_DIR="{pictures}"\n')

        run = self.run_fs_uae()

        self.assertEqual(self.screenshots_dir(run), f"the default directory: {pictures}/FS-UAE")
        self.assertFalse(pictures.exists())


class SettingOrderTest(ScreenshotsDirTestCase):
    """The configuration or the command line, then the settings file, then the default."""

    def setUp(self) -> None:
        super().setUp()
        self.user_dirs(USER_DIRS_WITHOUT_PICTURES)
        self.settings_file = self.home_base_dir / "Data" / "Settings.ini"
        self.home_base_dir.mkdir()

    def write_settings(self, text: str) -> None:
        self.write(self.settings_file, text)

    def test_settings_file(self) -> None:
        self.write_settings(
            "[settings]\nfullscreen = 1\nscreenshots_output_dir = /shots/from/settings\n"
        )

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run),
            f"screenshots_output_dir from {self.settings_file}: /shots/from/settings",
        )
        self.assertNothingCreatedInHome()

    def test_settings_ini_at_the_top_before_data(self) -> None:
        self.write_settings("[settings]\nscreenshots_output_dir = /shots/from/data\n")
        top = self.home_base_dir / "Settings.ini"
        self.write(top, "[settings]\nscreenshots_output_dir = /shots/from/top\n")

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"screenshots_output_dir from {top}: /shots/from/top"
        )

    def test_settings_ini_at_the_top_alone(self) -> None:
        top = self.home_base_dir / "Settings.ini"
        self.write(top, "[settings]\nscreenshots_output_dir = /shots/from/top\n")

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"screenshots_output_dir from {top}: /shots/from/top"
        )

    def test_only_the_settings_section(self) -> None:
        self.write_settings("[launcher]\nscreenshots_output_dir = /shots/launcher\n")

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"the default directory: {self.home}/Pictures/FS-UAE"
        )

    def test_empty_setting_is_not_set(self) -> None:
        self.write_settings("[settings]\nscreenshots_output_dir =\n")

        run = self.run_fs_uae()

        self.assertEqual(
            self.screenshots_dir(run), f"the default directory: {self.home}/Pictures/FS-UAE"
        )

    def test_command_line_before_settings_file(self) -> None:
        self.write_settings("[settings]\nscreenshots_output_dir = /shots/from/settings\n")

        run = self.run_fs_uae("--screenshots_output_dir=/shots/from/command/line")

        self.assertEqual(
            self.screenshots_dir(run),
            "screenshots_output_dir from the configuration: /shots/from/command/line",
        )

    def test_configuration_before_settings_file(self) -> None:
        self.write_settings("[settings]\nscreenshots_output_dir = /shots/from/settings\n")
        config = self.write(
            self.root / "Test.fs-uae",
            "[fs-uae]\nscreenshots_output_dir = /shots/from/configuration\n",
        )

        run = self.run_fs_uae(str(config))

        self.assertEqual(
            self.screenshots_dir(run),
            "screenshots_output_dir from the configuration: /shots/from/configuration",
        )


if __name__ == "__main__":
    unittest.main()
