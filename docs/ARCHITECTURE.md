# Architecture and IPC guide

This page explains how the learner and the StarCraft II bot talk to each other,
what the files under `SC2_RUNTIME_DIR` contain, and which headless test guards
each safety rule. Read it before you change [`src/ipc.py`](../src/ipc.py),
[`src/sc2env.py`](../src/sc2env.py), or the IPC hooks in
[`src/incredibot-sct.py`](../src/incredibot-sct.py).

## Components

The learner and the game never share a process. Each arrow below crosses a
process or file boundary.

```mermaid
flowchart LR
    PPO["Stable Baselines3 PPO<br/>src/trainppo.py<br/>src/test_model.py"]
    ENV["Sc2Env<br/>src/sc2env.py"]
    DIR[("SC2_RUNTIME_DIR<br/>request.npz<br/>response.npz<br/>results.txt<br/>(src/ipc.py)")]
    BOT["IncrediBot<br/>src/incredibot-sct.py"]
    SC2["StarCraft II client"]

    PPO -->|"reset() / step(action)"| ENV
    ENV -->|"observation, reward, terminated"| PPO
    ENV -->|"writes request.npz"| DIR
    DIR -->|"reads response.npz"| ENV
    BOT -->|"writes response.npz, appends results.txt"| DIR
    DIR -->|"reads request.npz"| BOT
    BOT <-->|"BurnySC2 API"| SC2
```

`Sc2Env.reset()` starts `incredibot-sct.py` as a child process for every
episode. Each archive has exactly one writer: `Sc2Env` writes `request.npz`,
the bot writes `response.npz`. Only the bot appends to `results.txt`.

## One episode, end to end

```mermaid
sequenceDiagram
    participant PPO as PPO
    participant Env as Sc2Env
    participant Dir as SC2_RUNTIME_DIR
    participant Bot as IncrediBot (child)
    participant Game as StarCraft II

    PPO->>Env: reset()
    Env->>Env: stop previous child, new episode_id, request_id = 0
    Env->>Dir: request.npz {episode_id, request_id: 0, action: -1, ready: false}
    Env->>Bot: spawn with SC2_EPISODE_ID=episode_id (and SC2_HEADLESS=1)
    Env-->>PPO: empty 224x224x3 observation
    Bot->>Game: launch match
    Game-->>Bot: on_start_async()
    Bot->>Dir: read request.npz, require matching episode_id
    Bot->>Dir: response.npz {episode_id, request_id: 0, ready: true, done: false}
    PPO->>Env: step(action)
    Env->>Dir: poll response.npz until ready and request_id matches (120 s)
    Env->>Dir: request.npz {episode_id, request_id: 1, action, ready: true}
    Game-->>Bot: on_step(iteration)
    Bot->>Dir: read request.npz, accept only request_id = last + 1
    Bot->>Game: perform action
    Bot->>Dir: response.npz {state, reward, episode_id, request_id: 1, done: false}
    Env->>Dir: poll response.npz until request_id = 1 (30 s)
    Env-->>PPO: observation, reward, terminated=false
    Game-->>Bot: on_end(result)
    Bot->>Dir: append result to results.txt
    Bot->>Dir: response.npz {reward: +1000 or -1000, done: true}
    PPO->>Env: step(action)
    Env->>Dir: read terminal response (also after the child exits)
    Env-->>PPO: observation, reward, terminated=true
```

A response matches when its `episode_id` equals the active episode, `ready` is
true, `action` is empty, and either `done` is true or `request_id` equals the
request the learner is waiting on. A terminal response always wins, so the
learner never waits for a reply to a request sent after the game ended.

## Files under `SC2_RUNTIME_DIR`

The default directory is `src/.runtime/`. Set `SC2_RUNTIME_DIR` to give each
learner its own mailbox.

| Path | Writer | Purpose |
| --- | --- | --- |
| `request.npz` | `Sc2Env` | Learner to bot: the next action, or the episode reset marker. |
| `response.npz` | `IncrediBot` | Bot to learner: ready handshake, observation and reward, or terminal state. |
| `results.txt` | `IncrediBot` | One line per finished match, such as `Result.Victory`. |
| `.request.npz.*.tmp` | `Sc2Env` | Transient staging file, renamed onto `request.npz`. |
| `.response.npz.*.tmp` | `IncrediBot` | Transient staging file, renamed onto `response.npz`. |

Both archives hold the same seven fields. `save_state` writes them and
`load_state` decodes them.

