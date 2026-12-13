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
#include "screenshotdir.h"
#include <fs/emu/options.h>
#include <fs/inifile.h>

void fs_uae_configure_directories(void)
{
    char *path;

    for (int i = 0; i < 10; i++) {
        char *src_name = g_strdup_printf("fs-uae-state_%d.uss", i);
        char *src = g_build_filename(fs_uae_state_dir(), src_name, NULL);
        g_free(src_name);
        char *dst_name = g_strdup_printf("Saved State %d.uss", i);
        char *dst = g_build_filename(fs_uae_state_dir(), dst_name, NULL);
        g_free(dst_name);
        if (fs_path_exists(src)) {
            fs_log("renaming file %s to %s\n", src, dst);
            if (g_rename(src, dst) != ZERO_SUCCESS) {
                fs_log("WARNING: renamed failed\n");
            }
        }
        g_free(src);
        g_free(dst);
    }
    char *state_base_name = g_build_filename(fs_uae_state_dir(),
            "Saved State", NULL);
    fs_uae_set_state_base_name(state_base_name);

    /*
    path = g_build_filename(fs_uae_state_dir(), "Autoload State.uss", NULL);
    if (fs_path_exists(path)) {
        fs_log("found autoload state at %s\n", path);
        amiga_set_option("statefile", path);
    }
    free(path);
    */

    /*
    path = fs_strconcat(state_base_name, ".uss", NULL);
    amiga_set_option("statefile_name", path);
    free(path);
    */

#ifdef SAVESTATE
    path = g_strconcat(state_base_name, ".uss", NULL);
    amiga_set_option("statefile", path);
    free(path);
#endif

    if (g_fs_uae_amiga_model == MODEL_CD32) {
        // legacy file name
        path = g_build_filename(fs_uae_state_dir(), "cd32.nvr", NULL);
        if (!fs_path_exists(path)) {
            free(path);
            // new file name
            path = g_build_filename(fs_uae_state_dir(), "CD32 Storage.nvr", NULL);
        }
        amiga_set_option("flash_file", path);
        free(path);
    }
    else if (g_fs_uae_amiga_model == MODEL_CDTV) {
        // legacy file name
        path = g_build_filename(fs_uae_state_dir(), "cdtv.nvr", NULL);
        if (!fs_path_exists(path)) {
            free(path);
            // new file name
            path = g_build_filename(fs_uae_state_dir(), "CDTV Storage.nvr", NULL);
        }
        amiga_set_option("flash_file", path);
        free(path);
    }
    free(state_base_name);

    amiga_set_save_image_dir(fs_uae_state_dir());
    amiga_set_module_ripper_dir(fs_uae_module_ripper_dir());
}

void fs_uae_set_uae_paths(void)
{
    fs_log("fs_uae_set_uae_paths\n");
    /* Without ROMs: the emulation core looks for a ROM given by name alone
     * in the last ROM path, which stays the Kickstarts directory. */
    const char *rom_paths[MAX_PATHS + 1] = {};
    for (int i = 0, k = 0; i < MAX_PATHS; i++) {
        const char *path = g_paths[FS_UAE_ROM_PATHS].path[i];
        if (path && !(fs_uae_roms_dir() &&
                strcmp(path, fs_uae_roms_dir()) == 0)) {
            rom_paths[k++] = path;
        }
    }
    amiga_set_paths(rom_paths,
            g_paths[FS_UAE_FLOPPY_PATHS].path,
            g_paths[FS_UAE_CD_PATHS].path,
            g_paths[FS_UAE_HD_PATHS].path);

    static const char *library_dirs[2];
    library_dirs[0] = fs_uae_plugins_dir();
    library_dirs[1] = NULL; // terminates the list
    amiga_set_native_library_dirs(library_dirs);

    // find path for built-in drive sounds
    char *path = fs_get_program_data_file("floppy_sounds");
    if (path) {
        fs_log("found \"built-in\" driveclick directory at %s\n", path);
        amiga_set_builtin_driveclick_path(path);
        free(path);
    }
    else {
        fs_log("did not find \"built-in\" driveclick directory\n");
    }

    // find path for custom drive sounds
    path = g_build_filename(fs_uae_base_dir(), "Floppy Sounds", NULL);
    amiga_set_floppy_sounds_dir(path);
    free(path);
}

/* FS-UAE Launcher's settings file, found as the launcher and FS-UAE 5 find
 * it: Settings.ini at the top of the base directory if it exists, else
 * Data/Settings.ini (where the launcher kept it before 3.3.0). */
static char *settings_file_path(void)
{
    char *path = g_build_filename(fs_uae_base_dir(), "Settings.ini", NULL);
    if (fs_path_exists(path)) {
        return path;
    }
    g_free(path);
    return g_build_filename(fs_uae_base_dir(), "Data", "Settings.ini", NULL);
}

/* screenshots_output_dir from the configuration or the command line, else
 * from [settings] in FS-UAE Launcher's settings file (the only key FS-UAE
 * reads there), else the default screenshots directory. The directory is
 * created when a screenshot is taken. */
void fs_uae_configure_screenshots_dir(void)
{
    const char *value = fs_config_get_const_string(
            OPTION_SCREENSHOTS_OUTPUT_DIR);
    if (value) {
        fs_log("Screenshots: screenshots_output_dir from the configuration: "
                "%s\n", value);
        return;
    }
    char *settings_file = settings_file_path();
    fs_ini_file *ini_file = fs_ini_file_open(settings_file);
    if (ini_file) {
        char *setting = fs_ini_file_get_value(ini_file, "settings",
                OPTION_SCREENSHOTS_OUTPUT_DIR);
        fs_ini_file_destroy(ini_file);
        if (setting && setting[0]) {
            fs_log("Screenshots: screenshots_output_dir from %s: %s\n",
                    settings_file, setting);
            fs_config_set_string(OPTION_SCREENSHOTS_OUTPUT_DIR, setting);
            g_free(setting);
            g_free(settings_file);
            return;
        }
        g_free(setting);
    }
    g_free(settings_file);
    char *default_dir = fs_uae_screenshotdir_get_default();
    if (default_dir == NULL) {
        fs_log("Screenshots: WARNING: no default directory (no home "
                "directory)\n");
        return;
    }
    fs_log("Screenshots: the default directory: %s\n", default_dir);
    fs_config_set_string(OPTION_SCREENSHOTS_OUTPUT_DIR, default_dir);
    g_free(default_dir);
}
