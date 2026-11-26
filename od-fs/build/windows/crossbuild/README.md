# Cross-compiling FS-UAE 3 for Windows on Linux

These scripts make the Windows dist of FS-UAE 3 (`x86_64-w64-mingw32`) on Linux, with the native Clang/LLD and the MSYS2 MINGW64 packages, installed into [quasi-msys2](../quasi-msys2), as FS-UAE 5 is made. See [the dist scripts' README](../../dist/README.md) for the dists.

## With make (in Docker)

Only Docker is needed on the host:

```sh
make -C od-fs dist-windows        # the dist, in .build/release/<version> (also run by
                                  # make -C od-fs release; see FSUAE_DIST_BUILD below)
```

The target runs `docker-run dist`, which builds the image from the [`Dockerfile`](Dockerfile) (Ubuntu 24.04 with Clang 20 and the other packages in [`apt-packages.txt`](apt-packages.txt)), and then runs the script in a throwaway container as your own user. The project directory is mounted at the same path as on the host, so the build directory and quasi-msys2 work both inside and outside the container. `DOCKER=podman` selects another container runtime, and `FSUAE_WINDOWS_DOCKER_ARGS` passes extra options to `docker run`. `docker-run bash` gives a shell in the container.

## Directly on the host

To run the script without Docker on Ubuntu 24.04 (as the GitHub `ubuntu-24.04` runner does), set up what the image has: the packages in [`apt-packages.txt`](apt-packages.txt), and `WIN_NATIVE_CLANG_VER=20`, which makes quasi-msys2 use `clang-20`, `clang++-20`, `ld.lld-20` and `llvm-windres-20`:

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    $(sed 's/#.*//' od-fs/build/windows/crossbuild/apt-packages.txt)
export WIN_NATIVE_CLANG_VER=20
od-fs/build/windows/crossbuild/dist [make args]
```

Other systems need the other tools in the list and Clang 19 or newer with LLD and `llvm-windres`: set `WIN_NATIVE_CLANG_VER` to its version suffix, or leave it unset when the unversioned `clang`, `clang++`, `ld.lld` and `llvm-windres` are new enough. Ubuntu 24.04's default Clang 18 cannot compile the C++ standard library headers of the MSYS2 GCC in the snapshot.

On the first run, `dist` sets up quasi-msys2 in `.build/quasi-msys2`, downloads the MSYS2 packages into it and cross-compiles libmpeg2 (and PortMidi, which FS-UAE 3 does not use; see `../extra-libs.sh`, FS-UAE 5's). This needs no root and takes a few minutes; later runs skip it.

## How the dist is built

`dist` sets up quasi-msys2, and runs the dist entry script (`od-fs/build/dist/dist x86_64-w64-mingw32`) in the cross-compiling environment. That runs FS-UAE 3's code generators natively first (they cannot run when cross-compiling; see `od-fs/build/dist/build.sh`), with the build machine's development packages of FS-UAE's libraries (which `apt-packages.txt` has for this), configures and builds in `<base>/build/x86_64-w64-mingw32`, makes the dist in `<base>/dist/x86_64-w64-mingw32`, puts the zip in `<base>/release/<version>/` and runs the dist check on it. `<base>` is `FSUAE_DIST_BUILD` (default: `.build`). `dist --setup-only` only sets up quasi-msys2, for example to cache it before building (as the dist workflow does).

## MSYS2 packages

The MSYS2 packages are pinned: they are installed from the snapshot in [`od-fs/build/windows/msys2`](../msys2), not from the current MSYS2 repository, so every build gets the same package versions until the snapshot is updated.

- `requested_packages.txt`: the packages to install (their dependencies are added): GCC (for the C/C++ headers and runtime libraries that Clang uses), GLib, libpng, OpenAL Soft, SDL2 and zlib.
- `database.mk`: the MSYS2 MINGW64 package database (as processed by quasi-msys2) that they are installed from.
- `packages.txt`: the resulting packages, with versions. The setup checks that exactly these are installed.
- `keyring.asc`: the MSYS2 package signing keys.

To move to newer packages (or after editing `requested_packages.txt`), run `od-fs/build/windows/update-msys2.sh` (needs Docker), which updates the snapshot and shows which versions changed, and commit the result. The next `dist` installs, upgrades or downgrades packages to match it. The downloaded package files are kept in `.build/quasi-msys2/cache`.

## Scripts

| Script | Does |
| --- | --- |
| `dist` | Makes the Windows dist (above). |
| `quasi-msys2.sh` | Sourced by `dist`. Sets up quasi-msys2 with the MSYS2 packages from the snapshot, and cross-compiles libmpeg2 (`../extra-libs.sh`). Does nothing when that is already done. |
| `common.sh` | Settings and helpers (sourced): the tool checks, and the cross-compiling environment (`windows_env`). |
| `docker-run` | Runs `dist` (or another command) in the Docker container. |

Environment variables:

- `QUASI_MSYS2_DIR`: where quasi-msys2 is set up (default: `.build/quasi-msys2`).
- `FSUAE_DIST_BUILD`: base directory for the dist's build, dist and release directories (default: `.build`; a relative path is relative to the project directory). See `od-fs/build/dist/common.sh`.
- `WIN_NATIVE_CLANG_VER`: the version suffix of the Clang tools quasi-msys2 uses (`20` in the image). Read by quasi-msys2's `env/vars.src`.
- `MSYS2_MIRROR_URL`: MSYS2 package mirror (default: `https://mirror.msys2.org`, which redirects to a nearby mirror; `https://repo.msys2.org` is the primary repository).
- `FSUAE_WINDOWS_DOCKER_IMAGE`: the image's tag (default: `fs-uae-3-windows-crossbuild`; FS-UAE 5's is `fs-uae-windows-crossbuild`).

The Windows dist cannot run on Linux without Wine; check it on Windows (or with Wine on an x86_64 Linux).

## Notes

- The scripts source only `env/vars.src` from quasi-msys2, never `env/all.src`: `all.src` registers Wine for `.exe` files via sudo, and if Wine is installed it puts Wine wrappers for the MSYS2 tools first in `PATH`, so configure ends up running Windows programs in Wine.
- There is no `/mingw64` symlink (creating it would need root). quasi-msys2 uses absolute paths instead, so the build and quasi-msys2 directories must stay at the same path; this is why `docker-run` mounts the project at its host path.
- Native Windows file systems ignore case, Linux's do not: the sources must include Windows headers and link Windows libraries by their lower-case names (`windows.h`, `-lws2_32`), as MinGW has them.
