#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#define _GNU_SOURCE 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <uae/uae.h>
#include <fs/base.h>
#include <fs/emu.h>
#include "fs-uae.h"
#include "config-common.h"
#include "paths.h"
#include "options.h"
#include "fsuae-directories.h"

struct multipath g_paths[5] = {};
static char *g_fs_uae_state_base_name;

static const char* fs_uae_home_dir()
{
    static const char *path;
    if (!path) {
        path = fs_get_home_dir();
        if (path == NULL) {
            fs_log("WARNING: did not find home directory\n");
            path = g_strdup("");
        }
        fs_log("- using home directory \"%s\"\n", path);
    }
    return path;
}

const char* fs_uae_exe_dir()
{
    static const char *path;
    if (!path) {
        char *app_dir = (char*) malloc(MAX_PATH);
        fs_get_application_exe_dir(app_dir, MAX_PATH);
        char *p = g_strdup(app_dir);
        g_free(app_dir);
        path = p;
        fs_log("- using $exe directory \"%s\"\n", path);
    }
    return path;
}

static const char* fs_uae_app_dir()
{
    static const char *path;
    if (!path) {
        char *app_dir = (char*) malloc(MAX_PATH);
        fs_get_application_exe_dir(app_dir, MAX_PATH);
        char *p = g_strdup(app_dir);
        g_free(app_dir);
        path = p;
#ifdef MACOSX
        char *base_name = g_path_get_basename(p);
        if (strcmp(base_name, "MacOS") == 0) {
            char *temp;
            temp = p;
            p = g_path_get_dirname(p);
            g_free(temp);
            temp = p;
            p = g_path_get_dirname(p);
            g_free(temp);
            temp = p;
            p = g_path_get_dirname(p);
            g_free(temp);
            path = p;
        }
        free(base_name);
#endif
        fs_log("- using $app directory \"%s\"\n", path);
    }
    return path;
}

static const char* fs_uae_documents_dir()
{
    static const char *path;
    if (!path) {
        path = fs_get_documents_dir();
        if (path == NULL) {
            fs_log("WARNING: did not find documents directory\n");
            path = fs_uae_home_dir();
        }
        int result = g_mkdir_with_parents(path, 0755);
        if (result == -1) {
            fs_emu_warning("Documents directory does not "
                           "exist: %s", path);
            path = fs_uae_home_dir();
        }
        fs_log("- using documents directory \"%s\"\n", path);
    }
    return path;
}

/* Large (fsuae-directories.h), so not on the stack. */
static fsuae_directories_result_t g_directories;
static bool g_directories_read_only;

void fs_uae_set_directories_read_only(void)
{
    g_directories_read_only = true;
}

static char *absolute_path(const char *path)
{
    if (g_path_is_absolute(path)) {
        return g_strdup(path);
    }
    char *current_dir = g_get_current_dir();
    char *result = g_build_filename(current_dir, path, NULL);
    g_free(current_dir);
    return result;
}

static void exit_with_directories_error(const char *problem,
        const fsuae_directories_error_t *error, const char *hint)
{
    char *where;
    if (error->path[0] && error->line > 0) {
        where = g_strdup_printf("%s, line %d: ", error->path, error->line);
    } else if (error->path[0]) {
        where = g_strdup_printf("%s: ", error->path);
    } else {
        where = g_strdup("");
    }
    char *message = g_strdup_printf("FS-UAE cannot start: %s\n\n%s%s\n\n%s",
            problem, where, error->message, hint);
    fs_log("%s\n", message);
    fprintf(stderr, "%s\n", message);
    exit(1);
}

/* For a read-only lookup, which goes on without the directories. */
static void warn_directories_error(const fsuae_directories_error_t *error)
{
    char *message;
    if (error->path[0] && error->line > 0) {
        message = g_strdup_printf("%s, line %d: %s", error->path, error->line,
                error->message);
    } else if (error->path[0]) {
        message = g_strdup_printf("%s: %s", error->path, error->message);
    } else {
        message = g_strdup(error->message);
    }
    fs_log("WARNING: Directories: %s\n", message);
    fprintf(stderr, "Warning: the directories could not be found: %s\n",
            message);
    g_free(message);
}

