#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <fs/base.h>
#include <fs/log.h>
#include <uae/uae.h>
#include "paths.h"
#include "plugins.h"

#include <string.h>
#include <stdlib.h>
#include <glib.h>
#include <glib/gstdio.h>

#define NEW_PLUGINS 1

// FIXME: move to configure.ac / config.h
#if defined(__x86_64__) || defined(_M_AMD64) || defined(_M_X64)
#define ARCH_NAME "x86-64"
#elif defined(__i386__) || defined(_M_IX86)
#define ARCH_NAME "x86"
#elif defined(__ppc__)
#define ARCH_NAME "PPC"
#elif defined(__aarch64__)
#define ARCH_NAME "ARM64"
#elif defined(__arm__)
#define ARCH_NAME "ARM32"
#else
#define ARCH_NAME "unknown"
#endif

static GHashTable *provides;
#define MAX_PLUGINS 256
static gchar* g_plugin_ver_dirs[MAX_PLUGINS];
static int g_plugin_count;

#ifndef NEW_PLUGINS
static const char *os_arch_name()
{
    static const char *name = NULL;
    if (name == NULL) {
#ifdef LINUX
#if 0
        if (getenv("STEAM_RUNTIME") && getenv("STEAM_RUNTIME")[0]) {
            fs_log("os_arch_name: detected STEAM_RUNTIME, using steamos\n");
            name = "steamos_" ARCH_NAME;
            return name;
        }
#endif
#endif
        name = OS_NAME "_" ARCH_NAME;
    }
    return name;
}
#endif

static const char *lookup_plugin(const char *name)
{
    fs_log("[PLUGINS] Looking up \"%s\"\n", name);
    gchar *module_name = g_strconcat(name, LT_MODULE_EXT, NULL);
    char executable_dir[FS_PATH_MAX];
    fs_get_application_exe_dir(executable_dir, FS_PATH_MAX);
    gchar *path;

    // Check side-by-side development directory
    // FIXME: Ideally only in development mode
    path = g_build_filename(executable_dir, "..", name, module_name, NULL);
    fs_log("[PLUGINS] Checking \"%s\"\n", path);
    if (g_file_test(path, G_FILE_TEST_EXISTS)) {
        g_free(module_name);
        // FIXME: resource leak, should cache the path
        return (const char*) path;
    }
    g_free(path);

#ifndef NEW_PLUGINS
    void *data = g_hash_table_lookup(provides, module_name);
    if (!data) {
        data = g_hash_table_lookup(provides, name);
    }
    if (data) {
        g_free(module_name);
        return (const char *) data;
    }
#endif

#ifdef MACOSX
    // First check for framework
    gchar *framework_name = g_strconcat(name, ".framework", NULL);
    for (int i = 0; i < g_plugin_count; i++) {
        path = g_build_filename(g_plugin_ver_dirs[i], OS_NAME_3, ARCH_NAME,
                                framework_name, name, NULL);
        fs_log("[PLUGINS] Checking \"%s\"\n", path);
        if (g_file_test(path, G_FILE_TEST_EXISTS)) {
            g_free(module_name);
            g_free(framework_name);
            // FIXME: resource leak, should cache the path
            return (const char*) path;
        }
        g_free(path);
    }
    g_free(framework_name);
#endif

    // First check within plugin os/arch directories
    for (int i = 0; i < g_plugin_count; i++) {
#ifdef NEW_PLUGINS
        path = g_build_filename(g_plugin_ver_dirs[i], OS_NAME_3, ARCH_NAME,
                                module_name, NULL);
#else
        path = g_build_filename(g_plugin_ver_dirs[i], os_arch_name(),
                                module_name, NULL);
#endif
        fs_log("[PLUGINS] Checking \"%s\"\n", path);
        if (g_file_test(path, G_FILE_TEST_EXISTS)) {
            g_free(module_name);
            // FIXME: resource leak, should cache the path
            return (const char*) path;
        }
        g_free(path);
    }

    // Check outside arch directories
    for (int i = 0; i < g_plugin_count; i++) {
        path = g_build_filename(g_plugin_ver_dirs[i], module_name, NULL);
        fs_log("[PLUGINS] Checking \"%s\"\n", path);
        if (g_file_test(path, G_FILE_TEST_EXISTS)) {
            g_free(module_name);
            // FIXME: resource leak, should cache the path
            return (const char*) path;
        }
        g_free(path);
    }

    // Directly in old plugins dir
    path = g_build_filename(fs_uae_plugins_dir(), module_name, NULL);
    fs_log("[PLUGINS] Checking \"%s\"\n", path);
    if (g_file_test(path, G_FILE_TEST_EXISTS)) {
        g_free(module_name);
        // FIXME: resource leak, should cache the path
        return (const char*) path;
    }
    g_free(path);

    // Sideloaded with executable
    path = g_build_filename(executable_dir, module_name, NULL);
    fs_log("[PLUGINS] Checking \"%s\"\n", path);
    if (g_file_test(path, G_FILE_TEST_EXISTS)) {
        g_free(module_name);
        // FIXME: resource leak if called more than once for the same
        // plugin, should cache the path
        return (const char*) path;
    }
    g_free(path);

    g_free(module_name);
    return NULL;
}

