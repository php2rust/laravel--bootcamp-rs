# Instructions for agents

Read [README.md](README.md) first.
Keep changes focused, preserve the documented application behavior, and
retain upstream license and copyright notices. Report the checks actually
run. Do not commit generated build output.

## Checks

Run `python scripts/port_check.py` before every commit: nightly rustfmt check,
`cargo clippy --workspace --all-targets -- -D warnings` and
`cargo test --workspace --all-features`. It must pass.

## Binary files

Never add or commit binary files. No exceptions.

This rule covers all tracked files, including executables, libraries, build
output, archives, databases, raster images, fonts, media, and test fixtures.
Use text SVG source for icons. Generate binary test data from source during
tests and keep the generated files ignored. Do not use Git LFS or encode a
binary file merely to bypass this rule.

The rule applies to repository contents. Local builds and tests may create
ignored binary output; never stage or commit that output.

