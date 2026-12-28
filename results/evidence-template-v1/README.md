# Evidence packet template, version 1

This folder defines how to record a future offline StarCraft II training or
evaluation run. It is a template, not a result.

**Nothing here claims a result.** This repository contains no win rate, no
episode return, no checkpoint, no replay, and no `.SC2Map` archive.
[`environment.example.json`](environment.example.json) is marked
`template-only-no-run-claimed` and holds no measured values.

## What a packet contains

A packet is one folder, `results/<packet-id>/`, with three JSON files and
nothing binary.

| File | Source | Purpose |
| --- | --- | --- |
| `environment.json` | [`environment.example.json`](environment.example.json) filled in | Commit, Python and package versions, client build, and the match settings from `src/config.py`. |
| `metrics-summary.json` | Offline W&B summary, TensorBoard scalars, and evaluation results | The numbers the packet reports. |
| `manifest.json` | Validated by [`manifest.schema.json`](manifest.schema.json) | Ties the packet to a commit, a map hash, and an external checkpoint hash, and lists every committed file with its size and hash. |

Never commit the map (`.SC2Map`), replays (`.SC2Replay`), checkpoint weights
(`.zip`), per-step PNG frames, raw TensorBoard event files, or W&B run folders.
The schema refuses the first three in `artifacts`. Record a hash instead.

## Procedure

Run every command from the repository root on the machine that ran the match.

1. **Pick a packet id.** Use lowercase letters, digits, dots, hyphens, and
   underscores, such as `ppo-abyssalreef-easy-001`. Create
   `results/<packet-id>/`.

2. **Write `environment.json`.** Copy `environment.example.json` and fill it in:
   - `packet_id`: the folder name.
   - `status`: `recorded`. Set `results_claimed` to `true` only when
     `metrics-summary.json` holds measured values.
   - `code_sha`: the output of `git rev-parse HEAD` for the commit you trained
     or evaluated.
   - `python_version` and `packages`: from
     `uv run python --version` and `uv pip show burnysc2 gymnasium numpy stable-baselines3 torch`.
   - `sc2_client_build`: the build number of the StarCraft II client.
   - `config`: the values of `TRAIN_MAP_NAME`, `SMOKE_TEST_MAP_NAME`,
     `BOT_RACE_NAME`, `OPPONENT_RACE_NAME`, `OPPONENT_DIFFICULTY_NAME`,
     `REALTIME`, and `SAVE_REPLAY` from [`src/config.py`](../../src/config.py)
     after any environment overrides, and whether `Sc2Env` ran headless.

   Keep it machine-neutral: no host name, user name, or local path.

3. **Write `metrics-summary.json`.** Collect three sources into one object:
   - **W&B summary.** [`src/trainppo.py`](../../src/trainppo.py) runs W&B in
     offline mode, so the run stays under `wandb/offline-run-*/`. Copy the
     metrics from `files/wandb-summary.json`. Do not copy
     `wandb-metadata.json`; it records the host, user, and paths.
   - **TensorBoard scalars.** Stable Baselines3 writes event files under
     `logs/<run>/PPO_0/`. Export the scalars to JSON:

     ```python
     import json
     import sys

     from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

     accumulator = EventAccumulator(sys.argv[1])
     accumulator.Reload()
     scalars = {
         tag: [{"step": event.step, "value": event.value} for event in accumulator.Scalars(tag)]
         for tag in accumulator.Tags()["scalars"]
     }
     json.dump(scalars, sys.stdout, indent=2)
     ```

     Save it as `export_scalars.py` outside the repository and run
     `uv run python export_scalars.py logs/<run>/PPO_0`.
   - **Evaluation results.** Each run of
     [`src/test_model.py`](../../src/test_model.py) plays one episode and
     returns its total reward; record one value per episode. The bot appends one line per match to
     `results.txt` under `SC2_RUNTIME_DIR`: count `Result.Victory`,
     `Result.Defeat`, and `Result.Tie`. Use a fresh `SC2_RUNTIME_DIR` for the
     evaluation so earlier matches are not counted.

4. **Hash the binaries you keep outside the repository.** Hash the checkpoint
   `.zip` and the `.SC2Map` the match loaded:

   ```bash
   uv run python -c "import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest())" <file>
   ```

   Upload the checkpoint to storage you control, such as a release asset or a
   private bucket, and describe where it is in `storage_note`.

5. **Write `manifest.json`.** Fill every required field from
   `manifest.schema.json`:
   - `match_config`: map name and hash, races, difficulty, and `realtime`.
   - `external_checkpoint`: the checkpoint hash, its timestep count (the number
     `src/trainppo.py` uses as the checkpoint file name), and
     `"committed": false`.
   - `results_summary`: episode, win, loss, and tie counts, and the mean episode
     reward. Wins, losses, and ties should add up to `episodes`.
   - `artifacts`: each committed file other than `manifest.json`, with its
     relative path, size in bytes, and SHA-256.

6. **Validate and review.**

   ```bash
   uvx check-jsonschema --schemafile results/evidence-template-v1/manifest.schema.json results/<packet-id>/manifest.json
   git status --short results/<packet-id>/
   ```

   The folder should hold only the three JSON files and, if you want, a short
   `README.md` describing the run.

A manifest with no run behind it looks like this; it validates against the
schema and claims nothing:

```json
{
  "schema_version": 1,
  "packet_id": "evidence-template-v1-example",
  "repository": "owner/starcraft2-ppo-agent",
  "code_sha": "0000000000000000000000000000000000000000",
  "generated_at": "1970-01-01T00:00:00Z",
  "match_config": {
    "map_name": "AbyssalReefLE",
    "map_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "bot_race": "Protoss",
    "opponent_race": "Zerg",
    "opponent_difficulty": "Easy",
    "realtime": false
  },
  "external_checkpoint": {
    "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "timesteps": 0,
    "committed": false
  },
  "results_summary": {
    "episodes": 0,
    "wins": 0,
    "losses": 0,
    "ties": 0,
    "mean_reward": null
  },
  "artifacts": [
    {
      "path": "environment.json",
      "bytes": 0,
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  ]
}
```

## Versioning

`schema_version` is `1` in every file of this template. A change that renames,
removes, or retypes a field creates `results/evidence-template-v2/` and leaves
this folder unchanged, so packets recorded against version 1 stay valid.
