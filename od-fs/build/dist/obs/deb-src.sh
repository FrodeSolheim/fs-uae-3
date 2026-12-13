#!/bin/sh
#
# Makes the Debian source package of fs-uae-3 for OBS in $FSUAE_DIST_BUILD/deb (see ../common.sh),
# from the source tarball (make dist), for the version configure takes from git (see configure.ac):
# the release version for a commit tagged v<version>, otherwise a development version. The package
# version is that version with "~" for "-" (3.3.0~dev.<date>T<time>+g<hash>), so that a development
# version sorts before its release in dpkg and RPM; make dist writes it into the tarball's
# debian/changelog and fs-uae-3.spec, and it is written to package-version.txt here, for obs.sh.
# The source package fs-uae-3 builds the packages fs-uae-3 (FS-UAE 3, installed as fs-uae-3) and
# fs-uae (the fs-uae command, a link to fs-uae-3). Fails when configure could not make the version
# from git (no git, or a wrong tag).

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/../../../.." && pwd)"
. "$PROJECT_DIR/od-fs/build/dist/common.sh"
cd "$PROJECT_DIR"

./bootstrap

rm -Rf "$DIST_BUILD_DIR/deb"
mkdir -p "$DIST_BUILD_DIR/deb"
cd "$DIST_BUILD_DIR/deb"

"$PROJECT_DIR"/configure
make dist

# The version make dist named the tarball for (FSUAE_VERSION, see configure.ac), and the package
# version made from it.
VERSION=$(sed -n 's/^FSUAE_VERSION *= *//p' Makefile)
if [ "$(sed -n 's/^FSUAE_VERSION_FROM_GIT *= *//p' Makefile)" != yes ]; then
    echo "Error: configure could not make the version from git (see its warning)" >&2
    exit 1
fi
PACKAGE_VERSION=$(echo "$VERSION" | tr - '~')
echo "$PACKAGE_VERSION" > package-version.txt

# The tarball has fs-uae-<version>/; the source package wants fs-uae-3_<package version>.orig.tar.xz,
# and the spec's %setup fs-uae-3-<package version>/.
tar xf "fs-uae-$VERSION.tar.xz"
rm "fs-uae-$VERSION.tar.xz"
mv "fs-uae-$VERSION" "fs-uae-3-$PACKAGE_VERSION"
tar cfJ "fs-uae-3_$PACKAGE_VERSION.orig.tar.xz" "fs-uae-3-$PACKAGE_VERSION"

cd "fs-uae-3-$PACKAGE_VERSION"
# The origin of the package builds (debian/rules), in the Debian source package only.
cp "$PROJECT_DIR/od-fs/build/dist/obs/obs-origin.sh" debian/
dpkg-buildpackage -S -us -uc
cd ..
cp "fs-uae-3-$PACKAGE_VERSION/fs-uae-3.spec" fs-uae-3.spec
cp "$PROJECT_DIR/od-fs/build/dist/obs/obs-origin.sh" obs-origin.sh
rm -Rf "fs-uae-3-$PACKAGE_VERSION"
