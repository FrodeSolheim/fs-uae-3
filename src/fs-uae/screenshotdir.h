/*
 * The default screenshots directory: FS-UAE in the user's Pictures folder,
 * or <home>/Pictures/FS-UAE when the platform gives no Pictures folder or
 * gives the home directory itself (on Linux, user-dirs.dirs without
 * XDG_PICTURES_DIR, or with "$HOME/", which turns the folder off), so that no
 * ~/FS-UAE is created. FS-UAE 5 and FS-UAE Launcher use the same rule
 * (docs/paths-and-directories.md).
 *
 * GLib only, so that the test driver needs nothing else.
 */

#ifndef FS_UAE_SCREENSHOTDIR_H
#define FS_UAE_SCREENSHOTDIR_H

/* The default screenshots directory from the given Pictures folder and home
 * directory, either of which may be NULL. A Pictures folder that is NULL,
 * empty or relative is none. It is the home directory when the two have the
 * same elements: separators repeated or at the end and "." elements do not
 * count, ".." is kept, and on Windows '/' and '\\' are the same and ASCII
 * letters match without case. Nothing is looked up on disk or created.
 * Returns a path to g_free, or NULL when the home directory is needed and is
 * NULL. */
char *fs_uae_screenshotdir_get_default_for(const char *pictures_dir,
        const char *home_dir, const char *name);

/* The default screenshots directory from GLib's Pictures folder
 * (g_get_user_special_dir) and home directory (g_get_home_dir). */
char *fs_uae_screenshotdir_get_default(void);

#endif /* FS_UAE_SCREENSHOTDIR_H */