/* Where the directories come from, for an error about one of them. */
static char *paths_ini_hint(void)
{
    if (g_directories.paths_ini_status ==
            FSUAE_DIRECTORIES_PATHS_INI_DETECTED) {
        return g_strdup_printf("It was found by directory detection, with no "
                "Paths.ini (%s).", g_directories.paths_ini);
    }
    return g_strdup_printf("The directories are set in %s.",
            g_directories.paths_ini);
}

static void log_directories(const fsuae_directories_result_t *result)
{
    fs_log("Directories: lookup %s, Paths.ini %s: %s\n",
            fsuae_directories_get_lookup_name(result->lookup),
            fsuae_directories_get_paths_ini_status_name(
                    result->paths_ini_status),
            result->paths_ini);
    fs_log("Directories: base_dir = %s\n", result->base_dir);
    for (int i = 0; i < FSUAE_DIRECTORIES_KNOWN_DIR_COUNT; i++) {
        fs_log("Directories: %s = %s\n",
                fsuae_directories_get_key((fsuae_directories_known_dir_t) i),
                result->known_dirs[i]);
    }
    fs_log("Directories: settings_file = %s\n", result->settings_file);
}

/* Finds Paths.ini by the lookup order (the base_dir option, FS_UAE_BASE_DIR,
 * the portable directory, the per-user data directory), reads it or runs
 * directory detection, and creates the startup directories. Exits with the
 * error when Paths.ini is invalid or a directory cannot be created. */
static const fsuae_directories_result_t *fs_uae_directories(void)
{
    static bool resolved;
    static bool resolving;
    if (resolved) {
        return &g_directories;
    }
    if (resolving) {
        /* $BASE in the base_dir option itself. */
        fs_log("WARNING: base_dir refers to the base directory\n");
        g_strlcpy(g_directories.base_dir, "", sizeof(g_directories.base_dir));
        return &g_directories;
    }
    resolving = true;

    fsuae_directories_input_t input;
    fsuae_directories_input_init(&input);

    char exe_dir[FS_PATH_MAX];
    if (fs_get_application_exe_dir(exe_dir, FS_PATH_MAX)) {
        input.exe_dir = exe_dir;
    }
    char *env_base_dir = NULL;
    const char *env_value = getenv("FS_UAE_BASE_DIR");
    if (env_value && env_value[0]) {
        env_base_dir = absolute_path(env_value);
        input.env_base_dir = env_base_dir;
    }
    char *base_dir_option = NULL;
    const char *option_value = fs_config_get_const_string("base_dir");
    if (option_value && option_value[0]) {
        char *expanded = fs_uae_expand_path(option_value);
        base_dir_option = absolute_path(expanded);
        g_free(expanded);
        input.base_dir_option = base_dir_option;
    }
    GDateTime *now = g_date_time_new_now_local();
    char *timestamp = g_date_time_format(now, "%Y-%m-%d %H:%M:%S");
    g_date_time_unref(now);
    input.timestamp = timestamp;
    input.allow_write = !g_directories_read_only;

    fs_log("Directories: executable's directory: %s\n",
            input.exe_dir ? input.exe_dir : "(unknown)");
    if (base_dir_option) {
        fs_log("Directories: base_dir option: %s\n", base_dir_option);
    }
    if (env_base_dir) {
        fs_log("Directories: FS_UAE_BASE_DIR: %s\n", env_base_dir);
    }

    bool found = fsuae_directories_resolve(&input, &g_directories);
    if (!found && g_directories_read_only) {
        /* Goes on with every directory empty. */
        warn_directories_error(&g_directories.error);
        memset(&g_directories, 0, sizeof(g_directories));
    } else if (!found) {
        const fsuae_directories_error_t *error = &g_directories.error;
        if (error->code == FSUAE_DIRECTORIES_ERROR_INVALID_PATHS_INI ||
                error->code == FSUAE_DIRECTORIES_ERROR_READ_PATHS_INI) {
            exit_with_directories_error("Paths.ini is not valid.", error,
                    "Correct it, or delete it to detect the directories "
                    "again.");
        }
        exit_with_directories_error("its directories could not be found.",
                error, "");
    } else {
        log_directories(&g_directories);
        if (g_directories.lookup == FSUAE_DIRECTORIES_LOOKUP_CHOSEN &&
                base_dir_option == NULL) {
            fs_emu_deprecated("FS_UAE_BASE_DIR is deprecated");
        }
    }
    g_free(timestamp);
    g_free(base_dir_option);
    g_free(env_base_dir);

    fsuae_directories_error_t error;
    if (found && !g_directories_read_only &&
            !fsuae_directories_create_startup_dirs(&g_directories, &error)) {
        exit_with_directories_error("a directory could not be created.",
                &error, paths_ini_hint());
    }
    resolving = false;
    resolved = true;
    return &g_directories;
}

