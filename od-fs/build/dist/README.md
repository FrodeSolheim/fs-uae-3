# Dist scripts

The scripts that make FS-UAE 3's dists (the Linux, Windows and macOS downloads), check them, and publish them on GitHub. They are FS-UAE 5's dist scripts ([FrodeSolheim/fs-uae](https://github.com/FrodeSolheim/fs-uae), in the same place), adapted to FS-UAE 3: the same versions, build header, workflow and release steps, and as many of the same files as possible (see [Differences from FS-UAE 5](#differences-from-fs-uae-5)).

## Usage

```sh
od-fs/build/dist/dist [<triplet> [<make argument>...]]
```

makes a complete dist for the triplet (default: the host's) in the current environment: it configures FS-UAE and builds it, assembles the dist, writes its archive and runs the dist check on it. It does not set up an environment: the make targets run it in the environment for each platform, and the dist workflow (`.github/workflows/dist.yml`) runs it on GitHub's runners:

```sh
make -C od-fs dist-linux           # Linux, for this machine's architecture, in Docker (Ubuntu 24.04)
make -C od-fs dist-linux-aarch64   # Linux aarch64 or x86_64, in Docker (cross-compiled when it is
make -C od-fs dist-linux-x86_64    # not this machine's architecture)
make -C od-fs dist-windows         # Windows, cross-compiled in Docker
make -C od-fs dist-macos           # macOS, on a Mac, for its architecture
make -C od-fs dist-macos-x86_64    # macOS x86_64, also on an arm64 Mac
make -C od-fs release              # all of the above this machine can make, one after the other
```

- **Linux** needs Docker (or Podman, with `DOCKER=podman`); see [`od-fs/build/linux`](../linux/README.md). The first run builds the Docker image and the env prefix with SDL2 and OpenAL Soft; later runs reuse both.
- **Windows** needs Docker, or the cross-build's packages on the host (then run `od-fs/build/windows/crossbuild/dist`); see the [cross-build README](../windows/crossbuild/README.md).
- **macOS** needs Xcode's command line tools, the build tools from Homebrew (autoconf, automake, libtool, pkg-config, CMake, Meson, Ninja, gettext, dos2unix) and `dmgbuild` with its badge icon support (`pip3 install "dmgbuild[badge-icons]"`) in `PATH`. The first run sets up the env prefix with every library, which takes a while. The dist is signed and notarized when the signing credentials are there; otherwise it is made unsigned, with a warning, which is fine for testing (see [Signing the macOS dists](#signing-the-macos-dists)).

The output goes under a base directory, `FSUAE_DIST_BUILD` (default `.build` in the project directory; a relative path is relative to the project directory):

| Directory | Holds |
| --- | --- |
| `<base>/build/<triplet>` | The build directory (configured from scratch every time) |
| `<base>/dist/<triplet>` | The dist |
| `<base>/release/<version>` | The archive: `FS-UAE_<version>_<OS>_<arch>.tar.xz`, `.zip` or `.dmg` |
| `<base>/env/<triplet>` | The env prefixes (`FSUAE_ENV_DIR`, see `od-fs/build/env`) |

The version is made from `AC_INIT` in `configure.ac` and git (see [Versions](#versions)), so a dist must be made from a git checkout (a shallow clone will do). The source tree must not be configured in place (the dists are built in their own build directories): run `make distclean` in it first if it is.

## What a dist contains

| Platform | Triplet | Archive | Contents |
| --- | --- | --- | --- |
| Linux x86-64 | `x86_64-linux-gnu` | `FS-UAE_<version>_Linux_x86-64.tar.xz` | The flat layout (below) |
| Linux ARM64 | `aarch64-linux-gnu` | `FS-UAE_<version>_Linux_ARM64.tar.xz` | The flat layout |
| Windows x86-64 | `x86_64-w64-mingw32` | `FS-UAE_<version>_Windows_x86-64.zip` | The flat layout |
| macOS x86-64 | `x86_64-apple-darwin` | `FS-UAE_<version>_macOS_x86-64.dmg` | `FS-UAE 3.app`, and a link to Applications |
| macOS ARM64 | `arm64-apple-darwin` | `FS-UAE_<version>_macOS_ARM64.dmg` | `FS-UAE 3.app`, and a link to Applications |

The flat layout is FS-UAE 5's and FS-UAE Launcher's, and as theirs, the archives have no top folder: at the top are the proxy `FS-UAE-3` (`FS-UAE-3.exe`), the readme `FS-UAE-3.txt` (`dist/FS-UAE-3.txt`), `Licenses/`, `Locale/` (the translations), and `Libs/<triplet>/` with `fs-uae-3` (the built `fs-uae`, renamed), `fs-uae-device-helper`, `fs-uae.dat` and the libraries. FS-UAE 3 is no longer a FS-UAE Launcher plugin: there is no `Plugin.ini` or `Version.txt`.

- **The proxy** (`dist/linux/proxy.c`, `dist/windows/proxy.c`, FS-UAE Launcher's with another path) starts `Libs/<triplet>/fs-uae-3`: on Linux it replaces itself with it (`execv`, with the real path as `argv[0]`, from which FS-UAE 3 finds its directory), built statically and not as PIE; on Windows it starts it and passes on the command line, the standard handles and the exit code. `assemble.sh` builds it with the dist's compiler (`CC`, or `<triplet>-gcc`; on Windows also `WINDRES`).
- **Side by side with FS-UAE Launcher:** unpacking it and FS-UAE Launcher's dist (of the same version) into one folder puts `FS-UAE-3` and `Launcher` next to each other, and `fs-uae-3` and `fs-uae-launcher` in the same `Libs/<triplet>/` (the Launcher's libraries stay in its `_internal/`), where FS-UAE Launcher finds FS-UAE 3. FS-UAE Suite does this, and installs FS-UAE 5 in the same folder: the proxy and the readme are named `FS-UAE-3` so that they are not mistaken for FS-UAE 5's `FS-UAE` and `README.txt`.
- **Plugins** (CAPSImg, QEMU-UAE) can go in `Plugins/`, next to `Libs/`: FS-UAE 3 loads them after those in the base directory's `System` and `Plugins` (or `plugins_dir`) (`src/fs-uae/plugins.c`), so the base directory's come first.

- **Linux**: built on Ubuntu 24.04, so it runs on Linux distributions with glibc 2.39 or newer. It bundles every library it needs next to the executables (rpath `$ORIGIN`), except those that must come from the user's system: glibc, `libstdc++`, `libgcc_s`, OpenGL/EGL/GLX, X11/xcb/Wayland, ALSA/PulseAudio/PipeWire/JACK, D-Bus, udev and DRM/GBM (`EXCLUDED` in `linux_libs.py`). SDL2 and OpenAL Soft are built with the env system (the same versions as for macOS); the other libraries (GLib, libpng, libmpeg2, zlib) come from Ubuntu 24.04.
- **Windows**: cross-compiled on Linux with Clang against the pinned MSYS2 MINGW64 packages (`od-fs/build/windows/msys2`), and bundles the DLLs FS-UAE needs, as they are (not stripped). FS-UAE 5 bundles some of the same DLLs in the same `Libs/x86_64-w64-mingw32/`, and FS-UAE Suite installs both in one folder, which needs the DLLs both have to be identical: the same MSYS2 package versions, no stripping (which writes the time into them), and libmpeg2 linked without a timestamp (`../windows/extra-libs.sh`).
- **macOS**: every library built with the env system, for macOS 10.13 or newer on x86_64 (11.0 on arm64).

The Windows installer with FS-UAE Launcher is made by FS-UAE Suite ([FrodeSolheim/fs-uae-suite](https://github.com/FrodeSolheim/fs-uae-suite)) from the releases. (The 3.2.35 installer was made by hand from the release zips, with `dist/windows/installer`, which was removed with the flat layout.)

## Versions

The version in `AC_INIT` in `configure.ac` is the version being worked towards: it is set to the next version right after a release. Every other version is made from it (`version.py`):

| Version | What it is |
| --- | --- |
| `3.3.0` | A release: the commit tagged `v3.3.0`. A commit with another `v*` tag (and none for the version) fails, so that a release cannot be made with the wrong version. |
| `3.3.0-dev.20261126T1656+g0123456789` | A development version on the way to 3.3.0, made from the commit alone: its committer date and time in UTC (to the minute) and its hash (10 or more hex digits). Every build of a commit that is not a release gets it, whoever makes it and wherever, also from a shallow clone. |
| `3.3.0-<anything>` or `3.3.0+<anything>` | A version set by whoever made the build (`./configure FSUAE_VERSION=...`). |

The versions follow [Semantic Versioning](https://semver.org/): `3.2.35` < `3.3.0-dev.20261126T1656` < `3.3.0-dev.20261127T0905` < `3.3.0`. Debian and RPM packages use `~` for `-` (`make dist` writes it into the tarball's `debian/changelog` and `fs-uae-3.spec`). `python3 od-fs/build/dist/version.py` prints the version of the checkout (`--commit` the commit).

- **The dist scripts** get the version from `version.py` and pass it to configure (`FSUAE_VERSION`).
- **Configure** (every other build) takes it from `.tarball-version` in a source tarball, which `make dist` writes; in a git checkout, it runs `version.py` (with Python 3.9 or newer), and uses the `AC_INIT` version, with a warning, when that fails (no Python or git, a wrong tag). The version is that of the last time configure ran: run configure again after a commit to update it. `make dist` refuses to make a tarball whose version is no longer the checkout's, and names it for the version (`fs-uae-<version>.tar.xz`).

## The build header

FS-UAE logs the build header first, so that it is at the top of stdout and of its log file (`FS-UAE-3.log.txt` in `Cache/Logs` in the base directory, see [Paths and directories](../../../docs/paths-and-directories.md)):

```text
FS-UAE version 3.3.0-dev.20261120T1926+gadcb9e8f1c
  Origin: Official build (FrodeSolheim/fs-uae-3, GitHub Actions run 1234567890)
  Commit: adcb9e8f1c50418e088dc61ecc60fe00e918224f
  Build date: 2026-11-26 20:20:46 UTC
  Triplet: x86_64-linux-gnu
  Compiler: GCC 13.3.0
  Built with: SDL 2.32.10, GLib 2.80.0
  Build environment: Ubuntu 24.04.5 LTS; GitHub Actions runner image ubuntu24 20261109.1.0
  Running with: SDL 2.32.10, GLib 2.80.0
```

It is made by `src/fs-uae/fsuae-buildinfo.c`, from configure's `FSUAE_VERSION`, `FSUAE_BUILD_ORIGIN` (default `Unofficial build`), `FSUAE_BUILD_COMMIT` (default: from git in a git checkout, otherwise `unknown`) and `FSUAE_BUILD_ENVIRONMENT` (default `unknown`), and `SOURCE_DATE_EPOCH` for the build date (default: when configure ran). The dist scripts set them from `FSUAE_DIST_ORIGIN`, the commit and `FSUAE_DIST_ENVIRONMENT` (default: the operating system, and the Docker or runner image), and the dist check checks that the program has them.

Only the dist workflow's runs in `FrodeSolheim/fs-uae-3` (pushes to `main`, tags and manual runs, not pull requests) say "Official build"; pull requests say `Unofficial build (FrodeSolheim/fs-uae-3, GitHub Actions run <run ID>, pull request <n>)`, forks `Unofficial build (<owner>/<repository>, GitHub Actions run <run ID>)`, and everything else `Unofficial build` unless whoever builds it sets an origin. The origin is self-declared: what proves where a download comes from is the macOS signature and the `SHA256SUMS` on the release page.

## Files

| File | Does |
| --- | --- |
| `dist` | The entry script (above). |
| `common.sh` | Settings shared by the scripts (sourced): the output directories, the archive names' OS and architecture, the build environment for the build header, and macOS signing. |
| `version.py` | Prints the version a dist is made for, from `AC_INIT` in `configure.ac` and git; with `--commit`, the commit. |
| `build.sh` | Configures (with the version and identity) and builds FS-UAE in the build directory. |
| `assemble.sh` | Assembles the dist from the build and writes the archive; on macOS, signs and notarizes it when it can. |
| `linux_libs.py` | Finds and copies the libraries a Linux dist bundles, by walking the executables' dependencies; it fails on a library that is neither found nor on its list of libraries that come from the user's system. |
| `check.py` | The dist check: `check.py <archive or dist directory> <triplet>` checks a dist without running it (the archive name and version, the layout, the readme and the proxy, the build header; the libraries and rpaths on Linux; on macOS the minimum versions, `Info.plist`, the signatures and entitlements, and what is on the `.dmg`, which it opens on a Mac). |
| `macho.py` | Reads Mach-O files for the dist check's macOS checks, without macOS tools. |
| `dmg.py` | Mounts a `.dmg` read-only with `hdiutil` (on a Mac), for the dist check. |
| `smoke.py` | The smoke test: `smoke.py <archive or dist directory> <triplet>` starts a Linux dist headless and checks the build header at the top of its log file. Run by the dist workflow for Linux x86_64. |
| `release_files.py` | Gathers the files of a GitHub release from a workflow run's artifacts and writes `SHA256SUMS`; with `--dev`, those of the `dev` pre-release. |
| `draft-release` | Makes the draft GitHub Release for a tag with `gh`, or replaces the files of an existing draft. |
| `dev_release.py` | Replaces the files of the rolling `dev` pre-release with `gh`. |
| `obs/` | The OBS packages (below): `obs-files.sh` makes the files the OBS package is built from besides the source tarball, and `obs-origin.sh` (FS-UAE 5's, the same file) gives the package builds their origin. |
| `macos/` | The `.dmg` settings (`settings.py`, for dmgbuild) and `signing-keychain`, which puts the signing certificate from the workflow's secrets into a temporary keychain. The app's `Info.plist.in`, icons and entitlements are in `dist/macos`. |

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `FSUAE_DIST_BUILD` | `.build` | The base directory for the output (above). |
| `FSUAE_ENV_DIR` | `.build/env` | Where the env prefixes are (see `od-fs/build/env/scripts/paths.sh`). |
| `FSUAE_DIST_ORIGIN` | `Unofficial build` | Who makes the dist, for the build header. |
| `FSUAE_DIST_ENVIRONMENT` | The operating system, and the Docker or runner image | What the dist is made in, for the build header. |
| `FSUAE_MACOS_SIGNING` | `auto` | Whether macOS dists are signed and notarized: `auto` (when the credentials are there), `required` or `off`. |
| `NOTARYTOOL_APPLE_ID`, `NOTARYTOOL_PASSWORD`, `NOTARYTOOL_TEAM_ID` | - | The notarization credentials (with the Developer ID certificate in a keychain). |
| `FSUAE_MACOS_KEYCHAIN` | the keychain search list | The keychain with the signing certificate (set by `macos/signing-keychain`). |

## On GitHub

Two workflows in `.github/workflows` build FS-UAE 3 on GitHub, with the same scripts as locally:

- **`dist.yml`** makes all the dists on every pull request to `main`, push to `main` and `v*` tag, and on manual runs: Linux x86_64 and aarch64 on Ubuntu 24.04 runners of their architecture, Windows on an Ubuntu 24.04 runner with the cross-build, and macOS arm64 and x86_64 on macOS 15 runners. Each dist passes the dist check, and the Linux x86_64 dist is also smoke-tested. The archives are kept as workflow artifacts.
  - For a `v*` tag and a push to `main`, the `obs` job makes the OBS files from the source tarball ([OBS packages](#obs-packages)).
  - For a `v*` tag, the release job makes a draft GitHub Release with the dists, the source tarball, the OBS files and `SHA256SUMS` ([Making a release](#making-a-release)).
  - For a push to `main` of `FrodeSolheim/fs-uae-3`, the `dev-release` job puts the dists into the rolling [`dev` pre-release](https://github.com/FrodeSolheim/fs-uae-3/releases/tag/dev), at `https://github.com/FrodeSolheim/fs-uae-3/releases/download/dev/FS-UAE_dev_<OS>_<arch>.<extension>`, with the source tarball, the OBS files and `SHA256SUMS` whose first line names the version, and then has the OBS package `home:FrodeSolheim:dev/fs-uae-3` fetch them. It is never marked as the latest release, and an earlier push whose dists finish later does not replace a newer build.
- **`source.yml`** makes the source tarball (`make distcheck`) on every pull request to `main` and manual run, and keeps it as the `source` artifact. For tags and pushes to `main`, `dist.yml` runs it, and the tarball goes into the draft release or the `dev` pre-release.

FS-UAE 5 has the same workflows in `FrodeSolheim/fs-uae`. (Until 3.2.35, FS-UAE 3 was the `fs-uae-3` branch there, and its releases up to 3.2.35 are still there.)

### Signing the macOS dists

The macOS dists are signed with the Developer ID certificate and notarized for `v*` tags, and for pushes to `main` and manual runs on `main` of `FrodeSolheim/fs-uae-3` (which fail without the secrets); pushes and manual runs on `main` in forks are signed when the secrets are there and otherwise made unsigned with a warning; pull requests are never signed (the app is signed ad hoc). The secrets are the same as FS-UAE 5's (set them in both repositories with `Scripts/SetGitHubSecrets.sh` in the Amiga workspace): `MACOS_CERTIFICATE_P12` (the Developer ID Application certificate with its key, a `.p12` file in base64), `MACOS_CERTIFICATE_PASSWORD`, `NOTARYTOOL_APPLE_ID`, `NOTARYTOOL_PASSWORD` and `NOTARYTOOL_TEAM_ID`. The identity is `Developer ID Application: Frode Solheim (<team ID>)`.

## Making a release

1. Check that `AC_INIT` in `configure.ac` has the version to release, that its section of `CHANGELOG.md` is complete, with the release date in its heading instead of "(unreleased)" (`## 3.3.0 - 2026-12-10`), and that the workflows passed for the commit.
2. Tag the commit on `main` and push the tag:

   ```sh
   git tag -a v3.3.0 -m "FS-UAE 3.3.0"
   git push origin v3.3.0
   ```

3. The dist workflow builds the tag. A tag that is not `v<version>` for `AC_INIT` fails the dists. When every dist and the source tarball are done, the `release` job makes a **draft** GitHub Release of the tag with the archives, the source tarball and `SHA256SUMS` (`release_files.py`, `draft-release`). Its notes link to the version's section of `CHANGELOG.md` (to the whole file if it has no `## 3.3.0` heading). Nothing is published automatically; running the workflow again for the tag replaces the draft's files.
4. Check the draft: download the files, run `sha256sum -c SHA256SUMS`, start them and check the build header (`FS-UAE version 3.3.0`, `Origin: Official build ...`).
5. The Windows installer is made by FS-UAE Suite, from this release and FS-UAE Launcher's.
6. Edit the title and notes, and publish the release.
7. Update the OBS packages from the tag (see below).
8. Bump the version for the next cycle, in one commit: `AC_INIT` in `configure.ac`, a new `## <next> (unreleased)` section at the top of `CHANGELOG.md`, the first line of `debian/changelog` and `fsbuild_version` in `fs-uae-3.spec`. The changes are added to that section during the cycle, under the headings of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) that the version needs: `### Added`, `### Changed`, `### Deprecated`, `### Removed`, `### Fixed` and `### Security`, in that order.

To fix a failed tag build before the release is published, delete the draft (if any) and the tag, fix the problem on `main`, and tag again. After the release is published, its tag is never moved.

## OBS packages

The Linux packages on the Open Build Service (project `home:FrodeSolheim`) are made from the OBS package `fs-uae-3`: from `debian/` for Debian and Ubuntu, and from `fs-uae-3.spec` for openSUSE and Fedora. It builds two packages:

- `fs-uae-3`: FS-UAE 3, configured with `--program-suffix=-3`, so that it is installed beside FS-UAE 5 (`fs-uae-5`): `/usr/bin/fs-uae-3`, `fs-uae-device-helper-3`, `/usr/share/fs-uae-3/`, `fs-uae-3.desktop`, the `fs-uae-3` icon and MIME file, and the translations as `fs-uae-3.mo`.
- `fs-uae` (architecture-independent): only the link `/usr/bin/fs-uae` to `fs-uae-3`, the `fs-uae` command for the recommended version of FS-UAE. It depends on the same version of `fs-uae-3`; when FS-UAE 5 is the recommended version, it will link to `fs-uae-5` instead. FS-UAE Launcher depends on `fs-uae-3`, not on `fs-uae`.

OBS builds them from files in the GitHub release, which it fetches itself with source services: the OBS package holds only a `_service` file, and nothing is committed to it for a new version. The dist workflow's `obs` job makes, with `od-fs/build/dist/obs/obs-files.sh`, three small files from the source tarball (`make dist`), and they go into the draft release and the `dev` pre-release next to it:

- `fs-uae-3.spec`, the tarball's: `make dist` writes the package version (the version with `~` for `-`, so that a development version sorts before its release), the version and the release's tag (`dev` for a development version) into it; its `Source0` is the tarball's URL in that release.
- `fs-uae-3.dsc`, for OBS's debtransform, without a list of files: `DEBTRANSFORM-TAR` names the tarball and `DEBTRANSFORM-FILES-TAR` the `debian` folder, and debtransform makes the Debian source package from them when OBS builds.
- `debian.tar.xz`, the tarball's `debian` folder. The name matters: OBS runs debtransform only when a source file's name starts with `debian.`.

The `_service` of `home:FrodeSolheim:dev/fs-uae-3`, which builds every push to `main`:

```xml
<services>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-3/releases/download/dev/fs-uae-3.spec</param>
  </service>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-3/releases/download/dev/fs-uae-3.dsc</param>
  </service>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-3/releases/download/dev/debian.tar.xz</param>
  </service>
  <service name="download_files"/>
</services>
```

`download_url` fetches the three files, and `download_files` the tarball the spec names. OBS keeps what they fetch (as `_service:<service>:<file>`) and builds from it, also when a build is triggered again, until the services run again. The `dev-release` job runs them after replacing the files of the pre-release, with a token that can only do that, in the secret `OBS_SERVICE_TOKEN_DEV` (without it, the job warns and leaves the OBS package as it is). To set it up, once, in a checkout of the OBS package (`osc checkout home:FrodeSolheim:dev/fs-uae-3`):

```sh
# The _service above, in place of the package's other files.
osc rm $(ls | grep -v '^_service$')
osc add _service
osc commit -m "Sources from the dev pre-release on GitHub"
osc token --create --operation runservice home:FrodeSolheim:dev fs-uae-3
```

and put the token's string in the repository's secret `OBS_SERVICE_TOKEN_DEV` (Settings, Secrets and variables, Actions). `osc token --trigger <string>` runs the services by hand.

Releases (`home:FrodeSolheim/fs-uae-3`) are to be set up the same way, with `releases/latest/download/` URLs and a trigger when a release is published; that is not done yet.

The package builds run `obs-origin.sh` (in the source tarball, from `debian/rules` and the spec), which reads the OBS project from the DISTURL that OBS gives every build: the build header says "Official build (openSUSE Build Service, <distribution>)" only in `home:FrodeSolheim` and its subprojects (`home:FrodeSolheim:dev`), and "Unofficial build (...)" elsewhere, also when the packaging is reused in another project. Its build environment is the distribution and the DISTURL. Its tests are `od-fs/tests/dist/test_obs_origin.py` (FS-UAE 5's).

Until 3.3.0 the OBS package was `fs-uae`, which built the `fs-uae` package with FS-UAE 3 as `/usr/bin/fs-uae`. To change over, once: create the package `fs-uae-3` in the project (`osc meta pkg -e home:FrodeSolheim fs-uae-3`), give it the `_service` for releases, and when it has built for every repository, delete the old OBS package (`osc rdelete home:FrodeSolheim fs-uae`). Users who had `fs-uae` installed get `fs-uae-3` when they upgrade, since the new `fs-uae` package depends on it (`apt upgrade`, `zypper dup` and `dnf upgrade` install it; `apt-get upgrade` holds `fs-uae` back until `apt-get dist-upgrade`).

## Differences from FS-UAE 5

The scripts are kept as close to FS-UAE 5's as FS-UAE 3 allows, so that changes can be copied between them:

- **The same as FS-UAE 5's:** `version.py`, `macos/signing-keychain`; the env system (`od-fs/build/env`: `shell`, `clean`, `scripts/` and the recipes for GLib, gettext, libffi, libiconv, libmpeg2, libpng and zlib); `od-fs/build/triplet.sh`, `build-dir.sh` and `scripts/standalone.py`; `od-fs/build/linux/apt-packages`, `config.site` and the CMake toolchain files; the Windows cross-build's `common.sh` and `quasi-msys2.sh`, `../extra-libs.sh`, the MSYS2 keyring, and quasi-msys2 itself.
- **FS-UAE 5's with small, generic changes** (which could go back into FS-UAE 5 to make them the same): `linux_libs.py`, `macho.py` and `dev_release.py` (`from __future__ import annotations`, for Python 3.9), `common.sh` (`dist_os_arch`), `env/setup` (no build Python in cross mode when there is no Python recipe), `../copy-windows-dlls.py` (`--no-python`), and the Docker wrappers (their own image names).
- **FS-UAE 5's, adapted** (as below): `dist`, `build.sh`, `dmg.py`, `release_files.py`, `draft-release` (the `CHANGELOG.md` path) and its test (`od-fs/tests/dist/test_draft_release.py`, run with `python3 -m unittest discover -s od-fs/tests/dist -v`; not part of `make check`), `macos/settings.py`, the Dockerfiles, package lists and READMEs, the cross-build's `dist`, and `../update-msys2.sh` (comments).
- **FS-UAE 3's own:** `assemble.sh`, `check.py` and `smoke.py` (FS-UAE 5's structure and checks, for FS-UAE 3's dists), the `sdl2` and `openal-soft` recipes, and the MSYS2 snapshot.

What is different, and why:

- **No Python.** FS-UAE 3 embeds no Python, so nothing bundles or byte-compiles one, the dist check has no Python checks, and the Windows cross-build builds no build Python. Python (3.9 or newer, the macOS system Python is enough) is only needed for the scripts and for configure's version from git.
- **The libraries.** FS-UAE 3 uses SDL2, GLib, OpenAL and libpng, so the env packages (`od-fs/build/env/linux.txt`, `macos.txt`), the env recipes (`sdl2`, `openal-soft`), the Ubuntu packages and the MSYS2 snapshot (`od-fs/build/windows/msys2`) are its own.
- **The generated sources.** FS-UAE 3's generated sources (the CPU emulation and JIT compiler, the blitter and the line-to-screen functions) are committed in `gen/`, so its build runs no programs it builds and is cross-compiled like any other; `configure --enable-codegen` regenerates them with FS-UAE 3's own generators (see `Makefile.am`). FS-UAE 5 compiles WinUAE's generated sources.
- **The layout and names.** The Linux and Windows dists have a proxy at the top (FS-UAE 5's Linux dist has none) and the executable `fs-uae-3` (`assemble.sh`), and the archives have FS-UAE 3's (and FS-UAE Launcher 3's) names, `FS-UAE_<version>_<OS>_<arch>`, not `FS-UAE-<version>-<triplet>`; the source tarball is `.tar.xz`. `assemble.sh`, `check.py`, `smoke.py` and `release_files.py` are FS-UAE 3's for this; the `.dmg` has only the app (`macos/settings.py`, `dmg.py`).
- **The repository.** FS-UAE 3 is `FrodeSolheim/fs-uae-3`; the workflows check for it where FS-UAE 5's check for `FrodeSolheim/fs-uae`.
- **Development builds** of FS-UAE 3 use the autotools build at the top of the tree (`./bootstrap`, `./configure`, `make`); there is no `od-fs/configure`, no development cross-build for Windows and no native MSYS2 dist.
