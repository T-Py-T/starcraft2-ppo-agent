"""Play one evaluation episode with a saved PPO checkpoint."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import Any

if __package__:
    from .config import DEFAULT_MODEL_PATH
    from .sc2env import Sc2Env
else:
    from config import DEFAULT_MODEL_PATH
    from sc2env import Sc2Env


def _load_ppo(model_path: Path) -> Any:
    # Imported here so the headless tests and --help do not pay for torch.
    from stable_baselines3 import PPO

    return PPO.load(str(model_path))


def run_evaluation(
    model_path: str | Path = DEFAULT_MODEL_PATH,
    env_factory: Callable[[], Any] = Sc2Env,
    model_loader: Callable[[Path], Any] | None = None,
) -> float:
    """Run one episode and return its total reward.

    The checkpoint is checked before the environment starts, because starting
    ``Sc2Env`` launches a StarCraft II match.
    """
    path = Path(model_path)
    if model_loader is None:
        if not path.is_file():
            raise FileNotFoundError(
                f"Model checkpoint not found: {path}. Pass --model or set SC2_MODEL_PATH."
            )
        model_loader = _load_ppo
    model = model_loader(path)

    env = env_factory()
    try:
        obs, _info = env.reset()
        total_reward = 0.0
        done = False
        while not done:
            action, _states = model.predict(obs)
            obs, reward, terminated, truncated, _info = env.step(int(action))
            total_reward += float(reward)
            done = terminated or truncated
        return total_reward
    finally:
        env.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL_PATH,
        help="Path to a saved PPO .zip checkpoint (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    total_reward = run_evaluation(args.model)
    print(f"Episode finished with total reward {total_reward}")


if __name__ == "__main__":
    main()
