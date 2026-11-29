/*
 * Checks the default screenshots directory's rule (src/fs-uae/screenshotdir.h)
 * on given paths, prints what failed and exits with 0 when everything passed.
 * Built and run by make check (tests/screenshots-dir).
 */

#include <stdio.h>
#include <string.h>
#include <glib.h>

#include "screenshotdir.h"

static int g_failures = 0;

static void check(const char *pictures_dir, const char *home_dir,
        const char *expected)
{
    char *result = fs_uae_screenshotdir_get_default_for(pictures_dir,
            home_dir, "FS-UAE");
    const char *text = result ? result : "(null)";
    if (strcmp(text, expected) != 0) {
        printf("FAIL: pictures %s, home %s: %s, expected %s\n",
                pictures_dir ? pictures_dir : "(null)",
                home_dir ? home_dir : "(null)", text, expected);
        g_failures++;
    }
    g_free(result);
}

int main(int argc, char *argv[])
{
#ifndef G_OS_WIN32
    /* A Pictures folder. */
    check("/home/u/Pictures/", "/home/u", "/home/u/Pictures/FS-UAE");
    check("/home/u/Pictures", "/home/u/", "/home/u/Pictures/FS-UAE");
    check("/media/photos/", "/home/u", "/media/photos/FS-UAE");
    check("/home/u/Pictures/", NULL, "/home/u/Pictures/FS-UAE");
    /* No Pictures folder: missing, empty or relative. */
    check(NULL, "/home/u", "/home/u/Pictures/FS-UAE");
    check(NULL, "/home/u/", "/home/u/Pictures/FS-UAE");
    check("", "/home/u", "/home/u/Pictures/FS-UAE");
    check("Pictures", "/home/u", "/home/u/Pictures/FS-UAE");
    /* The home directory, after normalising: repeated and trailing
     * separators and "." elements. */
    check("/home/u", "/home/u", "/home/u/Pictures/FS-UAE");
    check("/home/u/", "/home/u", "/home/u/Pictures/FS-UAE");
    check("/home/u//", "/home/u", "/home/u/Pictures/FS-UAE");
    check("/home/u", "/home/u//", "/home/u/Pictures/FS-UAE");
    check("/home//u/./", "/home/u", "/home/u/Pictures/FS-UAE");
    check("/", "/", "/Pictures/FS-UAE");
    /* Not the home directory: ".." is not resolved, letter case counts. */
    check("/home/u/x/..", "/home/u", "/home/u/x/../FS-UAE");
    check("/home/U", "/home/u", "/home/U/FS-UAE");
    check("/home/u2", "/home/u", "/home/u2/FS-UAE");
    check("/home/u/v", "/home/u", "/home/u/v/FS-UAE");
    check("/home", "/home/u", "/home/FS-UAE");
    /* No home directory. */
    check(NULL, NULL, "(null)");
    check("/home/u", NULL, "/home/u/FS-UAE");
#else
    check("C:\\Users\\u\\Pictures\\", "C:\\Users\\u",
            "C:\\Users\\u\\Pictures\\FS-UAE");
    check(NULL, "C:\\Users\\u", "C:\\Users\\u\\Pictures\\FS-UAE");
    check("Pictures", "C:\\Users\\u", "C:\\Users\\u\\Pictures\\FS-UAE");
    check("C:\\Users\\u\\", "C:\\Users\\u", "C:\\Users\\u\\Pictures\\FS-UAE");
    check("c:/users/U/", "C:\\Users\\u", "C:\\Users\\u\\Pictures\\FS-UAE");
    check("D:\\Users\\u", "C:\\Users\\u", "D:\\Users\\u\\FS-UAE");
    check(NULL, NULL, "(null)");
#endif
    printf("%d failures\n", g_failures);
    return g_failures == 0 ? 0 : 1;
}