const char* fs_uae_base_dir(void)
{
    return fs_uae_directories()->base_dir;
}

const char *fs_uae_settings_file(void)
{
    return fs_uae_directories()->settings_file;
}

/* The directory the *_dir options set (key1, then key2), expanded and
 * resolved, or NULL when neither is set. */
static char *get_dir_option(const char *key1, const char *key2)
{
    char *path = NULL;
    if (key1 != NULL) {
        path = fs_config_get_string(key1);
    }
    if (path == NULL && key2 != NULL) {
        path = fs_config_get_string(key2);
    }
    if (path == NULL) {
        return NULL;
    }
    char *expanded_path = fs_uae_expand_path_and_free(path);
    path = fs_uae_resolve_path(expanded_path, FS_UAE_DIR_PATHS);
    free(expanded_path);
    return path;
}

/* Creates a directory that is not a known directory (or one an option set);
 * when it cannot be, warns and uses the base directory, as before. */
static char *create_dir_or_use_base_dir(const char *name, char *path)
{
    if (g_mkdir_with_parents(path, 0755) == -1) {
        fs_emu_warning("Could not create %s directory", name);
        free(path);
        path = g_strdup(fs_uae_base_dir());
    }
    return path;
}

/* A known directory from its options (key1, then key2), else where Paths.ini
 * puts it. With create, it is created; FS-UAE exits naming it and Paths.ini
 * when it cannot be, never using another place. */
static char *find_known_dir(const char *name, const char *key1,
        const char *key2, fsuae_directories_known_dir_t dir, bool create)
{
    char *path = get_dir_option(key1, key2);
    if (path != NULL) {
        if (create) {
            path = create_dir_or_use_base_dir(name, path);
        }
    } else {
        const fsuae_directories_result_t *directories = fs_uae_directories();
        path = g_strdup(directories->known_dirs[dir]);
        fsuae_directories_error_t error;
        if (create && !fsuae_directories_create_dir(directories, dir,
                &error)) {
            exit_with_directories_error("a directory could not be created.",
                    &error, paths_ini_hint());
        }
    }
    fs_log("- using \"%s\" directory \"%s\"\n", name, path);
    return path;
}

static char *get_known_dir(const char *name, const char *key1,
        const char *key2, fsuae_directories_known_dir_t dir)
{
    return find_known_dir(name, key1, key2, dir, false);
}

static char *create_known_dir(const char *name, const char *key1,
        const char *key2, fsuae_directories_known_dir_t dir)
{
    return find_known_dir(name, key1, key2, dir, true);
}

/* A folder in the cache directory, or where its option puts it; created. */
static char *create_cache_folder(const char *name, const char *key)
{
    char *path = get_dir_option(key, NULL);
    if (path == NULL) {
        path = g_build_filename(fs_uae_cache_dir(), name, NULL);
    }
    path = create_dir_or_use_base_dir(name, path);
    fs_log("- using \"%s\" directory \"%s\"\n", name, path);
    return path;
}

const char *fs_uae_kickstarts_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Kickstarts", "kickstarts_dir", "roms_dir",
                FSUAE_DIRECTORIES_ROMS_DIR);
    }
    return path;
}

