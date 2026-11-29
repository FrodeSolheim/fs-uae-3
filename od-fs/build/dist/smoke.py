#!/usr/bin/env python3
"""The dist smoke test: starts a Linux dist and checks the build header at the top of its log file.

Usage: smoke.py [--out DIR] [--seconds SECONDS] [--version VERSION] [--origin ORIGIN]
                [--commit COMMIT] <archive or dist directory> <triplet>

Unpacks the dist (a .tar.xz, or a dist directory as it is), starts FS-UAE from it headless (SDL's
offscreen video driver and dummy audio driver) through the proxy at the top (FS-UAE/FS-UAE, which
starts FS-UAE/Libs/<triplet>/fs-uae-3) with a base directory of its own and no configuration, lets
it run for a while, and stops it. It then checks:

- that it started at all: a proxy that does not find the program, or a missing or broken bundled
  library, stops it before main();
- the build header at the top of Logs/FS-UAE-3.log.txt in the base directory: the version (the
  one given, or the archive name's), the origin and the commit (when given), the triplet, and that
  it runs with the SDL version it was built with (the bundled SDL2, not the system's).

Exits with 1 and a list of what is wrong if a check fails. The output (the unpacked dist, the base
directory, the log and FS-UAE's stdout) goes in --out (default: a temporary directory, removed
afterwards). The dist workflow (.github/workflows/dist.yml) runs it for the Linux x86_64 dist; it
can be run by hand on a machine that runs the dist's architecture. The machine needs the libraries
a dist takes from the system (see EXCLUDED in linux_libs.py): on Ubuntu, libgl1, libegl1 and
libasound2 (libasound2t64 on 24.04 and newer).

Only the Python standard library is used (Python 3.9 or newer).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from check import OS_ARCHES, TOP_DIR, VERSION_PATTERN

LOG_FILE = Path("Logs") / "FS-UAE-3.log.txt"


class SmokeError(Exception):
    pass


def unpack(path: Path, out_dir: Path) -> Path:
    """The dist directory: the unpacked archive, or path itself."""
    if path.is_dir():
        return path
    dist_dir = out_dir / "dist"
    dist_dir.mkdir()
    with tarfile.open(path) as tf:
        if sys.version_info >= (3, 12):
            tf.extractall(dist_dir, filter="data")
        else:
            tf.extractall(dist_dir)
    return dist_dir


def run(executable: Path, out_dir: Path, seconds: float) -> int | None:
    """Runs FS-UAE for the given time (or until it exits) and returns its exit code, or None when
    it was still running and stopped."""
    base_dir = out_dir / "base"
    base_dir.mkdir()
    env = dict(os.environ)
    env.update(
        {
            "HOME": str(out_dir / "home"),
            "SDL_VIDEODRIVER": "offscreen",
            "SDL_AUDIODRIVER": "dummy",
        }
    )
    with (out_dir / "stdout.txt").open("wb") as stdout:
        process = subprocess.Popen(
            [str(executable), f"--base-dir={base_dir}"],
            stdout=stdout,
            stderr=subprocess.STDOUT,
            env=env,
            cwd=out_dir,
        )
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            code = process.poll()
            if code is not None:
                return code
            time.sleep(0.5)
        process.send_signal(signal.SIGTERM)
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    return None


def header_fields(lines: list[str]) -> dict[str, str]:
    """The "<name>: <value>" lines of the build header (the indented lines after the first)."""
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if not line.startswith("  "):
            break
        name, _, value = line.strip().partition(": ")
        fields[name] = value
    return fields


def check(args: argparse.Namespace, out_dir: Path) -> list[str]:
    failures = []
    os_arch = OS_ARCHES.get(args.triplet, "")
    if not os_arch.startswith("Linux_"):
        raise SmokeError(f"not a Linux triplet: {args.triplet}")
    version = args.version
    if version is None and not args.path.is_dir():
        match = re.fullmatch(rf"FS-UAE_({VERSION_PATTERN})_{os_arch}\.tar\.xz", args.path.name)
        version = match.group(1) if match else None
    dist_dir = unpack(args.path, out_dir)
    executable = dist_dir / TOP_DIR / "FS-UAE"
    if not executable.is_file():
        raise SmokeError(f"no {executable.relative_to(dist_dir)} in the dist")

    code = run(executable, out_dir, args.seconds)
    stdout = (out_dir / "stdout.txt").read_text(errors="replace")
    if code is not None and code != 0:
        failures.append(f"FS-UAE exited with {code} (see stdout.txt): {stdout[-500:].strip()}")
    log_file = out_dir / "base" / LOG_FILE
    if not log_file.is_file():
        failures.append(f"FS-UAE wrote no {LOG_FILE}")
        return failures
    lines = log_file.read_text(errors="replace").splitlines()
    first = lines[0] if lines else ""
    if not first.startswith("FS-UAE version "):
        failures.append(f"{LOG_FILE} does not start with the build header, but with: {first}")
        return failures
    found_version = first[len("FS-UAE version ") :]
    if version is not None and found_version != version:
        failures.append(f"The build header has the version {found_version}, not {version}")
    fields = header_fields(lines)
    expected = {"Triplet": args.triplet, "Origin": args.origin, "Commit": args.commit}
    for name, value in expected.items():
        if value is not None and fields.get(name) != value:
            found = fields.get(name)
            failures.append(f"The build header has the {name.lower()} {found}, not {value}")
    built_with = re.match(r"SDL ([\d.]+)", fields.get("Built with", ""))
    running_with = re.match(r"SDL ([\d.]+)", fields.get("Running with", ""))
    if built_with is None or running_with is None:
        failures.append("The build header has no Built with or Running with SDL version")
    elif built_with.group(1) != running_with.group(1):
        failures.append(
            f"FS-UAE runs with SDL {running_with.group(1)}, not the bundled SDL "
            f"{built_with.group(1)} it was built with"
        )
    if not failures:
        print("\n".join(lines[: len(fields) + 1]))
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, help="where the output goes (default: a temporary one)")
    parser.add_argument(
        "--seconds", type=float, default=20, help="how long FS-UAE runs (default: 20)"
    )
    parser.add_argument("--version", help="the version (default: the archive name's)")
    parser.add_argument("--origin", help="the origin the build header must have (default: any)")
    parser.add_argument("--commit", help="the commit the build header must have (default: any)")
    parser.add_argument("path", type=Path, help="dist archive (.tar.xz) or dist directory")
    parser.add_argument("triplet", help="the triplet the dist is for, e.g. x86_64-linux-gnu")
    args = parser.parse_args()
    args.path = args.path.resolve()

    temp_dir = None
    if args.out is None:
        temp_dir = tempfile.mkdtemp(prefix="fs-uae-smoke-")
        out_dir = Path(temp_dir)
    else:
        out_dir = args.out.resolve()
        if out_dir.exists() and any(out_dir.iterdir()):
            parser.error(f"{out_dir} is not empty")
        out_dir.mkdir(parents=True, exist_ok=True)
    try:
        failures = check(args, out_dir)
    except SmokeError as e:
        failures = [str(e)]
    finally:
        if temp_dir is not None:
            shutil.rmtree(temp_dir, ignore_errors=True)
    if failures:
        print(f"Smoke test failed for {args.path}:")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(f"Smoke test passed for {args.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
