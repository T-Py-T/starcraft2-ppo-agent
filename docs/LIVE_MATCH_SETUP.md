# Live match setup

This page is the single reference for what each workflow runs, which map it
loads, and which environment variable changes it. Only the first row runs
without StarCraft II. Every other row needs a licensed StarCraft II install, the
Battle.net account that owns it, and a genuine `.SC2Map` archive. This
repository does not ship or generate maps.

Map, race, and difficulty defaults live in [`src/config.py`](../src/config.py).

## Goal to command to map

| Goal | Command / script | Default map | Config / env override |
| --- | --- | --- | --- |
| Headless verification | `make test` | None | `SC2_RUNTIME_DIR` |
| Client smoke test | `make test-bot` (`src/test_bot.py`) | `Simple64` | `SC2_TEST_MAP` |
| PPO training | `make train` (`src/trainppo.py`) | `AbyssalReefLE` | `SC2_TRAIN_MAP` |
| Continued checkpoint training | `make train-mlpp` (`src/load-train-mlpp.py`) | `AbyssalReefLE` | `SC2_TRAIN_MAP`; the checkpoint to continue from is `SC2_MODEL_PATH` |
| Checkpoint evaluation | `make test-model` (`src/test_model.py`) | `AbyssalReefLE` | `SC2_MODEL_PATH` or `--model`; map from `SC2_TRAIN_MAP` |

Training, continued training, and evaluation all drive the same bot child,
[`src/incredibot-sct.py`](../src/incredibot-sct.py), so they share the training
map. The smoke test runs a separate trivial bot on the smaller map, which makes
it the quickest way to see whether the client launches at all.

## Platform matrix

| Platform | Headless tests | Live match |
| --- | --- | --- |
| Windows 10 or 11 | Supported | Supported: the path the scripts target |
| macOS | Supported natively | Inside a Windows virtual machine; CrossOver is experimental |
| Linux or WSL | Supported natively | Experimental |

### Windows (supported live target)

1. Install StarCraft II with the Battle.net launcher and start it once so it
   finishes updating.
2. Install Python 3.11 or 3.12 and [`uv`](https://docs.astral.sh/uv/).
3. Install dependencies from the repository root:

   ```powershell
   uv sync --locked --extra dev
   make test
   ```

4. Put genuine map archives where StarCraft II looks for them, under
   `$env:SC2PATH\Maps`. For the smoke test map:

   ```powershell
   Set-Location run/windows
   .\download_maps_simple.ps1     # creates folders; downloads nothing
   uv run create_simple_map.py    # copies Maps/Simple64.SC2Map, or $env:SC2_MAP_SOURCE
   Set-Location ../..
   ```

   Copy `AbyssalReefLE.SC2Map` into the same folder for training and
   evaluation.
5. If StarCraft II is not under `C:\Program Files (x86)\StarCraft II`, set
   `SC2PATH` to the install folder.
6. Run `make test-bot`. When the client opens and the match ends, run
   `make train`, then `make test-model` with a checkpoint you trained.

More detail: [`run/windows/README.md`](../run/windows/README.md).

### macOS (headless native, live in a Windows VM)

1. Run the headless gate natively:

   ```bash
   uv sync --locked --extra dev
   make test
   make lint
   make type-check
   ```

2. For a live match, create a Windows 10 or 11 virtual machine, install
   StarCraft II, Python, Git, and `uv` inside it, and follow the Windows steps
   there.
3. CrossOver and Wine are experimental. The `src/sc2_crossover_launcher*.py`
   scripts and `run/macos/setup_maps.py` are kept for comparison only. If you
   try this route, export `SC2_MACOS_WINE_EXE` and `SC2PATH` instead of editing
   paths into source, then run `make check-env`. Keep the VM as the reference
   when a compatibility-layer run fails.

More detail: [`run/macos/README.md`](../run/macos/README.md).

### Linux or WSL (headless native, live experimental)

1. Run the headless gate natively, as on macOS. The lockfile resolves `torch`
   to CPU wheels on Linux.
2. For an experimental live run, set `SC2PATH` to an install that the Linux or
   WSL Python process can reach, such as a native Linux StarCraft II package
   under `~/StarCraftII`.
3. Run `uv run python run/linux/download_maps.py`. It copies genuine maps from
   folders `python-sc2` already knows; it downloads nothing.
4. Run `make check-env`, then `make test-bot`. Fall back to Windows when this
   path fails.

More detail: [`run/linux/README.md`](../run/linux/README.md).

## Environment variables

| Variable | Read by | Default | Effect |
| --- | --- | --- | --- |
| `SC2PATH` | `python-sc2`, `src/config.py` | Detected per platform | StarCraft II install folder; maps load from its `Maps` subfolder. An explicit value takes priority over detection. |
| `SC2_MAP_SOURCE` | `run/windows/create_simple_map.py` | `Maps/Simple64.SC2Map` | Source archive copied into the install's `Maps` folder. |
| `SC2_MAPS_FALLBACK` | Set by `src/config.py` | Project `Maps/` folder | Records where project maps are kept. No script loads maps from it; copy maps into `SC2PATH/Maps`. |
| `SC2_RUNTIME_DIR` | `src/ipc.py` | `src/.runtime/` | Folder for `request.npz`, `response.npz`, and `results.txt`. Use one per learner process. |
| `SC2_TRAIN_MAP` | `src/config.py` | `AbyssalReefLE` | Map for training, continued training, and evaluation. |
| `SC2_TEST_MAP` | `src/config.py` | `Simple64` | Map for the client smoke test. |
| `SC2_DIFFICULTY` | `src/config.py` | `Easy` | Built-in Zerg opponent level; a `sc2.data.Difficulty` member name such as `VeryEasy`, `Medium`, or `Hard`. |
| `SC2_MODEL_PATH` | `src/config.py`, `src/test_model.py`, `src/load-train-mlpp.py` | `models/latest.zip` | Checkpoint to evaluate, or to continue training from. For evaluation, `--model` takes priority. |
| `SC2_REPLAY_DIR` | `src/config.py` | `replays/` | Folder for per-step PNG frames while `SAVE_REPLAY` is true; created on demand. |
| `SC2_HEADLESS` | `src/incredibot-sct.py` | Set to `1` by `Sc2Env` | Hides the OpenCV preview window. Run the bot directly without it to see the window. |
| `WANDB_MODE` | `wandb`, set by `src/config.py` | `offline` | `src/config.py` forces offline mode at import, so runs never upload by default. |
| `WANDB_ENTITY` | `src/trainppo.py`, `src/load-train-mlpp.py` | Unset | Weights & Biases entity; unset uses your account default. |

Relative paths resolve against the working directory you start the command
from. Run commands from the repository root.

## Recording a live run

No live result is published here. To record one without committing maps,
replays, or checkpoints, follow
[`results/evidence-template-v1/`](../results/evidence-template-v1/). For how the
learner and bot exchange messages, see [ARCHITECTURE.md](ARCHITECTURE.md).