| Field | Stored as | Decoded as | Meaning |
| --- | --- | --- | --- |
| `state` | `uint8` array, `224 x 224 x 3` | `np.ndarray` | Rendered minimap observation. Zeros outside `on_step`. |
| `reward` | float | `float` | Step reward; `+1000` or `-1000` on the terminal response. |
| `action` | int, `-1` for none | `int` or `None` | Action index `0..5` in a request; always empty in a response. |
| `done` | bool | `bool` | The match ended, or the learner invalidated the episode. |
| `episode_id` | unicode string | `str` | Random hex id made by `reset()`, passed to the child as `SC2_EPISODE_ID`. |
| `request_id` | int | `int` | Monotonic counter; a response echoes the request it answers. |
| `ready` | bool | `bool` | The writer finished its side of the handshake. |

## Failure modes and security invariants

Every invariant below has a headless test. None of these tests start
StarCraft II.

| Invariant | Failure it prevents | Enforced in | Headless test |
| --- | --- | --- | --- |
| Atomic publish: write a temp file in the same directory, then `Path.replace` | A reader sees a half-written archive | `ipc.save_state` | `tests/test_ipc.py::test_state_round_trip_and_reward_update` (also asserts no `*.tmp` file is left) |
| Windows `PermissionError` on replace retries with linear backoff, 5 attempts | A sharing violation while the reader holds the file drops a message | `ipc._replace_with_retry` | `tests/test_ipc.py::test_state_publication_retries_windows_sharing_violation` |
| `np.load(..., allow_pickle=False)` rejects object arrays | A crafted archive executes code in the learner | `ipc.load_state` | `tests/test_ipc.py::test_state_loader_rejects_object_payloads` |
| Every field survives a round trip, including empty action and terminal flag | Silent field loss or type drift between processes | `ipc.save_state`, `ipc.load_state` | `tests/test_ipc.py::test_state_round_trip_preserves_action_and_done` |
| `episode_id` correlation on both sides | A reply or request left over from an earlier episode is taken as current | `Sc2Env._matches_response`, `IncrediBot.on_start_async`, `IncrediBot._wait_for_action` | `tests/test_sc2env.py::test_step_waits_for_ready_correlated_response`, `tests/test_incredibot.py::test_on_start_async_rejects_request_from_another_episode` |
| Ready handshake echoes the request id | The learner sends an action before the bot is listening | `IncrediBot.on_start_async` | `tests/test_incredibot.py::test_on_start_async_publishes_correlated_ready_response` |
| Monotonic `request_id`: the bot ignores a consumed id and refuses a gap | A repeated action is applied twice, or a skipped one goes unnoticed | `IncrediBot._wait_for_action` | `tests/test_incredibot.py::test_wait_for_action_ignores_consumed_request`, `tests/test_incredibot.py::test_wait_for_action_rejects_forward_gap` |
| One child per episode, started with `SC2_EPISODE_ID` | Two bots write one `response.npz` | `Sc2Env.reset`, `Sc2Env._stop_bot_process` | `tests/test_sc2env.py::test_reset_restarts_child_for_each_episode` |
| Step timeout stops the child and invalidates the episode with a fresh unready `episode_id` | A hung bot blocks training, or a late reply lands in the next episode | `Sc2Env.step`, `Sc2Env._invalidate_episode` | `tests/test_sc2env.py::test_step_timeout_invalidates_episode_and_stops_child` |
| A terminal response wins over waiting for a newer request | The learner waits forever after the match ends | `Sc2Env._matches_response` | `tests/test_sc2env.py::test_step_prefers_terminal_response_over_new_request` |
| The final response is read once more after the child exits | The terminal reward is lost because the bot exited before the next poll | `Sc2Env._wait_for_state` | `tests/test_sc2env.py::test_step_reads_final_response_after_child_exit` |

The startup timeout (`READY_TIMEOUT_SECONDS`, 120 s) and the step timeout
(`RESPONSE_TIMEOUT_SECONDS`, 30 s) share one invalidation path. The test above
drives the step timeout; no separate test drives the startup timeout.

## What the headless tests do not prove

The protocol tests replace the child process, the game, and in places the file
reads with stand-ins. They prove process-boundary safety and deterministic
episode lifecycle only. They make no claim about:

- gameplay strength, win rate, episode return, or training progress;
- whether a commercial StarCraft II client, a Battle.net account, or a map is
  available on any machine;
- whether a live match launches on a given platform. See
  [LIVE_MATCH_SETUP.md](LIVE_MATCH_SETUP.md) for that path, and
  [`results/evidence-template-v1/`](../results/evidence-template-v1/) for how a
  future live run would be recorded.