const char *fs_uae_configurations_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Configurations", "configurations_dir",
                                  NULL, FSUAE_DIRECTORIES_CONFIGURATIONS_DIR);
    }
    return path;
}

static const char *fs_uae_save_states_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Save States", "save_states_dir",
                NULL, FSUAE_DIRECTORIES_SAVE_STATES_DIR);
    }
    return path;
}

static const char *fs_uae_state_dir_path()
{
    char *free_state_dir_name = NULL;
    static const char *path;
    if (!path) {
        fs_log("fs_uae_state_dir:\n");
        path = fs_config_get_const_string("state_dir");
        if (path && path[0]) {
            fs_log("state_dir was explicitly set to: %s\n", path);
            char *expanded_path = fs_uae_expand_path(path);
            path = fs_uae_resolve_path(expanded_path, FS_UAE_DIR_PATHS);
            free(expanded_path);
            return path;
        }
        const char *base = fs_uae_save_states_dir();
        fs_log("save_states_dir: %s\n", base);
        const char *state_dir_name = fs_config_get_const_string(
                "state_dir_name");
        if (!state_dir_name || !state_dir_name[0]) {
            if (g_fs_uae_config_file_path) {
                char *n = g_path_get_basename(g_fs_uae_config_file_path);
                for (int i = strlen(n) - 1; i >= 0; i--) {
                    if (n[i] == '.') {
                        n[i] = '\0';
                        break;
                    }
                }
                free_state_dir_name = g_strdup(n);
                state_dir_name = free_state_dir_name;
                g_free(n);
            }
            if (!state_dir_name || !state_dir_name[0]) {
                state_dir_name = "Default";
            }
            fs_log("save_dir_name not set, using %s\n", state_dir_name);
        }
        path = g_build_filename(base, state_dir_name, NULL);
    }
    if (free_state_dir_name) {
        g_free(free_state_dir_name);
    }
    return path;
}

const char *fs_uae_state_dir()
{
    static const char *path;
    if (!path) {
        path = fs_uae_state_dir_path();
        if (!path || !path[0]) {
            path = fs_uae_base_dir();
            fs_log("reverting state dir to: %s\n", path);
        }
        fs_log("- using state dir %s\n", path);
        int result = g_mkdir_with_parents(path, 0755);
        if (result == -1) {
            fs_emu_warning("Could not create state directory");
            path = fs_uae_base_dir();
        }
        fs_log("final state dir path: %s\n", path);
    }
    return path;
}

const char *fs_uae_cdroms_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("CD-ROMs", "cdroms_dir", NULL,
                FSUAE_DIRECTORIES_CDROMS_DIR);
    }
    return path;
}

const char *fs_uae_hard_drives_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Hard Drives", "hard_drives_dir", NULL,
                FSUAE_DIRECTORIES_HARD_DRIVES_DIR);
    }
    return path;
}

const char *fs_uae_floppies_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Floppies", "floppies_dir", NULL,
                FSUAE_DIRECTORIES_FLOPPIES_DIR);
    }
    return path;
}

const char *fs_uae_controllers_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Controllers", "controllers_dir", NULL,
                FSUAE_DIRECTORIES_CONTROLLERS_DIR);
    }
    return path;
}

const char *fs_uae_logs_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Logs", "logs_dir", NULL,
                FSUAE_DIRECTORIES_LOGS_DIR);
    }
    return path;
}

const char *fs_uae_module_ripper_dir()
{
    static const char *path;
    if (!path) {
        path = create_cache_folder("Modules", "module_ripper_dir");
    }
    return path;
}

const char *fs_uae_cache_dir(void)
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Cache", "cache_dir", NULL,
                FSUAE_DIRECTORIES_CACHE_DIR);
    }
    return path;
}

const char *fs_uae_keyboards_dir(void)
{
    static const char *path;
    if (!path) {
        path = get_known_dir("Keyboards", "keyboards_dir", NULL,
                FSUAE_DIRECTORIES_KEYBOARDS_DIR);
    }
    return path;
}

