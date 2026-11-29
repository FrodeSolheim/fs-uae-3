Default: base_dir in Paths.ini
Example: /path/to/dir

Chooses the base directory for this run, instead of the data directory and
its Paths.ini. That folder's own Paths.ini is read; without one, the folders
in it are detected for this run only, and nothing is written. Takes
precedence over the FS_UAE_BASE_DIR environment variable. Has effect only on
the command line (--base-dir=/path/to/dir) or in the configuration file given
to FS-UAE, not in Default.fs-uae or Host.fs-uae. See Paths and directories.
