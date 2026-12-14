# Copyright © 2011–2026 Frode Solheim <frode@fs-uae.net>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

%define fsbuild_version 3.3.0
# The version with "-" (fsbuild_version has "~" for it), and the tag of the GitHub release that has
# the source tarball ("dev" for a development version); make dist writes all three.
%define fsbuild_unmangled_version 3.3.0
%define fsbuild_release_tag v3.3.0

%define name fs-uae-3
%define version %{fsbuild_version}
%define unmangled_version %{fsbuild_unmangled_version}
%define release 1%{?dist}

%undefine _hardened_build

Summary: Amiga emulator with on-screen GUI and online play support (FS-UAE 3)
Name: %{name}
Version: %{version}
Release: %{release}
URL: http://fs-uae.net/
# The source tarball in the GitHub release, which OBS's download_files service fetches (see
# od-fs/build/dist/obs/obs-files.sh).
Source0: https://github.com/FrodeSolheim/fs-uae-3/releases/download/%{fsbuild_release_tag}/fs-uae-%{unmangled_version}.tar.xz
License: GPL-2.0+ AND Zlib
Group: System/Emulators/Other
%if 0%{?suse_version}
%else
# For joystick support in Fedora
Requires: kernel-modules-extra
%endif
%if 0%{?suse_version}
BuildRequires: fdupes
%endif
BuildRequires: gcc-c++
BuildRequires: hicolor-icon-theme
BuildRequires: libpng-devel
BuildRequires: libXi-devel
BuildRequires: libXtst-devel
BuildRequires: pkgconfig(gl)
BuildRequires: pkgconfig(glew)
BuildRequires: pkgconfig(glib-2.0)
BuildRequires: pkgconfig(glu)
BuildRequires: pkgconfig(gthread-2.0)
BuildRequires: pkgconfig(openal)
BuildRequires: pkgconfig(sdl2)
BuildRequires: pkgconfig(x11)
BuildRequires: pkgconfig(zlib)
# BuildRequires: pkgconfig(freetype2)
BuildRequires: zip

%description
FS-UAE is an Amiga emulator for Windows, Linux and Mac OS X
based on UAE/WinUAE, with a focus on emulating games.

Features include emulation of Amiga 500, 1200, 4000, CD32
and CDTV, perfectly smooth scrolling on 50Hz displays, support
for floppy images in ADF and IPF formats, CD-ROM images in ISO
or BIN/CUE format, mounting folders on your computer as Amiga
hard drives, support for Picasso 96 drivers for high-color and
high-resolution Workbench displays, and more.

A unique feature is support for cross-platform online play. You
can now play Amiga games against (or with) friends over the
Internet.

The emulator uses the latest Amiga emulation code from the
WinUAE project and requires a moderately fast computer with
accelerated graphics (OpenGL) to work. A game pad or joystick is
recommended, but not required (FS-UAE can emulate a joystick
using the cursor keys and right ctrl/alt keys).

%package -n fs-uae
Summary: Amiga emulator (the fs-uae command, a link to fs-uae-3)
BuildArch: noarch
Requires: %{name} = %{version}-%{release}

%description -n fs-uae
This package provides the fs-uae command for the recommended version of
FS-UAE, currently FS-UAE 3 (a link to fs-uae-3).

%prep
%setup -n fs-uae-%{unmangled_version}

%build
# Installed as fs-uae-3 (with its share folder, desktop file, icon, MIME file and translations
# named so too), beside FS-UAE 5; the fs-uae package links fs-uae to it.
# The origin is official only in the maintainer's OBS project, which OBS names in the DISTURL.
%configure --with-libmpeg2=builtin --program-suffix=-3 \
    FSUAE_BUILD_ORIGIN="$(sh od-fs/build/dist/obs/obs-origin.sh '%{?disturl}')" \
    FSUAE_BUILD_ENVIRONMENT="$(sh od-fs/build/dist/obs/obs-origin.sh --build-environment '%{?disturl}')"
make %{?_smp_mflags}

%install
%make_install docdir='%{_defaultdocdir}/fs-uae-3/'
ln -s fs-uae-3 %{buildroot}%{_bindir}/fs-uae
%find_lang %{name}
%if 0%{?suse_version}
%fdupes %{buildroot}%{_datadir}/fs-uae-3/
%endif

%if 0%{?suse_version}
%post
%icon_theme_cache_post

%postun
%icon_theme_cache_postun
%endif

%files -f %{name}.lang
%defattr(0644,root,root,0755)
%attr(0755,root,root) %{_bindir}/fs-uae-3
%attr(0755,root,root) %{_bindir}/fs-uae-device-helper-3
%{_datadir}/fs-uae-3/
%{_defaultdocdir}/fs-uae-3/
%{_datadir}/applications/fs-uae-3.desktop
%{_datadir}/icons/*/*/*/*
%{_datadir}/mime/packages/fs-uae-3.xml

%files -n fs-uae
%{_bindir}/fs-uae

%changelog
