// The proxy is FS-UAE at the top of the Linux dist. It replaces itself
// (execv) with the real executable, Libs/<triplet>/fs-uae-3, which so gets
// the proxy's process, command line, standard handles and exit code. It is a
// program and not a shell script because file managers (GNOME Files, ...)
// open scripts in a text editor, or in a terminal, instead of running them.
//
// FS-UAE Launcher's proxy (build/linux/proxy.c in fs-uae-launcher) with
// another path. FS-UAE Suite renames it to FS-UAE-3: nothing depends on its
// name. The dist (od-fs/build/dist/assemble.sh) builds it for one triplet
// (-DTRIPLET=...), statically and not as PIE: a static program needs no
// particular glibc version, and file managers see a non-PIE program as an
// executable (some saw PIE programs as shared libraries and would not run
// them).

#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#ifndef TRIPLET
#error TRIPLET must be defined
#endif

// The path is kept in the program as one string (used), which the dist check
// looks for: GCC copies a constant string from instructions, in pieces.
__attribute__((used)) static const char REAL_EXE[] = "Libs/" TRIPLET "/fs-uae-3";

int main(int argc, char **argv)
{
    char path[PATH_MAX];
    ssize_t n = readlink("/proc/self/exe", path, sizeof(path) - 1);
    if (n < 0) {
        perror("FS-UAE: /proc/self/exe");
        return 127;
    }
    path[n] = '\0';
    char *slash = strrchr(path, '/');
    if (slash == NULL ||
        (size_t)(slash + 1 - path) + strlen(REAL_EXE) >= sizeof(path)) {
        fprintf(stderr, "FS-UAE: path too long: %s\n", path);
        return 127;
    }
    strcpy(slash + 1, REAL_EXE);

    // The real path as argv[0] too: FS-UAE 3 finds its own directory (and
    // so fs-uae.dat, ../../Locale and a portable directory) from argv[0] on
    // Linux, however the proxy was started.
    char *no_args[] = {path, NULL};
    if (argc > 0) {
        argv[0] = path;
    } else {
        argv = no_args;
    }
    execv(path, argv);
    fprintf(stderr, "FS-UAE: could not start %s: ", path);
    perror(NULL);
    return 127;
}