const char *fs_uae_shaders_dir(void)
{
    static const char *path;
    if (!path) {
        path = get_known_dir("Shaders", "shaders_dir", NULL,
                FSUAE_DIRECTORIES_SHADERS_DIR);
    }
    return path;
}

const char *fs_uae_floppy_sounds_dir(void)
{
    static const char *path;
    if (!path) {
        path = get_known_dir("Floppy Sounds", "floppy_sounds_dir", NULL,
                FSUAE_DIRECTORIES_FLOPPY_SOUNDS_DIR);
    }
    return path;
}

const char *fs_uae_kickstarts_cache_dir()
{
    static const char *path;
    if (!path) {
        path = g_build_filename(fs_uae_cache_dir(), "Kickstarts", NULL);
        int result = g_mkdir_with_parents(path, 0755);
        if (result == -1) {
            fs_emu_warning("Could not create kickstarts cache directory");
            path = fs_uae_base_dir();
        }
    }
    return path;
}

const char *fs_uae_themes_dir()
{
    static const char *path;
    if (!path) {
        path = create_known_dir("Themes", "themes_dir", NULL,
                                  FSUAE_DIRECTORIES_THEMES_DIR);
    }
    return path;
}

const char *fs_uae_plugins_dir(void)
{
    static const char *path;
    if (!path) {
        path = get_known_dir("Plugins", "plugins_dir", NULL,
                FSUAE_DIRECTORIES_PLUGINS_DIR);
    }
    return path;
}

const char *fs_uae_system_dir(void)
{
    static const char *path;
    if (!path) {
        char *option = get_dir_option("system_dir", NULL);
        path = option ? option
                : g_build_filename(fs_uae_base_dir(), "System", NULL);
        fs_log("- using \"System\" directory \"%s\"\n", path);
    }
    return path;
}

static const char *fs_uae_temp_dir(void)
{
    static const char *path = NULL;
    if (path == NULL) {
        path = g_dir_make_tmp("fs-uae-TEMP-XXXXXX", NULL);
        fs_log("FS-UAE $TEMP = %s\n", path);
    }
    return path;
}

static bool check_path_prefix(const char *path, const char *prefix, int *r)
{
    if (g_str_has_prefix(path, prefix)) {
        *r = strlen(prefix);
        if (path[*r] == '/' || path[*r] == '\\') {
            *r += 1;
            return true;
        } else if (path[*r] == '\0') {
            return true;
        }
    }
    return false;
}

char *fs_uae_expand_path(const char* path)
{
    char* lower = g_ascii_strdown(path, -1);
    int replace = 0;
    const char *replace_with = NULL;

    if (check_path_prefix(lower, "~", &replace)) {
        replace_with = fs_uae_home_dir();
    } else if (check_path_prefix(lower, "$home", &replace)) {
        replace_with = fs_uae_home_dir();
    } else if (check_path_prefix(lower, "$app", &replace)) {
        replace_with = fs_uae_app_dir();
    } else if (check_path_prefix(lower, "$exe", &replace)) {
        replace_with = fs_uae_exe_dir();
    } else if (check_path_prefix(lower, "$fsuae", &replace)) {
        replace_with = fs_uae_base_dir();
    } else if (check_path_prefix(lower, "$base", &replace)) {
        replace_with = fs_uae_base_dir();
    } else if (check_path_prefix(lower, "$documents", &replace)) {
        replace_with = fs_uae_documents_dir();
    } else if (check_path_prefix(lower, "$config", &replace)) {
        replace_with = g_fs_uae_config_dir_path;
    } else if (check_path_prefix(lower, "$temp", &replace)) {
        replace_with = fs_uae_temp_dir();
    }

    free(lower);
    if (replace_with) {
        const char *src = path + replace;
        return g_build_filename(replace_with, src, NULL);
    } else {
        return g_strdup(path);
    }
}

char *fs_uae_expand_path_and_free(char *path)
{
    char *p = fs_uae_expand_path(path);
    free(path);
    return p;
}

const char *fs_uae_get_state_base_name()
{
    return g_fs_uae_state_base_name;
}

void fs_uae_set_state_base_name(const char *base_name)
{
    g_fs_uae_state_base_name = g_strdup(base_name);
}

