---
layout: docs
redirect_from:
  - /docs/portable/
title: Portable mode
---

# Portable mode

FS-UAE includes a portable mode where it can be completely self-contained within a single directory structure.

FS-UAE runs in portable mode when there is a file named `Portable.ini` in the folder of the FS-UAE executable or in any folder above it; the closest one counts, and its contents do not matter. The folder `Portable.ini` is in is the base directory, with the usual folders in it (see [Paths and directories](paths-and-directories.md)), unless the [base_dir] option or the `FS_UAE_BASE_DIR` environment variable chooses another one. FS-UAE Launcher in the same portable directory uses it too.

Since any `Portable.ini` counts, also one in a folder above FS-UAE, a `Portable.ini` that another program put there (at the top of a USB drive, say) turns portable mode on, with that folder as the base directory. Remove it, or move FS-UAE out from under it, if that is not what you want.

## Upgrading

You can generally upgrade to a new version by simple extracting the new version on top of the old one.

FIXME: Write about old files being left around, how to clean up, and/or how to upgrade "cleanly".

## Mixed Host OS support

You can combine the portable versions for all supported operating systems and CPU architectures. Just extract every portable version (the ones you want) on top of each other.

It is important that when you upgrade to a new version, that you upgrade every portable version you are using at the same time, since some files are shared.

## Temporary files

The portable version will still store temporary files in the system-provided temp directory. This is the only exception where FS-UAE (Launcher) writes files outside the portable directory (except also if you specifically use floppy / HD media from outside the portable directory of course).