#ifndef NEW_PLUGINS
static void load_plugin_provides(const char *path, GKeyFile *key_file,
                                 const char *group_name, int scan)
{
    gchar **keys = g_key_file_get_keys(key_file, group_name, NULL, NULL);
    if (keys) {
        for (gchar *key = *keys; *key; key++) {
            gchar *value = g_key_file_get_string(key_file, group_name,
                                                 key, NULL);
            if (value == NULL) {
                continue;
            }
            gchar *p = g_build_filename(path, value, NULL);
            if (g_file_test(p, G_FILE_TEST_EXISTS)) {
                g_hash_table_insert(provides, g_strdup(key), p);
            }
            else {
                g_free(p);
            }
        }
        g_strfreev(keys);
    }
    if (scan) {
        GDir *dir = g_dir_open(path, 0, NULL);
        if (dir) {
            const gchar *name;
            while ((name = g_dir_read_name(dir))) {
                gchar *p = g_build_filename(path, name, NULL);
                g_hash_table_insert(provides, g_strdup(name), p);
            }
            g_dir_close(dir);
        } else {
            fs_log("[PLUGINS] Could not open plugin dir %s\n", path);
        }
    }
}
#endif

static void load_plugin(const char *path, const char *ini_path)
{
    fs_log("[PLUGINS] Loading %s\n", path);
#if NEW_PLUGINS
    gchar *version_path = g_build_filename(path, NULL);
#else
    GKeyFile *key_file = g_key_file_new();
    if (!g_key_file_load_from_file(key_file, ini_path, G_KEY_FILE_NONE, NULL)) {
        fs_log("[PLUGINS] Could not load plugin.ini\n");
        return;
    }
    gchar *version = g_key_file_get_string(key_file, "plugin", "version", NULL);
    if (version == NULL) {
        fs_log("[PLUGINS] Could not read plugin version\n");
        return;
    }
    gchar *version_path = g_build_filename(path, version, NULL);
    fs_log("[PLUGINS] -> %s\n", version_path);
    load_plugin_provides(version_path, key_file, "provides", 0);

    load_plugin_provides(version_path, key_file, os_arch_name(), 1);
#endif
    if (g_plugin_count < MAX_PLUGINS) {
        g_plugin_ver_dirs[g_plugin_count] = version_path;
        g_plugin_count += 1;
    } else {
        g_free(version_path);
    }
#ifndef NEW_PLUGINS
    g_free(version);
    g_key_file_free(key_file);
#endif
}

static void load_plugins_from_dir(const char *plugins_dir)
{
    fs_log("[PLUGINS] Loading plugins from %s\n", plugins_dir);
    GDir *dir = g_dir_open(plugins_dir, 0, NULL);
    if (!dir) {
        fs_log("[PLUGINS] Could not open plugins dir %s\n", plugins_dir);
        return;
    }
    const gchar *name;
    while ((name = g_dir_read_name(dir))) {
        gchar *p = g_build_filename(plugins_dir, name, NULL);
        gchar *p2 = g_build_filename(p, "Plugin.ini", NULL);
        // Legacy check
        gchar *p3 = g_build_filename(p, "Version.txt", NULL);
        fs_log("[PLUGINS] Checking %s\n", p2);
        if (g_file_test(p2, G_FILE_TEST_IS_REGULAR)) {
            load_plugin(p, NULL);
        } else if (g_file_test(p3, G_FILE_TEST_IS_REGULAR)) {
            load_plugin(p, NULL);
        }
        g_free(p3);
        g_free(p2);
        g_free(p);
    }
    g_dir_close(dir);
}

