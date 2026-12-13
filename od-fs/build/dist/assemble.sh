#!/bin/sh
#
# Assemble step of a dist: makes the dist for $HOST_TRIPLET in $FSUAE_DIST_BUILD/dist/$HOST_TRIPLET
# from the build that build.sh made in $FSUAE_DIST_BUILD/build/$HOST_TRIPLET, and archives it in
# $FSUAE_DIST_BUILD/release/<version> (see common.sh). The archive's path is written to
# dist-archive.txt in the build directory. Run by dist.
#
# The Linux and Windows dists have the flat layout of FS-UAE 5 and FS-UAE Launcher, with the files of
# one platform (an archive per platform), and, as theirs, no top folder in the archive:
#
#   FS-UAE-3(.exe)        the proxy, which starts Libs/<triplet>/fs-uae-3(.exe)
#   FS-UAE-3.txt          the readme (dist/FS-UAE-3.txt)
#   Licenses/, Locale/    the licenses, and the translations
#   Libs/<triplet>/       the program: fs-uae-3(.exe) (the built fs-uae, renamed),
#                         fs-uae-device-helper(.exe), fs-uae.dat and the libraries (Linux: the .so
#                         files, Windows: the DLLs)
#
# The proxy and the readme are named FS-UAE-3, so that they are not mistaken for FS-UAE 5's
# (FS-UAE(.exe), README.txt), which FS-UAE Suite installs in the same folder. Unpacking it and
# FS-UAE Launcher's dist into one folder puts the two programs side by side, as FS-UAE Suite does,
# and FS-UAE Launcher finds fs-uae-3 there. Both real executables are two folders
# down, so FS-UAE 3 still finds ../../Locale. Its archive is FS-UAE_<version>_<OS>_<arch>.tar.xz
# (Linux) or .zip (Windows). The macOS dist is FS-UAE 3.app (with its libraries in
# Contents/Frameworks; named so as not to clash with FS-UAE 5's FS-UAE.app in Applications) on a
# .dmg, FS-UAE_<version>_macOS_<arch>.dmg.

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/../../.." && pwd)"
echo "PROJECT_DIR: $PROJECT_DIR"
. "$PROJECT_DIR/od-fs/build/dist/common.sh"
cd "$PROJECT_DIR"

if [ -z "$HOST_TRIPLET" ]; then
    echo "Error: HOST_TRIPLET is not set; make the dist with od-fs/build/dist/dist" >&2
    exit 1
fi

BUILD_DIR="$DIST_BUILD_DIR/build/$HOST_TRIPLET"
echo "BUILD_DIR: $BUILD_DIR"

DIST_DIR="$DIST_BUILD_DIR/dist/$HOST_TRIPLET"
echo "DIST_DIR: $DIST_DIR"

# The triplet the build was configured for (and shows in its build header) must be the one the
# dist is made for.
check_configured_triplet "$BUILD_DIR"

# Some dist scripts specify the strip command (e.g. for macOS, which has no <triplet>-strip).
if [ -z "$STRIP" ]; then
    STRIP=$HOST_TRIPLET-strip
fi

# The OS and architecture names in the archive name (dist_os_arch in common.sh).
OS_ARCH="$(dist_os_arch "$HOST_TRIPLET")"
OS_NAME="${OS_ARCH%_*}"
ARCH_NAME="${OS_ARCH#*_}"
case "$OS_NAME" in
    macOS) OS=MACOS ;;
    Windows) OS=WINDOWS ;;
    Linux) OS=LINUX ;;
esac
echo "Building for OS: $OS ($OS_NAME $ARCH_NAME)"
echo "HOST_TRIPLET:    $HOST_TRIPLET"

if [ "$OS" = "WINDOWS" ]; then
    EXE=.exe
else
    EXE=
fi

# The version the build was configured with (FSUAE_VERSION, see build.sh), which the archive is
# named for.
VERSION=$(sed -n 's/^FSUAE_VERSION *= *//p' "$BUILD_DIR/Makefile")
if [ -z "$VERSION" ]; then
    echo "Error: no FSUAE_VERSION in $BUILD_DIR/Makefile" >&2
    exit 1
fi
echo "FS-UAE version $VERSION"

rm -Rf "$DIST_DIR"
mkdir -p "$DIST_DIR"

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "MACOS" ]; then

