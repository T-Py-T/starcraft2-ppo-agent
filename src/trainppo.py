"""Train a fresh PPO policy against the StarCraft II environment."""

from __future__ import annotations

import os
import time

# config sets WANDB_MODE and WANDB_SILENT on import; wandb is imported inside
# main() so it can never initialise before those variables exist.
from config import WANDB_MODE
from sc2env import Sc2Env

TIMESTEPS = 10000
MAX_GAMES = 10  # Limit the number of games/episodes for testing


def main() -> None:
    import wandb
    from stable_baselines3 import PPO

    os.environ["WANDB_MODE"] = WANDB_MODE
    model_name = f"{int(time.time())}"
    models_dir = f"models/{model_name}/"
    logdir = f"logs/{model_name}/"
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(logdir, exist_ok=True)

    conf_dict = {
        "Model": "v19",
        "Machine": "Main",
        "policy": "MlpPolicy",
        "model_save_name": model_name,
    }
    wandb.init(
        project="SC2RLv6",
        entity=os.environ.get("WANDB_ENTITY") or None,
        config=conf_dict,
        sync_tensorboard=True,  # auto-upload sb3's tensorboard metrics
        save_code=True,  # optional
    )

    env = Sc2Env()
    try:
        model = PPO("MlpPolicy", env, verbose=1, tensorboard_log=logdir)
        for iteration in range(1, MAX_GAMES + 1):
            print(f"On iteration: {iteration} of {MAX_GAMES}")
            model.learn(
                total_timesteps=TIMESTEPS, reset_num_timesteps=False, tb_log_name="PPO"
            )
            model.save(f"{models_dir}/{TIMESTEPS * iteration}")
        print(f"Training complete. Ran {MAX_GAMES} games.")
    finally:
        env.close()


if __name__ == "__main__":
    main()
