from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest
from sc2.data import Difficulty, Race

from src import test_model

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_ENV_VARS = (
    "SC2_TRAIN_MAP",
    "SC2_TEST_MAP",
    "SC2_DIFFICULTY",
    "SC2_MODEL_PATH",
    "SC2_REPLAY_DIR",
    "SC2_MAPS_FALLBACK",
)


def _load_config(monkeypatch, sc2_path: Path) -> ModuleType:
    """Import a fresh copy of src/config.py with a relative ``__file__``.

    Python 3.10+ importers always give an absolute ``__file__``; exec-based
    launchers can still pass the relative path that exposed the empty-root bug.
    """
    for name in CONFIG_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SC2PATH", str(sc2_path))
    # config writes these on import; registering them restores them afterwards.
    monkeypatch.setenv("WANDB_MODE", "offline")
    monkeypatch.setenv("WANDB_SILENT", "true")
    monkeypatch.chdir(REPO_ROOT)
    relative_file = "src/config.py"
    loader = importlib.machinery.SourceFileLoader("config_under_test", relative_file)
    # spec_from_file_location() would absolutize the path; a bare ModuleSpec
    # keeps origin, and so __file__, exactly as given.
    spec = importlib.machinery.ModuleSpec(
        "config_under_test", loader, origin=relative_file
    )
    spec.has_location = True
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    assert module.__file__ == relative_file
    return module


def test_config_exports_one_set_of_match_defaults(monkeypatch, tmp_path) -> None:
    """Issue #37: map, race and difficulty defaults live in one module."""
    config = _load_config(monkeypatch, tmp_path)

    assert config.TRAIN_MAP_NAME == "AbyssalReefLE"
    assert config.SMOKE_TEST_MAP_NAME == "Simple64"
    assert config.DEFAULT_MODEL_PATH == "models/latest.zip"
    assert config.REPLAY_DIR == Path("replays")
    # The bot entrypoints resolve these names with getattr on sc2.data enums.
    assert getattr(Race, config.BOT_RACE_NAME) is Race.Protoss
    assert getattr(Race, config.OPPONENT_RACE_NAME) is Race.Zerg
    assert getattr(Difficulty, config.OPPONENT_DIFFICULTY_NAME) is Difficulty.Easy


def test_config_project_root_is_absolute_from_relative_import(
    monkeypatch, tmp_path
) -> None:
    """Runtime bug: a relative __file__ produced an empty project root."""
    config = _load_config(monkeypatch, tmp_path)

    assert config.PROJECT_ROOT == REPO_ROOT
    assert config.PROJECT_MAPS_DIR == REPO_ROOT / "Maps"


def test_configure_sc2_environment_keeps_explicit_sc2path(
    monkeypatch, tmp_path, capsys
) -> None:
    """Runtime bug: an exported SC2PATH was overwritten and a false warning printed."""
    config = _load_config(monkeypatch, tmp_path)
    custom_install = tmp_path / "custom" / "StarCraft II"
    missing = str(tmp_path / "missing" / "StarCraft II.exe")
    monkeypatch.setattr(config, "IS_WINDOWS", False)
    monkeypatch.setattr(config, "IS_LINUX", False)
    monkeypatch.setattr(config, "IS_MACOS", True)
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_WINE", missing)
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_CROSSOVER", missing)
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_DEFAULT", missing)
    monkeypatch.setenv("SC2PATH", str(custom_install))
    monkeypatch.delenv("SC2_MAPS_FALLBACK", raising=False)
    capsys.readouterr()

    selected = config.configure_sc2_environment()

    assert selected == str(custom_install)
    assert config.os.environ["SC2PATH"] == str(custom_install)
    assert config.os.environ["SC2_MAPS_FALLBACK"] == str(REPO_ROOT / "Maps")
    assert "Warning" not in capsys.readouterr().out


