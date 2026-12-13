"""Tests for the origin of the OBS packages (od-fs/build/dist/obs/obs-origin.sh).

The script runs in the package build (the RPM spec's %build, debian/rules) and tells from OBS's
DISTURL, which names the OBS project, whether the build is made in the maintainer's project. Each
test runs it the way the packaging does, with the DISTURL as an argument (RPM) or in a stand-in for
the .buildenv file obs-build writes at the top of the build root (Debian). Run with:

  python3 -m unittest discover -s od-fs/tests/dist -v
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
REPO_DIR = TEST_DIR.parents[2]
OBS_ORIGIN_SCRIPT = REPO_DIR / "od-fs" / "build" / "dist" / "obs" / "obs-origin.sh"

DISTURL = "obs://build.opensuse.org/home:FrodeSolheim/Debian_13/0123456789abcdef-fs-uae-3"


class ObsOriginTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="obs-origin-test-")
        self.addCleanup(temp.cleanup)
        self.temp_dir = Path(temp.name)
        # No .buildenv unless a test writes one.
        self.buildenv = self.temp_dir / ".buildenv"
        self.os_release = self.temp_dir / "os-release"
        self.os_release.write_text(
            'NAME="Debian GNU/Linux"\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n'
        )

    def write_buildenv(self, disturl: str) -> None:
        # As obs-build's build script writes it.
        self.buildenv.write_text(
            f"BUILD_INCARNATION=0\nBUILD_DISTURL='{disturl}'\nBUILD_RELEASE='1.1'\n"
        )

    def run_script(self, *args: str) -> str:
        env = dict(
            os.environ,
            FSUAE_OBS_BUILDENV=str(self.buildenv),
            FSUAE_OBS_OS_RELEASE=str(self.os_release),
        )
        result = subprocess.run(
            ["sh", str(OBS_ORIGIN_SCRIPT), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout


class TestObsOrigin(ObsOriginTestCase):
    def test_maintainers_project_is_official(self) -> None:
        self.assertEqual(
            self.run_script(DISTURL), "Official build (openSUSE Build Service, Debian 13)\n"
        )

    def test_other_projects_are_unofficial(self) -> None:
        # A branch of the package in another user's project, a distribution reusing the packaging
        # in its own project, and the maintainer's project name on another OBS instance.
        for disturl in [
            "obs://build.opensuse.org/home:someone:branches:home:FrodeSolheim/Debian_13/0-fs-uae-3",
            "obs://build.opensuse.org/Emulators/openSUSE_Tumbleweed/0-fs-uae-3",
            "obs://build.opensuse.org/home:FrodeSolheimX/Debian_13/0-fs-uae-3",
            "obs://obs.example.com/home:FrodeSolheim/Debian_13/0-fs-uae-3",
        ]:
            with self.subTest(disturl=disturl):
                self.assertNotIn("Official", self.run_script(disturl))
                self.assertIn("Unofficial build", self.run_script(disturl))

    def test_subprojects_of_the_maintainers_project_are_official(self) -> None:
        disturl = "obs://build.opensuse.org/home:FrodeSolheim:stable/xUbuntu_24.04/0-fs-uae-3"
        self.assertEqual(
            self.run_script(disturl), "Official build (openSUSE Build Service, Ubuntu 24.04)\n"
        )

    def test_build_outside_obs_has_no_origin(self) -> None:
        # configure's default origin (Unofficial build) then applies.
        self.assertEqual(self.run_script(), "")
        self.assertEqual(self.run_script(""), "")

    def test_disturl_from_the_buildenv_file(self) -> None:
        # Debian builds get no DISTURL argument: debian/rules runs the script without one, and it
        # reads the .buildenv file.
        self.write_buildenv(DISTURL)
        self.assertEqual(self.run_script(), "Official build (openSUSE Build Service, Debian 13)\n")

    def test_build_environment_has_the_distribution_and_the_disturl(self) -> None:
        # The DISTURL names the exact OBS build (project, repository and sources).
        self.write_buildenv(DISTURL)
        self.assertEqual(
            self.run_script("--build-environment"),
            f"Debian GNU/Linux 13 (trixie); {DISTURL}\n",
        )

    def test_build_environment_outside_obs_is_the_distribution(self) -> None:
        self.assertEqual(self.run_script("--build-environment"), "Debian GNU/Linux 13 (trixie)\n")

    def test_characters_configure_refuses_are_replaced(self) -> None:
        # configure only takes letters, digits and " .,:;()/+_#@=~-" (FSUAE_CHECK_IDENTITY).
        disturl = 'obs://build.opensuse.org/home:FrodeSolheim/Debian\\13"$x/0-fs-uae-3'
        self.assertEqual(
            self.run_script(disturl), "Official build (openSUSE Build Service, Debian_13__x)\n"
        )
