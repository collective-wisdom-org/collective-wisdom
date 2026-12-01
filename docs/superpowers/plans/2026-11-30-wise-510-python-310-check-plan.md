# WISE-510 plan: Python 3.10 check in install.sh

Spec: [design](../specs/2026-11-30-wise-510-python-310-check-design.md). Test command: `python3 -I -m pytest -q agent-team/scripts`.

## Task 1: install.sh check and README

- `install.sh`, `machine_install`, right after the `HOME` check: read `python3`'s major.minor, compare in bash, refuse with one stderr line and exit 1 when `python3` is missing or older than 3.10. Runs under `--dry-run` too.
- `README.md`: § Requirements and Quick start step 1 say "Python 3.10 or newer".

## Task 2: test

- `test_install_machine.py`: `install` takes an optional `python=` that writes a stub `python3` first on `PATH` (a version to print, or a failing stub for "not found"). One table-driven test: 2.7, 3.9, failing stub, each with and without `--dry-run`; exit 1, the `Refusing: python3 ...` line with the found version, no `Traceback`, `HOME` unchanged.

## Task 3: verify

- Full test suite, `shellcheck install.sh`, and a dry run from a scratch clone with a stub `python3` reporting 3.9 (refusal line, exit 1) and with the real one (usual plan).
