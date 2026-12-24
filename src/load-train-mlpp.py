"""Continue training a saved PPO checkpoint against the StarCraft II environment."""

from __future__ import annotations

import os
import time

# config sets WANDB_MODE and WANDB_SILENT on import; wandb is imported inside
# main() so it can never initialise before those variables exist.
from config import DEFAULT_MODEL_PATH, WANDB_MODE
from sc2env import Sc2Env

TIMESTEPS = 10000


def main(max_iterations: int | None = None) -> None:
    """Train in ``TIMESTEPS`` chunks; ``None`` keeps training until interrupted."""
    import wandb
    from stable_baselines3 import PPO

    os.environ["WANDB_MODE"] = WANDB_MODE
    load_model = DEFAULT_MODEL_PATH
    model_name = f"{int(time.time())}"
    models_dir = f"models/{model_name}/"
    logdir = f"logs/{model_name}/"
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(logdir, exist_ok=True)

    conf_dict = {
        "Model": "load-v16s",
        "Machine": "Puget/Desktop/v18/2",
        "policy": "MlpPolicy",
        "model_save_name": model_name,
        "load_model": load_model,
    }

    env = Sc2Env()
    try:
        model = PPO.load(load_model, env=env, tensorboard_log=logdir)
        wandb.init(
            project="SC2RLv6",
            entity=os.environ.get("WANDB_ENTITY") or None,
            config=conf_dict,
            sync_tensorboard=True,  # auto-upload sb3's tensorboard metrics
            save_code=True,  # save source code
        )
        iteration = 0
        while max_iterations is None or iteration < max_iterations:
            iteration += 1
            print("On iteration: ", iteration)
            model.learn(
                total_timesteps=TIMESTEPS, reset_num_timesteps=False, tb_log_name="PPO"
            )
            model.save(f"{models_dir}/{TIMESTEPS * iteration}")
    finally:
        env.close()


if __name__ == "__main__":
    main()