static void fix_separators(char *path)
{
#ifdef WINDOWS
    char *p = path;
    while (*p) {
        if (*p == '\\') {
            *p = '/';
        }
        p++;
    }
#endif
}

char *fs_uae_resolve_path(const char *name, int type)
{
    if (name[0] == '\0') {
        fs_log("resolve_path (empty string)\n");
        return g_strdup("");
    }
    else if (g_path_is_absolute(name)) {
        fs_log("resolve_path %s (absolute)\n", name);
        char *path = g_strdup(name);
        fix_separators(path);
        return path;
    }
    else {
        fs_log("resolve_path %s (relative)\n", name);
        for (int i = 0; i < MAX_PATHS; i++) {
            if (!g_paths[type].path[i] || g_paths[type].path[i][0] == '\0') {
                continue;
            }
            char *path = g_build_filename(g_paths[type].path[i], name, NULL);
            fs_log("checking %s\n", path);
            if (fs_path_exists(path)) {
                fs_log("- found %s\n", path);
                fix_separators(path);
                return path;
            }
            free(path);
        }
    }
    fs_log("WARNING: did not find path\n", name);
    char *path = g_strdup(name);
    fix_separators(path);
    return path;
}

char *fs_uae_resolve_path_and_free(char *name, int type)
{
    char *result = fs_uae_resolve_path(name, type);
    free(name);
    return result;
}

void fs_uae_init_path_resolver(void)
{
    bool relative_paths = true;
    if (fs_config_false(OPTION_RELATIVE_PATHS)) {
        relative_paths = false;
    }

    int k;
    k = 0;
    if (relative_paths) {
        /* Current working directory should always come first (index 0) */
        g_paths[FS_UAE_DIR_PATHS].path[k++] = g_strdup(".");
    }
    if (g_fs_uae_config_dir_path) {
        g_paths[FS_UAE_DIR_PATHS].path[k++] = g_strdup(
                g_fs_uae_config_dir_path);
    }

    k = 0;
    if (relative_paths) {
        g_paths[FS_UAE_FLOPPY_PATHS].path[k++] = g_strdup(".");
    }
    if (g_fs_uae_config_dir_path) {
        g_paths[FS_UAE_FLOPPY_PATHS].path[k++] = g_strdup(
                g_fs_uae_config_dir_path);
    }
    if (fs_uae_floppies_dir()) {
        g_paths[FS_UAE_FLOPPY_PATHS].path[k++] = g_strdup(
                fs_uae_floppies_dir());
    }

    k = 0;
    if (relative_paths) {
        g_paths[FS_UAE_CD_PATHS].path[k++] = g_strdup(".");
    }
    if (g_fs_uae_config_dir_path) {
        g_paths[FS_UAE_CD_PATHS].path[k++] = g_strdup(
                g_fs_uae_config_dir_path);
    }
    if (fs_uae_cdroms_dir()) {
        g_paths[FS_UAE_CD_PATHS].path[k++] = g_strdup(
                fs_uae_cdroms_dir());
    }

    k = 0;
    if (relative_paths) {
        g_paths[FS_UAE_HD_PATHS].path[k++] = g_strdup(".");
    }
    if (g_fs_uae_config_dir_path) {
        g_paths[FS_UAE_HD_PATHS].path[k++] = g_strdup(
                g_fs_uae_config_dir_path);
    }
    if (fs_uae_hard_drives_dir()) {
        g_paths[FS_UAE_HD_PATHS].path[k++] = g_strdup(
                fs_uae_hard_drives_dir());

    }

    k = 0;
    if (relative_paths) {
        g_paths[FS_UAE_ROM_PATHS].path[k++] = g_strdup(".");
    }
    if (g_fs_uae_config_dir_path) {
        g_paths[FS_UAE_ROM_PATHS].path[k++] = g_strdup(
                g_fs_uae_config_dir_path);
    }
    if (fs_uae_kickstarts_dir()) {
        g_paths[FS_UAE_ROM_PATHS].path[k++] = g_strdup(
                fs_uae_kickstarts_dir());
    }
}
