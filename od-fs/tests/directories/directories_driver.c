/*
 * Test driver for fsuae-directories.c, run by test_directories.py.
 *
 * Fills in the input structure from the command line (the callbacks give the paths passed to it),
 * calls resolve and, if asked, the create calls, and prints the result as key=value lines. With
 * --print-user-locations it prints the per-user locations layer's result instead.
 *
 * Copyright (c) 2026 Frode Solheim
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#include "fsuae-directories.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_CREATE_DIRS 32

typedef struct driver_t {
    const char *home_dir;
    bool has_user_locations;
    fsuae_directories_user_locations_t locations;
    const char *paths_ini_before_publish;
    int home_dir_calls;
    int user_locations_calls;
} driver_t;

static bool copy_string(char *buffer, size_t size, const char *value)
{
    if (strlen(value) >= size) {
        return false;
    }
    strcpy(buffer, value);
    return true;
}

static bool get_home_dir(void *user_data, char *buffer, size_t size)
{
    driver_t *driver = (driver_t *)user_data;
    driver->home_dir_calls += 1;
    if (driver->home_dir == NULL) {
        return false;
    }
    return copy_string(buffer, size, driver->home_dir);
}

static bool get_user_locations(void *user_data, fsuae_directories_user_locations_t *locations)
{
    driver_t *driver = (driver_t *)user_data;
    driver->user_locations_calls += 1;
    if (!driver->has_user_locations) {
        return false;
    }
    *locations = driver->locations;
    return true;
}

// Creates Paths.ini with the given file's contents, as another product would.
static void before_publish(void *user_data, const char *paths_ini)
{
    driver_t *driver = (driver_t *)user_data;
    if (driver->paths_ini_before_publish == NULL) {
        return;
    }
    FILE *in = fopen(driver->paths_ini_before_publish, "rb");
    FILE *out = fopen(paths_ini, "wb");
    if (in == NULL || out == NULL) {
        fprintf(stderr, "before_publish: could not copy to %s\n", paths_ini);
        exit(2);
    }
    char buffer[4096];
    size_t count;
    while ((count = fread(buffer, 1, sizeof(buffer), in)) > 0) {
        fwrite(buffer, 1, count, out);
    }
    fclose(in);
    fclose(out);
}

static void print_error(const char *prefix, const fsuae_directories_error_t *error)
{
    printf("%s=%s\n", prefix, fsuae_directories_get_error_name(error->code));
    printf("%s_path=%s\n", prefix, error->path);
    printf("%s_line=%d\n", prefix, error->line);
    printf("%s_message=%s\n", prefix, error->message);
}

static int print_user_locations(void)
{
    static fsuae_directories_user_locations_t locations;
    char home_dir[FSUAE_DIRECTORIES_PATH_MAX];
    if (!fsuae_directories_get_home_dir(NULL, home_dir, sizeof(home_dir))) {
        strcpy(home_dir, "<none>");
    }
    printf("home_dir=%s\n", home_dir);
    if (!fsuae_directories_get_user_locations(NULL, &locations)) {
        printf("user_locations=<none>\n");
        return 0;
    }
    printf("data_dir=%s\n", locations.data_dir);
    printf("documents_dir=%s\n", locations.documents_dir);
    printf("base_dir_files=");
    for (int i = 0; i < locations.base_dir_file_count; i++) {
        printf("%s%s", i > 0 ? ";" : "", locations.base_dir_files[i]);
    }
    printf("\n");
    return 0;
}

static int find_known_dir(const char *key)
{
    for (int i = 0; i < FSUAE_DIRECTORIES_KNOWN_DIR_COUNT; i++) {
        if (strcmp(fsuae_directories_get_key((fsuae_directories_known_dir_t)i), key) == 0) {
            return i;
        }
    }
    fprintf(stderr, "unknown known directory: %s\n", key);
    exit(2);
}

static const char *next_arg(int argc, char *argv[], int *i)
{
    if (*i + 1 >= argc) {
        fprintf(stderr, "%s needs a value\n", argv[*i]);
        exit(2);
    }
    *i += 1;
    return argv[*i];
}

int main(int argc, char *argv[])
{
    static driver_t driver;
    static fsuae_directories_result_t result;
    fsuae_directories_input_t input;
    fsuae_directories_input_init(&input);
    input.get_home_dir = get_home_dir;
    input.get_user_locations = get_user_locations;
    input.user_data = &driver;
    bool create_startup_dirs = false;
    int create_dirs[MAX_CREATE_DIRS];
    int create_dir_count = 0;

    for (int i = 1; i < argc; i++) {
        const char *arg = argv[i];
        if (strcmp(arg, "--print-user-locations") == 0) {
            return print_user_locations();
        } else if (strcmp(arg, "--timestamp") == 0) {
            input.timestamp = next_arg(argc, argv, &i);
        } else if (strcmp(arg, "--exe-dir") == 0) {
            input.exe_dir = next_arg(argc, argv, &i);
        } else if (strcmp(arg, "--env-base-dir") == 0) {
            input.env_base_dir = next_arg(argc, argv, &i);
        } else if (strcmp(arg, "--base-dir-option") == 0) {
            input.base_dir_option = next_arg(argc, argv, &i);
        } else if (strcmp(arg, "--no-write") == 0) {
            input.allow_write = false;
        } else if (strcmp(arg, "--home-dir") == 0) {
            driver.home_dir = next_arg(argc, argv, &i);
        } else if (strcmp(arg, "--data-dir") == 0) {
            driver.has_user_locations = true;
            copy_string(driver.locations.data_dir, FSUAE_DIRECTORIES_PATH_MAX,
                        next_arg(argc, argv, &i));
        } else if (strcmp(arg, "--documents-dir") == 0) {
            copy_string(driver.locations.documents_dir, FSUAE_DIRECTORIES_PATH_MAX,
                        next_arg(argc, argv, &i));
        } else if (strcmp(arg, "--base-dir-file") == 0) {
            int n = driver.locations.base_dir_file_count;
            if (n == FSUAE_DIRECTORIES_MAX_BASE_DIR_FILES) {
                fprintf(stderr, "too many base-dir files\n");
                return 2;
            }
            copy_string(driver.locations.base_dir_files[n], FSUAE_DIRECTORIES_PATH_MAX,
                        next_arg(argc, argv, &i));
            driver.locations.base_dir_file_count = n + 1;
        } else if (strcmp(arg, "--test-paths-ini-before-publish") == 0) {
            driver.paths_ini_before_publish = next_arg(argc, argv, &i);
            input.test_before_publish = before_publish;
        } else if (strcmp(arg, "--test-no-replace-rename-unsupported") == 0) {
            input.test_no_replace_rename_unsupported = true;
        } else if (strcmp(arg, "--create-startup-dirs") == 0) {
            create_startup_dirs = true;
        } else if (strcmp(arg, "--create-dir") == 0) {
            if (create_dir_count == MAX_CREATE_DIRS) {
                fprintf(stderr, "too many --create-dir\n");
                return 2;
            }
            create_dirs[create_dir_count++] = find_known_dir(next_arg(argc, argv, &i));
        } else {
            fprintf(stderr, "unknown argument: %s\n", arg);
            return 2;
        }
    }

    bool resolved = fsuae_directories_resolve(&input, &result);
    print_error("error", &result.error);
    printf("home_dir_called=%d\n", driver.home_dir_calls > 0);
    printf("user_locations_called=%d\n", driver.user_locations_calls > 0);
    if (!resolved) {
        return 0;
    }
    printf("lookup=%s\n", fsuae_directories_get_lookup_name(result.lookup));
    printf("paths_ini_status=%s\n",
           fsuae_directories_get_paths_ini_status_name(result.paths_ini_status));
    printf("paths_ini=%s\n", result.paths_ini);
    printf("base_dir=%s\n", result.base_dir);
    for (int i = 0; i < FSUAE_DIRECTORIES_KNOWN_DIR_COUNT; i++) {
        printf("%s=%s\n", fsuae_directories_get_key((fsuae_directories_known_dir_t)i),
               result.known_dirs[i]);
    }
    printf("settings_file=%s\n", result.settings_file);

    fsuae_directories_error_t error;
    memset(&error, 0, sizeof(error));
    bool created = true;
    if (create_startup_dirs) {
        created = fsuae_directories_create_startup_dirs(&result, &error);
    }
    for (int i = 0; created && i < create_dir_count; i++) {
        created = fsuae_directories_create_dir(
            &result, (fsuae_directories_known_dir_t)create_dirs[i], &error);
    }
    if (create_startup_dirs || create_dir_count > 0) {
        print_error("create_error", &error);
    }
    return 0;
}