APP_PARENT_DIR="$DIST_DIR"
APP_NAME="FS-UAE 3.app"
APP_DIR="$APP_PARENT_DIR/$APP_NAME"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
FRAMEWORKS_DIR="$CONTENTS_DIR/Frameworks"
RESOURCES_DIR="$CONTENTS_DIR/Resources"

mkdir -p "$MACOS_DIR" "$FRAMEWORKS_DIR" "$RESOURCES_DIR"
cp "$BUILD_DIR/dist/macos/Info.plist" "$CONTENTS_DIR/"
cp "$PROJECT_DIR/dist/macos/PkgInfo" "$CONTENTS_DIR/"
cp "$BUILD_DIR/fs-uae" "$BUILD_DIR/fs-uae-device-helper" "$MACOS_DIR/"
cp "$BUILD_DIR/fs-uae.dat" "$RESOURCES_DIR/"
mkdir -p "$RESOURCES_DIR/fs-uae"
touch "$RESOURCES_DIR/fs-uae/share-dir"
cp -pPR "$BUILD_DIR/share/locale" "$RESOURCES_DIR/"
cp "$PROJECT_DIR/dist/macos/fs-uae.icns" "$PROJECT_DIR/dist/macos/fs-uae-config.icns" \
    "$RESOURCES_DIR/"

$STRIP "$MACOS_DIR/fs-uae" "$MACOS_DIR/fs-uae-device-helper"

# Copies the libraries from the env prefix into Contents/Frameworks and points the executables at
# them.
python3 "$PROJECT_DIR/od-fs/build/scripts/standalone.py" "$APP_PARENT_DIR"

cd "$APP_PARENT_DIR"

# Signed with the Developer ID certificate and notarized when the credentials are there (see
# macos_signing_check in common.sh). Otherwise the app is signed ad hoc (no certificate), since
# arm64 Macs do not run code without a valid signature, and the .dmg is not signed or notarized.
# The positional parameters are the app's extra codesign options.
macos_signing_check
if [ "$MACOS_SIGNING" = 1 ]; then
    IDENTITY="$(macos_signing_identity)"
    ENTITLEMENTS="$PROJECT_DIR/dist/macos/Entitlements.plist"
    set -- --options runtime --entitlements "$ENTITLEMENTS"
else
    # Ad hoc ("-"), without the hardened runtime: with it, library validation would refuse the
    # bundled libraries, which have no team ID when signed ad hoc.
    # REVIEW: Not run on a Mac yet: check that the unsigned app starts on arm64 and x86_64.
    IDENTITY="-"
    set --
fi

# (macos_codesign: codesign with the identity from FSUAE_MACOS_KEYCHAIN when it is set, see
# common.sh.)
macos_codesign --deep "$@" --force --verify --verbose --sign "$IDENTITY" "$APP_NAME"
codesign --verify --deep --strict --verbose=2 "$APP_NAME"

echo
echo "If the following step fails, you might have to go into macOS System Settings and enable"
echo "the App Management permission for your terminal."
echo
rm -f FS-UAE.dmg
# The .dmg has the app and a link to Applications (see macos/settings.py).
dmgbuild -s "$PROJECT_DIR/od-fs/build/dist/macos/settings.py" -D app="$APP_NAME" "FS-UAE 3" FS-UAE.dmg

if [ "$MACOS_SIGNING" = 1 ]; then

macos_codesign --force --sign "$IDENTITY" "FS-UAE.dmg"
codesign --verify --verbose=2 "FS-UAE.dmg"

# Submit with JSON output, so the log below is fetched for this submission (by its ID). A rejected
# submission may make notarytool exit with an error, so carry on and fetch the log first.
NOTARY_JSON=$(xcrun notarytool submit --apple-id "$NOTARYTOOL_APPLE_ID" \
    --password "$NOTARYTOOL_PASSWORD" --team-id "$NOTARYTOOL_TEAM_ID" \
    --wait --output-format json FS-UAE.dmg) || true
echo "$NOTARY_JSON"

# Prints a field from the notarytool JSON output (the last line that is a JSON object).
notary_field() {
    printf '%s\n' "$NOTARY_JSON" | python3 -c '
import json, sys
for line in reversed(sys.stdin.read().splitlines()):
    try:
        data = json.loads(line)
    except ValueError:
        continue
    if isinstance(data, dict):
        print(data.get(sys.argv[1], ""))
        break
' "$1"
}

