from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest
from sc2.ids.unit_typeid import UnitTypeId
from sc2.position import Point2

# Non-square so a swapped row and column index also fails.
MAP_WIDTH = 200
MAP_HEIGHT = 176


def _load_incredibot(monkeypatch) -> ModuleType:
    source_dir = Path(__file__).parents[1] / "src"
    monkeypatch.syspath_prepend(str(source_dir))
    spec = importlib.util.spec_from_file_location(
        "incredibot_sct", source_dir / "incredibot-sct.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _request(request_id: int, action: int = 4) -> dict[str, Any]:
    return {
        "episode_id": "episode-1",
        "request_id": request_id,
        "action": action,
        "ready": True,
    }


def test_on_start_async_publishes_correlated_ready_response(monkeypatch) -> None:
    module = _load_incredibot(monkeypatch)
    request = _request(7)
    writes: list[tuple[dict[str, Any], Path]] = []
    monkeypatch.setattr(module, "load_state", lambda _path: request.copy())
    monkeypatch.setattr(
        module,
        "save_state",
        lambda data, path: writes.append((data, path)),
    )
    bot = module.IncrediBot()
    bot._episode_id = "episode-1"
    bot.prev_stargate_count = 3
    bot.episode_reward = 250

    asyncio.run(bot.on_start_async())

    assert bot._request_id == 7
    assert bot.prev_stargate_count == 0
    assert bot.episode_reward == 0
    assert len(writes) == 1
    response, path = writes[0]
    assert path == module.RESPONSE_PATH
    assert response["episode_id"] == "episode-1"
    assert response["request_id"] == 7
    assert response["state"].shape == (224, 224, 3)
    assert response["reward"] == 0
    assert response["action"] is None
    assert response["done"] is False
    assert response["ready"] is True


def test_on_start_async_rejects_request_from_another_episode(monkeypatch) -> None:
    module = _load_incredibot(monkeypatch)
    request = _request(1)
    request["episode_id"] = "another-episode"
    writes: list[dict[str, Any]] = []
    monkeypatch.setattr(module, "load_state", lambda _path: request)
    monkeypatch.setattr(module, "save_state", lambda data, _path: writes.append(data))
    bot = module.IncrediBot()
    bot._episode_id = "episode-1"

    with pytest.raises(RuntimeError, match="no longer owns"):
        asyncio.run(bot.on_start_async())

    assert writes == []


def test_wait_for_action_ignores_consumed_request(monkeypatch) -> None:
    module = _load_incredibot(monkeypatch)
    requests = iter([_request(3), _request(4, action=5)])
    monkeypatch.setattr(module, "load_state", lambda _path: next(requests))
    bot = module.IncrediBot()
    bot._episode_id = "episode-1"
    bot._request_id = 3

    action, request_id = asyncio.run(bot._wait_for_action())

    assert (action, request_id) == (5, 4)


def test_wait_for_action_rejects_forward_gap(monkeypatch) -> None:
    module = _load_incredibot(monkeypatch)
    monkeypatch.setattr(module, "load_state", lambda _path: _request(5))
    bot = module.IncrediBot()
    bot._episode_id = "episode-1"
    bot._request_id = 3

    with pytest.raises(RuntimeError, match="out-of-order"):
        asyncio.run(bot._wait_for_action())


def _unit(
    x: float,
    y: float,
    *,
    type_id: UnitTypeId = UnitTypeId.PROBE,
    health: float = 40.0,
    health_max: float = 40.0,
) -> SimpleNamespace:
    return SimpleNamespace(
        position=Point2((x, y)),
        type_id=type_id,
        health=health,
        health_max=health_max,
    )


def test_draw_health_clamps_far_map_edge(monkeypatch) -> None:
    """Runtime bug: a unit at x == width or y == height raised IndexError."""
    module = _load_incredibot(monkeypatch)
    observation = np.zeros((MAP_HEIGHT, MAP_WIDTH, 3), dtype=np.uint8)
    voidray = _unit(
        float(MAP_WIDTH),
        float(MAP_HEIGHT),
        type_id=UnitTypeId.VOIDRAY,
        health=75.0,
        health_max=150.0,
    )

    module.IncrediBot._draw_health(observation, voidray, (255, 75, 75))

    assert observation[MAP_HEIGHT - 1][MAP_WIDTH - 1].tolist() == [127, 37, 37]


def test_render_observation_clamps_every_edge_feature(monkeypatch) -> None:
    """Runtime bug: minerals, geysers and start locations on the far edge crashed."""
    module = _load_incredibot(monkeypatch)
    monkeypatch.setenv("SC2_HEADLESS", "1")
    bot = SimpleNamespace(
        game_info=SimpleNamespace(map_size=Point2((MAP_WIDTH, MAP_HEIGHT))),
        mineral_field=[
            SimpleNamespace(
                position=Point2((50.0, float(MAP_HEIGHT))),
                is_visible=True,
                mineral_contents=900,
            )
        ],
        enemy_start_locations=[Point2((float(MAP_WIDTH), float(MAP_HEIGHT)))],
        enemy_units=[],
        enemy_structures=[],
        structures=[_unit(0.0, float(MAP_HEIGHT), type_id=UnitTypeId.NEXUS)],
        vespene_geyser=[
            SimpleNamespace(
                position=Point2((float(MAP_WIDTH), 30.0)),
                is_visible=True,
                vespene_contents=2250,
            )
        ],
        units=[
            _unit(
                float(MAP_WIDTH),
                100.0,
                type_id=UnitTypeId.VOIDRAY,
                health=75.0,
                health_max=150.0,
            )
        ],
        _draw_health=module.IncrediBot._draw_health,
    )

    observation = module.IncrediBot._render_observation(bot)

    assert observation.shape == (MAP_HEIGHT, MAP_WIDTH, 3)
    assert observation[MAP_HEIGHT - 1][50].tolist() == [87, 127, 127]
    assert observation[MAP_HEIGHT - 1][MAP_WIDTH - 1].tolist() == [0, 0, 255]
    assert observation[MAP_HEIGHT - 1][0].tolist() == [255, 255, 175]
    assert observation[30][MAP_WIDTH - 1].tolist() == [255, 175, 255]
    assert observation[100][MAP_WIDTH - 1].tolist() == [127, 37, 37]


def test_on_end_appends_result_inside_isolated_runtime_dir(
    monkeypatch, tmp_path: Path
) -> None:
    """Runtime bug: results.txt ignored SC2_RUNTIME_DIR and shared src/.runtime."""
    shared_results = Path(__file__).parents[1] / "src" / ".runtime" / "results.txt"
    shared_before = shared_results.read_bytes() if shared_results.exists() else None
    monkeypatch.setenv("SC2_RUNTIME_DIR", str(tmp_path))
    # The bot imports ipc by its top-level name; drop any cached copy so the
    # module re-reads SC2_RUNTIME_DIR.
    monkeypatch.delitem(sys.modules, "ipc", raising=False)
    module = _load_incredibot(monkeypatch)
    bot = module.IncrediBot()
    bot._episode_id = "episode-1"
    bot._request_id = 12

    bot.on_end("Result.Defeat")

    assert module.RESULTS_PATH == tmp_path / "results.txt"
    assert (tmp_path / "results.txt").read_text(encoding="utf-8") == "Result.Defeat\n"
    response = module.load_state(tmp_path / "response.npz")
    assert response["reward"] == -1000
    assert response["done"] is True
    assert response["request_id"] == 12
    shared_after = shared_results.read_bytes() if shared_results.exists() else None
    assert shared_after == shared_before