def test_configure_sc2_environment_detects_install_when_sc2path_empty(
    monkeypatch, tmp_path
) -> None:
    """Issue #37: an empty SC2PATH still falls back to platform detection."""
    config = _load_config(monkeypatch, tmp_path)
    crossover_exe = tmp_path / "CrossOver" / "StarCraft II" / "StarCraft II.exe"
    crossover_exe.parent.mkdir(parents=True)
    crossover_exe.touch()
    missing = str(tmp_path / "missing" / "StarCraft II.exe")
    monkeypatch.setattr(config, "IS_WINDOWS", False)
    monkeypatch.setattr(config, "IS_LINUX", False)
    monkeypatch.setattr(config, "IS_MACOS", True)
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_WINE", missing)
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_CROSSOVER", str(crossover_exe))
    monkeypatch.setattr(config, "STARCRAFT_II_PATH_MACOS_DEFAULT", missing)
    monkeypatch.setenv("SC2PATH", "")

    selected = config.configure_sc2_environment()

    assert selected == str(crossover_exe.parent)
    assert config.os.environ["SC2PATH"] == str(crossover_exe.parent)


class _ScriptedEnv:
    """Gymnasium-shaped environment that plays back scripted step results."""

    def __init__(self, steps: list[tuple[float, bool, bool]]) -> None:
        self._steps = iter(steps)
        self.actions: list[Any] = []
        self.closed = False

    @staticmethod
    def _observation() -> np.ndarray:
        return np.zeros((224, 224, 3), dtype=np.uint8)

    def reset(self) -> tuple[np.ndarray, dict[str, Any]]:
        return self._observation(), {}

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        self.actions.append(action)
        reward, terminated, truncated = next(self._steps)
        return self._observation(), reward, terminated, truncated, {}

    def close(self) -> None:
        self.closed = True


class _Policy:
    """Returns actions the way stable-baselines3 predict() does: a numpy array."""

    def __init__(self, actions: list[int], fail_on_call: int | None = None) -> None:
        self._actions = iter(actions)
        self._fail_on_call = fail_on_call
        self.calls = 0

    def predict(self, observation: np.ndarray) -> tuple[np.ndarray, None]:
        self.calls += 1
        if self.calls == self._fail_on_call:
            raise RuntimeError("policy crashed")
        assert observation.shape == (224, 224, 3)
        return np.array(next(self._actions)), None


def test_run_evaluation_plays_gymnasium_episode_until_terminated() -> None:
    """Runtime bug: test_model.py used the old Gym reset/step tuple shapes."""
    env = _ScriptedEnv(
        [(0.015, False, False), (100.0, False, False), (-1000.0, True, False)]
    )
    policy = _Policy([1, 4, 2])

    total = test_model.run_evaluation(
        "checkpoint.zip", env_factory=lambda: env, model_loader=lambda _path: policy
    )

    assert total == pytest.approx(-899.985)
    assert env.actions == [1, 4, 2]
    assert all(type(action) is int for action in env.actions)
    assert env.closed is True


def test_run_evaluation_stops_when_episode_is_truncated() -> None:
    """Runtime bug: a truncated episode must end the loop like a terminated one."""
    env = _ScriptedEnv(
        [(30.0, False, False), (50.0, False, True), (1000.0, True, False)]
    )
    policy = _Policy([3, 4, 0])

    total = test_model.run_evaluation(
        "checkpoint.zip", env_factory=lambda: env, model_loader=lambda _path: policy
    )

    assert total == 80.0
    assert env.actions == [3, 4]
    assert env.closed is True


def test_run_evaluation_closes_environment_when_policy_fails() -> None:
    """Runtime bug: an exception mid-episode left the SC2 bot process running."""
    env = _ScriptedEnv([(0.0, False, False), (0.0, False, False)])
    policy = _Policy([0, 0], fail_on_call=2)

    with pytest.raises(RuntimeError, match="policy crashed"):
        test_model.run_evaluation(
            "checkpoint.zip", env_factory=lambda: env, model_loader=lambda _path: policy
        )

    assert env.closed is True


def test_run_evaluation_rejects_missing_checkpoint_before_starting_env(
    tmp_path,
) -> None:
    """Runtime bug: a missing checkpoint only failed after the match launched."""
    started: list[bool] = []

    def env_factory() -> _ScriptedEnv:
        started.append(True)
        return _ScriptedEnv([])

    with pytest.raises(FileNotFoundError, match="missing.zip"):
        test_model.run_evaluation(tmp_path / "missing.zip", env_factory=env_factory)

    assert started == []
