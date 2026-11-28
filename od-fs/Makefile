# The dist targets, as in FS-UAE 5 (make -C od-fs <target>). Development builds of FS-UAE 3 use
# the autotools build at the top of the tree (./bootstrap, ./configure, make).

UNAME_M = $(shell uname -m)
UNAME_S = $(shell uname -s)

ifeq ($(UNAME_S),Darwin)
OS = MACOS
else
OS = OTHER
endif

WINDOWS_DOCKER_RUN = build/windows/crossbuild/docker-run

default:
	@echo "Targets: dist-linux dist-linux-x86_64 dist-linux-aarch64 dist-windows dist-macos" \
		"dist-macos-x86_64 release"

# --------------------------------------------------------------------------------------------------
# Dists, made with the dist entry script (build/dist/dist) in the environment for each platform.
# The scripts write their build, dist and release directories under FSUAE_DIST_BUILD, default
# .build in the project directory (see build/dist/common.sh): the build in <base>/build/<triplet>,
# the dist in <base>/dist/<triplet> and the archive in <base>/release/<version>.

# The Linux and macOS triplets for the host's architecture.
LINUX_TRIPLET = $(UNAME_M:arm64=aarch64)-linux-gnu
MACOS_TRIPLET = $(UNAME_M:aarch64=arm64)-apple-darwin

# The Linux dists, in the multi-arch Ubuntu 24.04 Docker image (build/linux): dist-linux for the
# host's architecture, and dist-linux-x86_64 and dist-linux-aarch64 for either, natively or with the
# cross compiler in the image. The env prefix with SDL2 and OpenAL Soft is set up (or reused) in
# ../.build/env/<triplet> (FSUAE_ENV_DIR).
dist-linux:
	build/linux/docker-run sh build/dist/dist $(LINUX_TRIPLET) $(filter -j%,$(MAKEFLAGS))

dist-linux-x86_64:
	build/linux/docker-run sh build/dist/dist x86_64-linux-gnu $(filter -j%,$(MAKEFLAGS))

dist-linux-aarch64:
	build/linux/docker-run sh build/dist/dist aarch64-linux-gnu $(filter -j%,$(MAKEFLAGS))

# The Windows dist, cross-compiled in the cross-build's Docker image, with the pinned MSYS2
# packages (build/windows/msys2).
dist-windows:
	$(WINDOWS_DOCKER_RUN) dist $(filter -j%,$(MAKEFLAGS))

# The macOS dists, on a Mac, with the env prefix in ../.build/env/<triplet> (FSUAE_ENV_DIR):
# dist-macos for the Mac's architecture, and dist-macos-x86_64 also on an arm64 Mac (with the
# prefix built under Rosetta, and FS-UAE cross-compiled). Signed and notarized when the
# credentials are there (NOTARYTOOL_* and the Developer ID certificate), otherwise unsigned with a
# warning (FSUAE_MACOS_SIGNING, see build/dist/common.sh).
dist-macos:
	sh build/dist/dist $(MACOS_TRIPLET) $(filter -j%,$(MAKEFLAGS))

dist-macos-x86_64:
	sh build/dist/dist x86_64-apple-darwin $(filter -j%,$(MAKEFLAGS))

# --------------------------------------------------------------------------------------------------

# Makes the dists that can be made on this machine: the macOS ones on a Mac, the Linux and Windows
# ones on Linux (see the dist targets above).

ifeq ($(OS),MACOS)
# The x86_64 dist also on an arm64 Mac (an Intel Mac cannot make the arm64 one).
release:
	$(MAKE) dist-macos
ifeq ($(MACOS_TRIPLET),arm64-apple-darwin)
	$(MAKE) dist-macos-x86_64
endif
else
# One after the other (not in parallel with -j).
release:
	$(MAKE) dist-linux
ifeq ($(LINUX_TRIPLET),aarch64-linux-gnu)
	$(MAKE) dist-linux-x86_64
else
	$(MAKE) dist-linux-aarch64
endif
	$(MAKE) dist-windows
endif

.PHONY: default dist-linux dist-linux-aarch64 dist-linux-x86_64 dist-macos dist-macos-x86_64 \
	dist-windows release
