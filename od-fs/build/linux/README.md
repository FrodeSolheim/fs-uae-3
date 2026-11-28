# Linux dist environment

The environment the Linux dists of FS-UAE 3 are made in: Ubuntu 24.04 (glibc 2.39), so that the dists run on every Linux distribution with glibc 2.39 or newer, whatever the host runs. Locally it is a Docker image; on GitHub, the dist workflow installs the same packages on Ubuntu 24.04 runners. See [the dist scripts' README](../dist/README.md) for the dists.

## Usage

```sh
make -C od-fs dist-linux           # the dist for the host's architecture
make -C od-fs dist-linux-aarch64   # aarch64, cross-compiled on an x86_64 host
make -C od-fs dist-linux-x86_64    # x86_64, cross-compiled on an aarch64 host
od-fs/build/linux/docker-run bash  # a shell in the container
```

The make targets run the dist entry script (`od-fs/build/dist/dist <triplet>`) with `docker-run`. The first run builds the image, and the env prefix with SDL2 and OpenAL Soft (`.build/env/<triplet>`); later runs reuse both. A cross-compiled dist also sets up the host's own prefix, for the native build of the code generators (see `od-fs/build/dist/build.sh`).

## Files

| File | Does |
| --- | --- |
| `Dockerfile` | The image: `ubuntu:24.04` with the packages in `apt-packages.txt`, for both architectures (multi-arch): the build tools for the image's own architecture, the development packages for x86_64 and aarch64, and the cross compiler for the other architecture. It holds only Ubuntu packages: SDL2 and OpenAL Soft are built by the env system at dist time, into the mounted project. |
| `docker-run` | Runs a command in a throwaway container made from the image (built first, quick when cached): as your own user, with `HOME=/tmp`, the project directory mounted at the same path as on the host (the env prefixes and build directories have absolute paths in them), and a TTY only when run from a terminal. |
| `apt-packages.txt` | The Ubuntu packages: `[tools]` (for the build machine) and `[libraries]` (development packages for the dist's architecture, as plain names). |
| `apt-packages` | Prints a section of `apt-packages.txt`: `apt-packages tools` or `apt-packages libraries`. The Dockerfile and the dist workflow use it; the workflow appends the runner's architecture to the libraries (`libglib2.0-dev:arm64`). |
| `x86_64-linux-gnu.cmake`, `aarch64-linux-gnu.cmake` | CMake toolchain files for cross-compiling to each architecture with Ubuntu's cross compiler, for the env system's cross mode (`od-fs/build/env/setup --host <triplet>`). |
| `config.site` | Answers for configure checks that cannot run when cross-compiling (FS-UAE 5's, for its Python; FS-UAE 3's recipes do not need any). |

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `DOCKER` | `docker` | The container command (for example `podman`). |
| `FSUAE_LINUX_DOCKER_IMAGE` | `fs-uae-3-linux-build` | The image's tag (FS-UAE 5's is `fs-uae-linux-build`). |
| `FSUAE_LINUX_DOCKER_ARGS` | - | Extra arguments for `docker run`. |
| `FSUAE_DIST_BUILD`, `FSUAE_ENV_DIR` | `.build`, `.build/env` | Passed on, and mounted when outside the project (see `od-fs/build/dist/common.sh` and `od-fs/build/env/scripts/paths.sh`). |
| `FSUAE_DIST_ORIGIN`, `FSUAE_DIST_ENVIRONMENT` | - | Passed on (see `od-fs/build/dist/common.sh`). |

## Without Docker

On Ubuntu 24.04 (as on the GitHub runners), the dist entry script (`od-fs/build/dist/dist`) also runs directly, once the packages in `apt-packages.txt` are installed for the host's architecture: the Linux job of the dist workflow (`.github/workflows/dist.yml`) shows how. On newer systems it works too, but the dist then needs their newer glibc. Cross-compiling needs the other architecture's development packages and cross compiler too, as the image has them.
