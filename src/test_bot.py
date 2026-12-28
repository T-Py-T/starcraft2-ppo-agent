"""Smoke test: play one worker-rush match on the smoke-test map."""

from __future__ import annotations

from sc2 import maps
from sc2.bot_ai import BotAI
from sc2.data import Difficulty, Race
from sc2.main import run_game
from sc2.player import Bot, Computer

if __package__:
    from .config import (
        BOT_RACE_NAME,
        OPPONENT_DIFFICULTY_NAME,
        OPPONENT_RACE_NAME,
        REALTIME,
        SMOKE_TEST_MAP_NAME,
    )
else:
    from config import (
        BOT_RACE_NAME,
        OPPONENT_DIFFICULTY_NAME,
        OPPONENT_RACE_NAME,
        REALTIME,
        SMOKE_TEST_MAP_NAME,
    )


class WorkerRushBot(BotAI):
    async def on_step(self, iteration: int) -> None:
        if iteration == 0:
            for worker in self.workers:
                worker.attack(self.enemy_start_locations[0])


def main() -> None:
    run_game(
        maps.get(SMOKE_TEST_MAP_NAME),
        [
            Bot(getattr(Race, BOT_RACE_NAME), WorkerRushBot()),
            Computer(
                getattr(Race, OPPONENT_RACE_NAME),
                getattr(Difficulty, OPPONENT_DIFFICULTY_NAME),
            ),
        ],
        realtime=REALTIME,
    )


if __name__ == "__main__":
    main()
