#!/usr/bin/env python3
"""The port check: every gate a change must pass, in one command.

Standard library only; Windows and Linux; runs from any directory and needs
nothing outside this repository. It runs:

  1. cargo +nightly fmt --all --check   (rustfmt.toml has nightly-only options)
  2. cargo clippy --workspace --all-targets -- -D warnings
     (the same with --all-features too, once the package declares features)
  3. cargo test --workspace --all-features

Every check runs even after a failure; the failures are listed at the end and
the exit status is non-zero if any failed.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import tomllib

ROOT = Path(__file__).resolve().parent.parent

# rustfmt.toml's unstable options need a nightly rustfmt.
FMT_TOOLCHAIN = "nightly"


def has_features(manifest: Path = ROOT / "Cargo.toml") -> bool:
    """Whether the package declares any Cargo features."""
    with manifest.open("rb") as handle:
        return bool(tomllib.load(handle).get("features"))


def commands() -> list[list[str]]:
    clippy = ["cargo", "clippy", "--workspace", "--all-targets"]
    checks = [
        ["cargo", f"+{FMT_TOOLCHAIN}", "fmt", "--all", "--check"],
        [*clippy, "--", "-D", "warnings"],
    ]
    if has_features():
        checks.append([*clippy, "--all-features", "--", "-D", "warnings"])
    checks.append(["cargo", "test", "--workspace", "--all-features"])
    return checks


def run_checks(checks: list[list[str]]) -> int:
    env = dict(os.environ)
    # A wrapper set in the caller's shell (e.g. sccache) may not be installed.
    env.pop("RUSTC_WRAPPER", None)
    failed: list[str] = []
    for command in checks:
        line = " ".join(command)
        print(f"\n==> {line}", flush=True)
        started = time.monotonic()
        try:
            code = subprocess.run(command, cwd=ROOT, env=env, check=False).returncode
        except OSError as error:
            print(f"cannot run: {error}", flush=True)
            code = 127
        print(f"<== exit {code} in {time.monotonic() - started:.1f}s", flush=True)
        if code != 0:
            failed.append(line)
    print()
    if failed:
        print("Failed checks:")
        for line in failed:
            print(f"  - {line}")
        return 1
    print(f"All {len(checks)} checks passed.")
    return 0


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    return run_checks(commands())


if __name__ == "__main__":
    sys.exit(main())