NOTARY_ID=$(notary_field id)
NOTARY_STATUS=$(notary_field status)
if [ -z "$NOTARY_ID" ]; then
    echo "Notarization failed: no submission ID in the notarytool output"
    exit 1
fi
echo "Notarization submission $NOTARY_ID: $NOTARY_STATUS"

xcrun notarytool log "$NOTARY_ID" \
    --apple-id "$NOTARYTOOL_APPLE_ID" --password "$NOTARYTOOL_PASSWORD" \
    --team-id "$NOTARYTOOL_TEAM_ID" > notarization-log.json

if [ "$NOTARY_STATUS" != "Accepted" ]; then
    echo "Notarization failed ($NOTARY_STATUS), see $(pwd)/notarization-log.json"
    exit 1
fi

xcrun stapler staple FS-UAE.dmg
xcrun stapler validate FS-UAE.dmg

fi

OUT_DIR="$DIST_BUILD_DIR/release/$VERSION"
mkdir -p "$OUT_DIR"
DIST_FILE=FS-UAE_${VERSION}_${OS_ARCH}.dmg
mv "$APP_PARENT_DIR/FS-UAE.dmg" "$OUT_DIR/$DIST_FILE"

fi

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "LINUX" ] || [ "$OS" = "WINDOWS" ]; then

BIN_DIR="$DIST_DIR/Libs/$HOST_TRIPLET"
mkdir -p "$BIN_DIR"

# The executable is fs-uae-3, so that it is not mistaken for FS-UAE 5's (FS-UAE Launcher looks for
# fs-uae-3 first, then fs-uae). fs-uae-device-helper and fs-uae.dat keep their names.
cp "$BUILD_DIR/fs-uae$EXE" "$BIN_DIR/fs-uae-3$EXE"
cp "$BUILD_DIR/fs-uae-device-helper$EXE" "$BUILD_DIR/fs-uae.dat" "$BIN_DIR/"
$STRIP "$BIN_DIR/fs-uae-3$EXE" "$BIN_DIR/fs-uae-device-helper$EXE"

