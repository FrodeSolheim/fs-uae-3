#!/bin/sh
#
# Makes the Debian source package (deb-src.sh) and copies it, with the RPM spec for the same
# package version, into the local checkout of the OBS package home:FrodeSolheim/fs-uae-3, which
# builds the packages fs-uae-3 and fs-uae (see od-fs/build/dist/README.md, "OBS packages").

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/../../../.." && pwd)"
. "$PROJECT_DIR/od-fs/build/dist/common.sh"
cd "$PROJECT_DIR"

od-fs/build/dist/obs/deb-src.sh

cd "$DIST_BUILD_DIR/deb"
PACKAGE_VERSION=$(cat package-version.txt)

OBS_PROJECT="home:FrodeSolheim"
OBS_PACKAGE_DIR=~/obs/"$OBS_PROJECT"/fs-uae-3

if [ ! -d "$OBS_PACKAGE_DIR" ]; then
    echo "Error: no checkout of the OBS package in $OBS_PACKAGE_DIR (osc checkout)" >&2
    exit 1
fi
rm -f "$OBS_PACKAGE_DIR"/*
cp "fs-uae-3_$PACKAGE_VERSION-0.debian.tar.xz" "$OBS_PACKAGE_DIR"/
cp "fs-uae-3_$PACKAGE_VERSION-0.dsc" "$OBS_PACKAGE_DIR"/
cp "fs-uae-3_$PACKAGE_VERSION.orig.tar.xz" "$OBS_PACKAGE_DIR"/
cp fs-uae-3.spec obs-origin.sh "$OBS_PACKAGE_DIR"/

echo "Now you can:"
echo ""
echo "cd \"$OBS_PACKAGE_DIR\""
echo "osc addremove . && EDITOR=nano osc commit -m Updated"
echo ""
