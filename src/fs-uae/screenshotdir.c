#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include "screenshotdir.h"

#include <stdbool.h>
#include <string.h>
#include <glib.h>

/* Not the resolver's (fsuae-directories.c), which keeps them private to stay
 * self-contained, and takes any leading separator as absolute on Windows,
 * where the screenshots rule takes only a drive or a UNC path. */
static bool is_separator(char c)
{
#ifdef G_OS_WIN32
    return c == '/' || c == '\\';
#else
    return c == '/';
#endif
}

static bool is_absolute(const char *path)
{
#ifdef G_OS_WIN32
    if (is_separator(path[0]) && is_separator(path[1])) {
        return true;
    }
    return g_ascii_isalpha(path[0]) && path[1] == ':' &&
            is_separator(path[2]);
#else
    return path[0] == '/';
#endif
}

/* The path's elements, as a NULL-terminated list to g_strfreev. */
static char **get_elements(const char *path)
{
    GPtrArray *elements = g_ptr_array_new();
    const char *start = path;
    for (const char *c = path;; c++) {
        if (*c == '\0' || is_separator(*c)) {
            int length = c - start;
            if (length > 0 && !(length == 1 && *start == '.')) {
                char *element = g_strndup(start, length);
#ifdef G_OS_WIN32
                for (char *letter = element; *letter; letter++) {
                    *letter = g_ascii_tolower(*letter);
                }
#endif
                g_ptr_array_add(elements, element);
            }
            if (*c == '\0') {
                break;
            }
            start = c + 1;
        }
    }
    g_ptr_array_add(elements, NULL);
    return (char **) g_ptr_array_free(elements, FALSE);
}

static bool same_elements(const char *a, const char *b)
{
    char **a_elements = get_elements(a);
    char **b_elements = get_elements(b);
    /* g_strv_equal needs GLib 2.60. */
    int i = 0;
    while (a_elements[i] && b_elements[i] &&
            strcmp(a_elements[i], b_elements[i]) == 0) {
        i++;
    }
    bool same = a_elements[i] == NULL && b_elements[i] == NULL;
    g_strfreev(a_elements);
    g_strfreev(b_elements);
    return same;
}

char *fs_uae_screenshotdir_get_default_for(const char *pictures_dir,
        const char *home_dir, const char *name)
{
    bool has_pictures = pictures_dir != NULL && is_absolute(pictures_dir);
    if (has_pictures && home_dir != NULL &&
            same_elements(pictures_dir, home_dir)) {
        has_pictures = false;
    }
    if (has_pictures) {
        return g_build_filename(pictures_dir, name, NULL);
    }
    if (home_dir == NULL) {
        return NULL;
    }
    return g_build_filename(home_dir, "Pictures", name, NULL);
}

char *fs_uae_screenshotdir_get_default(void)
{
    return fs_uae_screenshotdir_get_default_for(
            g_get_user_special_dir(G_USER_DIRECTORY_PICTURES),
            g_get_home_dir(), "FS-UAE");
}