mkdir -p "$DIST_DIR/Locale"
cp -a "$BUILD_DIR/share/locale"/* "$DIST_DIR/Locale/"
cp -a "$PROJECT_DIR/licenses" "$DIST_DIR/Licenses"
# The readme, named after the program (FS-UAE Launcher's is Launcher.txt), with Windows line endings
# on Windows.
cp "$PROJECT_DIR/dist/FS-UAE-3.txt" "$DIST_DIR/FS-UAE-3.txt"
if [ "$OS" = "WINDOWS" ]; then
    unix2dos -q "$DIST_DIR/FS-UAE-3.txt"
fi

fi

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "WINDOWS" ]; then

# Run by od-fs/build/windows/crossbuild/dist, which sets MINGW_PREFIX to the quasi-msys2 MinGW
# prefix. Copies the MinGW DLLs that the executables need (found with objdump, so the list follows
# MSYS2 package changes such as DLL renames).
MINGW_PREFIX="${MINGW_PREFIX:-/mingw64}"
# (--no-python: FS-UAE 3 has no Python, though the MinGW prefix has it, as a dependency of GLib.)
# The DLLs are copied as they are, not stripped, as FS-UAE 5's dist does: FS-UAE Suite installs both
# in one folder, where the DLLs both have must be identical (stripping writes the time into them).
python3 "$PROJECT_DIR/od-fs/build/windows/copy-windows-dlls.py" --no-python "$MINGW_PREFIX" \
    "$BIN_DIR" "$BIN_DIR/fs-uae-3.exe" "$BIN_DIR/fs-uae-device-helper.exe"

# The proxy (dist/windows/proxy.c), with the cross-build's compiler (CC) and windres (WINDRES), set
# by its environment (see od-fs/build/windows/crossbuild/common.sh).
PROXY_RES="$BUILD_DIR/proxy-res.o"
"${WINDRES:-$HOST_TRIPLET-windres}" -I "$PROJECT_DIR/icon" -i "$PROJECT_DIR/dist/windows/proxy.rc" \
    -o "$PROXY_RES"
# shellcheck disable=SC2086 # CC may be a command with options.
${CC:-$HOST_TRIPLET-gcc} -Os -DUNICODE -D_UNICODE -mwindows -static -o "$DIST_DIR/FS-UAE-3.exe" \
    "$PROJECT_DIR/dist/windows/proxy.c" "$PROXY_RES" -lshlwapi
$STRIP "$DIST_DIR/FS-UAE-3.exe"

OUT_DIR="$DIST_BUILD_DIR/release/$VERSION"
mkdir -p "$OUT_DIR"
DIST_FILE=FS-UAE_${VERSION}_${OS_ARCH}.zip
cd "$DIST_DIR"
rm -f "$OUT_DIR/$DIST_FILE"
# shellcheck disable=SC2035 # The dist's files have no leading dashes.
zip -r -9 "$OUT_DIR/$DIST_FILE" *

fi

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "LINUX" ]; then

# The libraries the executables need, directly or through other libraries, found by walking their
# dependencies (linux_libs.py, which reads the ELF files without running them): SDL2 and OpenAL Soft
# from the env prefix, the others from the system (Ubuntu 24.04), except those on its exclusion
# list, which must come from the user's system (glibc, libstdc++, GL, X11, audio and so on). It
# fails if a needed library is in neither.
python3 "$PROJECT_DIR/od-fs/build/dist/linux_libs.py" \
    --search-dir "$BUILD_ENV_PREFIX/lib" \
    --search-dir "/usr/lib/$HOST_TRIPLET" \
    --search-dir "/lib/$HOST_TRIPLET" \
    "$BIN_DIR" "$BIN_DIR/fs-uae-3" "$BIN_DIR/fs-uae-device-helper"

# The bundled libraries: the .so files next to the executables.
BUNDLED_LIBRARIES="$(find "$BIN_DIR" -maxdepth 1 -type f -name '*.so*' | sort)"

# Some shared objects are marked as executable, some are not - normalize this
# shellcheck disable=SC2086 # The file names have no spaces (sonames).
chmod a-x $BUNDLED_LIBRARIES

# shellcheck disable=SC2086 # As above.
$STRIP $BUNDLED_LIBRARIES

# The rpaths find the bundled libraries next to the executables; they also replace the RUNPATH into
# the env prefix that the executables get from sdl2.pc. The dist check checks them.
patchelf --set-rpath "\$ORIGIN" "$BIN_DIR/fs-uae-3" "$BIN_DIR/fs-uae-device-helper"
# shellcheck disable=SC2086 # As above.
patchelf --set-rpath "\$ORIGIN" $BUNDLED_LIBRARIES

# The proxy (dist/linux/proxy.c), with the compiler for the triplet (CC, or <triplet>-gcc, as dist
# requires for cross-compiling), static and not PIE (see proxy.c).
# shellcheck disable=SC2086 # CC may be a command with options.
${CC:-$HOST_TRIPLET-gcc} -Os -s -static -no-pie -DTRIPLET="\"$HOST_TRIPLET\"" \
    -o "$DIST_DIR/FS-UAE-3" "$PROJECT_DIR/dist/linux/proxy.c"

OUT_DIR="$DIST_BUILD_DIR/release/$VERSION"
mkdir -p "$OUT_DIR"
DIST_FILE=FS-UAE_${VERSION}_${OS_ARCH}.tar.xz
cd "$DIST_DIR"
rm -f "$OUT_DIR/$DIST_FILE"
# shellcheck disable=SC2035 # The dist's files have no leading dashes.
tar Jcvf "$OUT_DIR/$DIST_FILE" *

fi

# --------------------------------------------------------------------------------------------------

echo
echo "Created $OUT_DIR/$DIST_FILE"
# For dist, which runs the dist check on it.
echo "$OUT_DIR/$DIST_FILE" > "$BUILD_DIR/dist-archive.txt"
# For dist, which checks the signature: "signed" when signed with the Developer ID certificate (and
# notarized), otherwise "unsigned". Only macOS dists are signed.
if [ "$OS" = "MACOS" ] && [ "$MACOS_SIGNING" = 1 ]; then
    echo signed > "$BUILD_DIR/dist-signing.txt"
else
    echo unsigned > "$BUILD_DIR/dist-signing.txt"
fi
echo
