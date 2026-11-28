#!/bin/sh
#
# Assemble step of a dist: makes the dist for $HOST_TRIPLET in $FSUAE_DIST_BUILD/dist/$HOST_TRIPLET
# from the build that build.sh made in $FSUAE_DIST_BUILD/build/$HOST_TRIPLET, and archives it in
# $FSUAE_DIST_BUILD/release/<version> (see common.sh). The archive's path is written to
# dist-archive.txt in the build directory. Run by dist.
#
# The dist is FS-UAE 3's plugin folder, as FS-UAE Launcher finds it, with the files of one platform
# (an archive per platform):
#
#   FS-UAE/Plugin.ini, Version.txt, ReadMe.txt   the plugin's name and version, and the README
#   FS-UAE/Licenses/, FS-UAE/Locale/             the licenses, and the translations
#   FS-UAE/<OS>/<arch>/                          the program: fs-uae, fs-uae-device-helper,
#                                                fs-uae.dat, Version.txt and the libraries (Linux:
#                                                the .so files, Windows: the DLLs)
#
# where <OS>/<arch> is Linux/x86-64, Linux/ARM64 or Windows/x86-64. Its archive is
# FS-UAE_<version>_<OS>_<arch>.tar.xz (Linux) or .zip (Windows). The macOS dist is FS-UAE.app (with
# its libraries in Contents/Frameworks) on a .dmg, FS-UAE_<version>_macOS_<arch>.dmg.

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

# The OS and architecture names in the plugin folder and the archive name (dist_os_arch in
# common.sh).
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

# Writes a text file with Windows line endings (as all the plugin's text files have).
text_file() {
    printf '%s\n' "$2" > "$1"
    unix2dos -q "$1"
}

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "MACOS" ]; then

APP_PARENT_DIR="$DIST_DIR"
APP_DIR="$APP_PARENT_DIR/FS-UAE.app"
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
macos_codesign --deep "$@" --force --verify --verbose --sign "$IDENTITY" FS-UAE.app
codesign --verify --deep --strict --verbose=2 FS-UAE.app

echo
echo "If the following step fails, you might have to go into macOS System Settings and enable"
echo "the App Management permission for your terminal."
echo
rm -f FS-UAE.dmg
# The .dmg has the app and a link to Applications (see macos/settings.py).
dmgbuild -s "$PROJECT_DIR/od-fs/build/dist/macos/settings.py" -D app=FS-UAE.app "FS-UAE" FS-UAE.dmg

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

PLUGIN_DIR="$DIST_DIR/FS-UAE"
BIN_DIR="$PLUGIN_DIR/$OS_NAME/$ARCH_NAME"
mkdir -p "$BIN_DIR"

cp "$BUILD_DIR/fs-uae$EXE" "$BUILD_DIR/fs-uae-device-helper$EXE" "$BUILD_DIR/fs-uae.dat" \
    "$BIN_DIR/"
$STRIP "$BIN_DIR/fs-uae$EXE" "$BIN_DIR/fs-uae-device-helper$EXE"

mkdir -p "$PLUGIN_DIR/Locale"
cp -a "$BUILD_DIR/share/locale"/* "$PLUGIN_DIR/Locale/"
cp -a "$PROJECT_DIR/licenses" "$PLUGIN_DIR/Licenses"
cp "$PROJECT_DIR/README" "$PLUGIN_DIR/ReadMe.txt"
unix2dos -q "$PLUGIN_DIR/ReadMe.txt"
text_file "$PLUGIN_DIR/Plugin.ini" "[plugin]
name = FS-UAE
version = $VERSION"
text_file "$PLUGIN_DIR/Version.txt" "$VERSION"
text_file "$BIN_DIR/Version.txt" "$VERSION"

fi

# --------------------------------------------------------------------------------------------------

if [ "$OS" = "WINDOWS" ]; then

# Run by od-fs/build/windows/crossbuild/dist, which sets MINGW_PREFIX to the quasi-msys2 MinGW
# prefix. Copies the MinGW DLLs that the executables need (found with objdump, so the list follows
# MSYS2 package changes such as DLL renames).
MINGW_PREFIX="${MINGW_PREFIX:-/mingw64}"
# (--no-python: FS-UAE 3 has no Python, though the MinGW prefix has it, as a dependency of GLib.)
python3 "$PROJECT_DIR/od-fs/build/windows/copy-windows-dlls.py" --no-python "$MINGW_PREFIX" \
    "$BIN_DIR" "$BIN_DIR/fs-uae.exe" "$BIN_DIR/fs-uae-device-helper.exe"
$STRIP "$BIN_DIR"/*.dll

OUT_DIR="$DIST_BUILD_DIR/release/$VERSION"
mkdir -p "$OUT_DIR"
DIST_FILE=FS-UAE_${VERSION}_${OS_ARCH}.zip
cd "$DIST_DIR"
rm -f "$OUT_DIR/$DIST_FILE"
zip -r -9 "$OUT_DIR/$DIST_FILE" FS-UAE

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
    "$BIN_DIR" "$BIN_DIR/fs-uae" "$BIN_DIR/fs-uae-device-helper"

# The bundled libraries: the .so files next to the executables.
BUNDLED_LIBRARIES="$(find "$BIN_DIR" -maxdepth 1 -type f -name '*.so*' | sort)"

# Some shared objects are marked as executable, some are not - normalize this
# shellcheck disable=SC2086 # The file names have no spaces (sonames).
chmod a-x $BUNDLED_LIBRARIES

# shellcheck disable=SC2086 # As above.
$STRIP $BUNDLED_LIBRARIES

# The rpaths find the bundled libraries next to the executables; they also replace the RUNPATH into
# the env prefix that the executables get from sdl2.pc. The dist check checks them.
patchelf --set-rpath "\$ORIGIN" "$BIN_DIR/fs-uae" "$BIN_DIR/fs-uae-device-helper"
# shellcheck disable=SC2086 # As above.
patchelf --set-rpath "\$ORIGIN" $BUNDLED_LIBRARIES

OUT_DIR="$DIST_BUILD_DIR/release/$VERSION"
mkdir -p "$OUT_DIR"
DIST_FILE=FS-UAE_${VERSION}_${OS_ARCH}.tar.xz
cd "$DIST_DIR"
rm -f "$OUT_DIR/$DIST_FILE"
tar Jcvf "$OUT_DIR/$DIST_FILE" FS-UAE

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
