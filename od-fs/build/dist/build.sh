#!/bin/sh
#
# Build step of a dist: configures FS-UAE for $HOST_TRIPLET and builds it from scratch in
# $FSUAE_DIST_BUILD/build/$HOST_TRIPLET (see common.sh), with the version $FSUAE_DIST_VERSION,
# origin $FSUAE_DIST_ORIGIN, commit $FSUAE_DIST_COMMIT and build environment
# $FSUAE_DIST_ENVIRONMENT (set by dist). assemble.sh then makes the dist from that build. Arguments
# are passed to make (default: -j<number of CPUs>). Run by dist.
#
# FS-UAE 3's build runs code generators that it builds first (the gen/ sources: the CPU emulation,
# the blitter and the line-to-screen functions, from src/gencpu.cpp and the others). When
# cross-compiling (Linux for another architecture, and Windows), they cannot run, so they are built
# and run natively first, in $FSUAE_DIST_BUILD/build/codegen-<build triplet> (configured for the
# build machine, with its compiler and libraries: for Linux the env prefix in $CODEGEN_RUN, set by
# dist, and for Windows the build machine's packages, see od-fs/build/windows/crossbuild), and
# their output is copied into the build directory, which is configured with --disable-codegen.
# The generated code does not depend on the machine the generators run on (only some comments do,
# on whether char is signed). A Mac makes the x86_64 dist with its generators running under
# Rosetta, so it needs no native step.

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
echo "PROJECT_DIR: $PROJECT_DIR"
. "$PROJECT_DIR/od-fs/build/dist/common.sh"
. "$PROJECT_DIR/od-fs/build/triplet.sh"
cd "$PROJECT_DIR"

BUILD_DIR="$DIST_BUILD_DIR/build/$HOST_TRIPLET"
echo "BUILD_DIR: $BUILD_DIR"

# The version the program shows (see dist and version.py).
if [ -z "$FSUAE_DIST_VERSION" ]; then
    echo "Error: FSUAE_DIST_VERSION is not set; make the dist with od-fs/build/dist/dist" >&2
    exit 1
fi

if [ "$(uname -s)" = "Darwin" ]; then
NPROC=$(sysctl -n hw.ncpu)
else
NPROC=$(nproc)
fi

if [ $# -eq 0 ]; then
    set -- -j"$NPROC"
fi

# The generated sources (see above), as the Makefile names them; gencpu and gencomp write the
# other files next to the ones named here.
GENERATED="gen/cpudefs.cpp gen/cpuemu_0.cpp gen/compemu.cpp gen/blit.h gen/blitfunc.cpp \
gen/blitfunc.h gen/blittable.cpp gen/linetoscr.cpp"

CONFIGURE_ARGS=""
case "$HOST_TRIPLET" in
    *-apple-darwin) CROSS=0 ;;
    *)
        if [ "$HOST_TRIPLET" != "$(host_triplet)" ]; then
            CROSS=1
        else
            CROSS=0
        fi
        ;;
esac

if [ "$CROSS" = 1 ]; then
    CODEGEN_DIR="$DIST_BUILD_DIR/build/codegen-$(host_triplet)"
    echo
    echo "Running the code generators natively in $CODEGEN_DIR"
    rm -Rf "$CODEGEN_DIR"
    mkdir -p "$CODEGEN_DIR"
    # A clean environment, without the cross-compiling one (CC, PKG_CONFIG_* and so on), with the
    # build machine's env prefix (Linux) when there is one.
    (
        cd "$CODEGEN_DIR"
        env -i HOME="${HOME:-/tmp}" PATH="/usr/local/bin:/usr/bin:/bin" \
            ${CODEGEN_RUN:+"$CODEGEN_RUN"} "$PROJECT_DIR/configure" FSUAE_VERSION="$FSUAE_DIST_VERSION" \
            > configure.log 2>&1 || {
            tail -n 30 configure.log >&2
            echo "Error: could not configure the native build for the code generators" \
                "(see $CODEGEN_DIR/configure.log)" >&2
            exit 1
        }
        # shellcheck disable=SC2086 # The list of files.
        env -i HOME="${HOME:-/tmp}" PATH="/usr/local/bin:/usr/bin:/bin" \
            ${CODEGEN_RUN:+"$CODEGEN_RUN"} make "$@" $GENERATED
    )
    CONFIGURE_ARGS="--disable-codegen"
fi

rm -Rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

if [ "$CROSS" = 1 ]; then
    mkdir -p gen
    cp "$CODEGEN_DIR"/gen/*.cpp "$CODEGEN_DIR"/gen/*.h gen/
fi

# shellcheck disable=SC2086 # CONFIGURE_ARGS is one option or none.
"$PROJECT_DIR/configure" --host=$HOST_TRIPLET $CONFIGURE_ARGS \
    FSUAE_VERSION="$FSUAE_DIST_VERSION" FSUAE_BUILD_ORIGIN="${FSUAE_DIST_ORIGIN:-}" \
    FSUAE_BUILD_COMMIT="${FSUAE_DIST_COMMIT:-}" \
    FSUAE_BUILD_ENVIRONMENT="${FSUAE_DIST_ENVIRONMENT:-}"

# Checked here, before the build, and again by assemble.sh.
check_configured_triplet "$BUILD_DIR"

make "$@"