#ifdef WINDOWS
/* The path in a form where two names of the same folder compare equal:
 * case-folded, with \\ separators and no trailing separator. */
static char *comparable_folder_path(const char *path)
{
    char *key = g_utf8_casefold(path, -1);
    g_strdelimit(key, "/", '\\');
    size_t len = strlen(key);
    while (len > 1 && key[len - 1] == '\\') {
        key[--len] = '\0';
    }
    return key;
}
#endif

/* Whether a and b are the same existing folder. */
static bool same_folder(const char *a, const char *b)
{
#ifdef WINDOWS
    if (!g_file_test(a, G_FILE_TEST_IS_DIR)) {
        return false;
    }
    char *path_a = comparable_folder_path(a);
    char *path_b = comparable_folder_path(b);
    bool same = strcmp(path_a, path_b) == 0;
    g_free(path_a);
    g_free(path_b);
    return same;
#else
    GStatBuf stat_a, stat_b;
    return g_stat(a, &stat_a) == 0 && g_stat(b, &stat_b) == 0 &&
            stat_a.st_dev == stat_b.st_dev && stat_a.st_ino == stat_b.st_ino;
#endif
}

/* The Plugins folder of the dist's install folder, the folder that holds
 * Libs/<triplet>/ with the executable (and Locale/, Licenses/ and the proxy),
 * or NULL when FS-UAE is not in that layout (a system install, a build
 * directory, macOS). */
static char *install_plugins_dir(void)
{
#ifdef MACOSX
    return NULL;
#else
    char executable_dir[FS_PATH_MAX];
    if (!fs_get_application_exe_dir(executable_dir, FS_PATH_MAX)) {
        return NULL;
    }
    char *libs_dir = g_path_get_dirname(executable_dir);
    char *libs_name = g_path_get_basename(libs_dir);
    char *result = NULL;
    if (strcmp(libs_name, "Libs") == 0) {
        char *install_dir = g_path_get_dirname(libs_dir);
        result = g_build_filename(install_dir, "Plugins", NULL);
        g_free(install_dir);
    }
    g_free(libs_name);
    g_free(libs_dir);
    return result;
#endif
}

void fs_uae_plugins_init()
{
    fs_log("[PLUGINS] Initializing\n");
    provides = g_hash_table_new(g_str_hash, g_str_equal);
    amiga_set_plugin_lookup_function(lookup_plugin);

    // plugins_dir, then System and Plugins under the base directory, then
    // Plugins in the install folder (next to Libs), each folder once (in a
    // legacy layout plugins_dir can be either, and in a portable install the
    // base directory can be the install folder). A plugin is looked up in the
    // folders in this order, so the base directory's plugins come first.
    // FS-UAE 3 is no longer a FS-UAE Launcher plugin, so the folder next to
    // an FS-UAE plugin folder (with a Plugin.ini) is not a plugin folder.
    char *base_plugins_dir = g_build_filename(
            fs_uae_base_dir(), "Plugins", NULL);
    char *install_dir = install_plugins_dir();
    const char *dirs[] = {
        fs_uae_plugins_dir(), fs_uae_system_dir(), base_plugins_dir,
        install_dir
    };
    for (size_t i = 0; i < sizeof(dirs) / sizeof(dirs[0]); i++) {
        if (dirs[i] == NULL) {
            continue;
        }
        bool seen = false;
        for (size_t j = 0; j < i; j++) {
            seen = seen || (dirs[j] != NULL && same_folder(dirs[i], dirs[j]));
        }
        if (seen) {
            continue;
        }
        // The install folder's Plugins is optional; the others are logged
        // even when missing.
        if (dirs[i] == install_dir &&
                !g_file_test(install_dir, G_FILE_TEST_IS_DIR)) {
            fs_log("[PLUGINS] No plugins folder in the install folder (%s)\n",
                   install_dir);
            continue;
        }
        load_plugins_from_dir(dirs[i]);
    }
    g_free(install_dir);
    g_free(base_plugins_dir);
    fs_log("[PLUGINS] Initialized\n");
}
