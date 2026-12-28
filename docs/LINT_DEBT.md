# Lint debt and the Ruff gate

This page records the Ruff findings the tree used to carry, how they were
cleared, and how the gate now keeps the count at zero.

## The historical baseline: 66 findings

Ruff 0.16.7 reported 66 findings across `src/` and `run/`. The headless test
suite under `tests/` was already clean.

| Rule | Count | What it flags | Where it appeared |
| --- | ---: | --- | --- |
| `BLE001` | 20 | `except Exception` that hides unrelated errors | CrossOver launchers, diagnostic scripts, live smoke-test bots, `run/linux/download_maps.py` |
| `I001` | 19 | Unsorted import blocks | Most scripts in `src/`, including the training and evaluation entry points |
| `EXE001` | 15 | A shebang on a file without the executable bit | Every script in `run/` and the diagnostic and launcher scripts in `src/` |
| `PLW1510` | 9 | `subprocess.run` without an explicit `check` | CrossOver launchers and diagnostic scripts |
| `RUF100` | 2 | A `noqa` comment that suppresses nothing | `run/linux/download_maps.py`, `run/windows/create_simple_map.py` |
| `RUF012` | 1 | A mutable class attribute without `ClassVar` | `Sc2Env.metadata` in `src/sc2env.py` |

Reproduce the count on a revision from before the cleanup with:

```bash
uv run ruff check src/ run/ --statistics
```

## How this differs from the GitRoll findings

[`gitroll-triage.md`](gitroll-triage.md) closed 47 findings from an external
GitRoll scan, filed as Issues #4 through #15. Those findings were mostly code
smells and safety defects: wildcard imports, constant f-strings, bare `except`,
builtin shadowing, blocking file access in async code, and pickle-based IPC.
They were fixed before this baseline was measured.

The 66 Ruff findings are a separate, later set. They come from Ruff's own rule
set, not from GitRoll. No finding appears in both lists.

## How the 66 findings were resolved

Each rule was fixed at its source. No rule was disabled, no per-file ignore was
added, and no `noqa` comment was introduced.

- `BLE001`: each handler now catches the exceptions the guarded call can raise,
  such as `OSError` and `subprocess.SubprocessError` around launches and file
  checks, or `RuntimeError` and `ValueError` around map lookup and `run_game`.
  Sockets in the probe scripts close through `with` blocks.
- `I001`: import blocks were sorted with `ruff check --fix`.
- `EXE001`: scripts that keep a shebang are tracked as executable in Git.
- `PLW1510`: calls that inspect `returncode` pass `check=False` explicitly.
- `RUF100`: the unused `noqa` comments were removed. The two map setup scripts
  now change `sys.path` and nothing else before the `config` import, so the
  pinned `E402` check passes without them.
- `RUF012`: the redundant `Sc2Env.metadata` override was removed, so the
  environment inherits `gymnasium.Env.metadata`.

The cleanup also fixed two defects in `run/linux/download_maps.py`: the map-name
list no longer shadows the imported `sc2.maps` module, and the list now includes
the training map, `AbyssalReefLE`.

## How the zero baseline is enforced

| Layer | What it runs |
| --- | --- |
| `pyproject.toml` | `[tool.ruff]` and `[tool.ruff.lint]` pin the target version and the selected rules (`E4`, `E7`, `E9`, `F`, `I`, `BLE`, `EXE`, `PLW1510`, `RUF012`, `RUF100`), so every machine and Ruff release checks the same rules. |
| `make lint-core` | `ruff check` on the IPC-critical modules: `src/config.py`, `src/ipc.py`, `src/sc2env.py`, and `tests/`. Use it for a fast check while changing the protocol. |
| `make lint` | `ruff check src/ run/ tests/`, the full tree. |
| `.pre-commit-config.yaml` | The `ruff-check` hook runs on every commit alongside `check-yaml`, `check-merge-conflict`, and `gitleaks`. |
| `scripts/ci-local.sh` | Runs `make lint`, `make type-check`, and `make ci-test`. The hosted workflow calls this script, so a local run reproduces the CI gate. |

A new finding fails `make lint` and the CI gate. Fix it in the same change. If a
rule is wrong for a specific line, explain why in a short comment next to a
targeted `noqa` instead of widening an ignore list.
