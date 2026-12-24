# Contributing

Lean index for code and documentation pull requests. **Do not** use this page to report security vulnerabilities — follow [SECURITY.md](SECURITY.md) instead.

## Local checks

Use the [README](README.md) quick start, then run the headless gate before opening a PR:

```bash
uv sync --locked --extra dev
make test
make type-check
make lint
```

Or run the same gate CI runs in one step:

```bash
./scripts/ci-local.sh                      # Python 3.12 by default
PYTHON_VERSION=3.11 ./scripts/ci-local.sh  # the other CI matrix version
```

`make lint`, `make type-check`, and `make ci-test` are all enforced in CI when the hosted GitHub Actions workflows run. `./scripts/ci-local.sh` calls those three targets in that order, so a green local run reproduces the hosted gate. `make lint-core` checks only the IPC-critical modules (`src/config.py`, `src/ipc.py`, `src/sc2env.py`) and `tests/`, for a quick pass while you work on the protocol.

The Ruff rule set is pinned in [`pyproject.toml`](pyproject.toml), so macOS and Linux check the same rules. The `ruff-check` pre-commit hook uses it on every commit once you run `pre-commit install`.

Live `make train`, `make test-bot`, and `make test-model` workflows need a licensed StarCraft II install and genuine maps; they are optional for most protocol and environment changes.

## Reference

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): IPC invariants, failure modes, and what to check when reviewing a protocol change.
- [`docs/LIVE_MATCH_SETUP.md`](docs/LIVE_MATCH_SETUP.md): which map, platform, and setup each live goal needs.
- [`docs/LINT_DEBT.md`](docs/LINT_DEBT.md): the Ruff gate baseline and how the earlier findings were resolved.

## Pull requests

- Target the `main` branch with a focused change and a short description.
- Keep API keys, Weights & Biases tokens, credentials, maps, checkpoints, and unredacted run exports out of commits (see [SECURITY.md](SECURITY.md)).
- Update the docs when a change alters behavior or a command.

## License

Contributions are accepted under the same [MIT License](LICENSE) as the project. StarCraft II, BurnySC2, and other dependencies remain under their own licenses and terms.
