"""Shared StarCraft II paths, match defaults and runtime settings.

Importing this module configures ``SC2PATH`` for the detected platform unless
it is already set, and forces Weights & Biases into offline mode.
"""

from __future__ import annotations

import os
import platform
from pathlib import Path

# OS detection
IS_WINDOWS = platform.system() == "Windows"
IS_LINUX = platform.system() == "Linux"
IS_MACOS = platform.system() == "Darwin"

# resolve() anchors the root to an absolute path even when a launcher gives
# this module a relative __file__, so the Maps fallback never becomes "Maps"
# relative to whatever directory the process runs in.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_MAPS_DIR = PROJECT_ROOT / "Maps"

# StarCraft II executable paths
# Update these paths to match your StarCraft II installation
STARCRAFT_II_PATH_WINDOWS = r"C:\Program Files (x86)\StarCraft II\StarCraft II.exe"
STARCRAFT_II_PATH_LINUX = "/mnt/e/XboxGames/StarCraft II/StarCraft II.exe"

# Default Linux path (for users who installed StarCraft II natively on Linux)
# This is the default path that the sc2 library looks for on Linux
STARCRAFT_II_PATH_LINUX_DEFAULT = os.path.expanduser("~/StarCraftII/Versions")

# macOS paths - StarCraft II is not natively available on macOS
# Users typically run it through Wine, CrossOver, or virtualization
STARCRAFT_II_PATH_MACOS_WINE = os.environ.get(
    "SC2_MACOS_WINE_EXE",
    os.path.expanduser(
        "~/Library/Application Support/CrossOver/Bottles/StarCraft II/"
        "drive_c/Program Files (x86)/StarCraft II/StarCraft II.exe"
    ),
)
STARCRAFT_II_PATH_MACOS_CROSSOVER = "/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/StarCraft II/StarCraft II.exe"
STARCRAFT_II_PATH_MACOS_DEFAULT = (
    "/Applications/StarCraft II/StarCraft II.app/Contents/MacOS/StarCraft II"
)


def _use_install(label: str, sc2_path: str) -> str:
    os.environ["SC2PATH"] = sc2_path
    os.environ.setdefault("SC2_MAPS_FALLBACK", str(PROJECT_MAPS_DIR))
    print(f"{label}: Set SC2PATH to: {sc2_path}")
    return sc2_path


def _detect_windows() -> str | None:
    if os.path.exists(STARCRAFT_II_PATH_WINDOWS):
        return _use_install("Windows", os.path.dirname(STARCRAFT_II_PATH_WINDOWS))
    print(f"Warning: StarCraft II executable not found at {STARCRAFT_II_PATH_WINDOWS}")
    print(
        "Please update STARCRAFT_II_PATH_WINDOWS in config.py to match your installation"
    )
    return None


def _detect_linux() -> str | None:
    if os.path.exists(STARCRAFT_II_PATH_LINUX):
        sc2_path = _use_install("Linux/WSL", os.path.dirname(STARCRAFT_II_PATH_LINUX))
        maps_dir = os.path.join(sc2_path, "Maps")
        if not os.path.exists(maps_dir):
            print(f"Warning: Maps directory not found at {maps_dir}")
            print(
                "This is common with Xbox Game Pass or incomplete StarCraft II installations."
            )
            print("You may need to:")
            print("1. Download StarCraft II maps manually")
            print("2. Or use a different StarCraft II installation")
            print("3. Or run the bot with built-in maps only")
        return sc2_path
    if os.path.exists(STARCRAFT_II_PATH_LINUX_DEFAULT):
        return _use_install("Linux", STARCRAFT_II_PATH_LINUX_DEFAULT)
    print(f"Warning: StarCraft II executable not found at {STARCRAFT_II_PATH_LINUX}")
    print(
        f"Warning: StarCraft II executable not found at {STARCRAFT_II_PATH_LINUX_DEFAULT}"
    )
    print(
        "Please update STARCRAFT_II_PATH_LINUX in config.py to match your installation"
    )
    return None


def _detect_macos() -> str | None:
    candidates = (
        ("macOS (Wine)", STARCRAFT_II_PATH_MACOS_WINE),
        ("macOS (CrossOver)", STARCRAFT_II_PATH_MACOS_CROSSOVER),
        ("macOS (Native)", STARCRAFT_II_PATH_MACOS_DEFAULT),
    )
    for label, executable in candidates:
        if os.path.exists(executable):
            return _use_install(label, os.path.dirname(executable))
    print("Warning: StarCraft II not found on macOS")
    print("StarCraft II is not natively available on macOS. You need to:")
    print("1. Install StarCraft II through Wine, CrossOver, or virtualization")
    print("2. Update the paths in config.py to match your installation")
    print("3. Or run the bot on Windows/Linux instead")
    print("Please manually set the SC2PATH environment variable")
    return None


def configure_sc2_environment() -> str | None:
    """Point the sc2 library at an installation and return the chosen ``SC2PATH``.

    An ``SC2PATH`` the user already exported wins over auto-detection, so a
    custom install location never triggers a missing-install warning.
    """
    existing = os.environ.get("SC2PATH")
    if existing:
        os.environ.setdefault("SC2_MAPS_FALLBACK", str(PROJECT_MAPS_DIR))
        return existing
    if IS_WINDOWS:
        return _detect_windows()
    if IS_LINUX:
        return _detect_linux()
    if IS_MACOS:
        return _detect_macos()
    print(f"Warning: Unsupported operating system: {platform.system()}")
    print("Please manually set the SC2PATH environment variable")
    return None


configure_sc2_environment()

# Match, bot and training defaults shared by the live bot, the smoke test and
# the training entrypoints. Names match sc2.data.Race and sc2.data.Difficulty
# members so this module does not import the sc2 library.
TRAIN_MAP_NAME = os.environ.get("SC2_TRAIN_MAP", "AbyssalReefLE")
SMOKE_TEST_MAP_NAME = os.environ.get("SC2_TEST_MAP", "Simple64")
BOT_RACE_NAME = "Protoss"
OPPONENT_RACE_NAME = "Zerg"
OPPONENT_DIFFICULTY_NAME = os.environ.get("SC2_DIFFICULTY", "Easy")
DEFAULT_MODEL_PATH = os.environ.get("SC2_MODEL_PATH", "models/latest.zip")
REPLAY_DIR = Path(os.environ.get("SC2_REPLAY_DIR", "replays"))

# Game settings
SAVE_REPLAY = True
REALTIME = False

# Disable wandb visuals by default
WANDB_MODE = "offline"

# Disable wandb prompts and set to offline mode
os.environ["WANDB_MODE"] = "offline"
os.environ["WANDB_SILENT"] = "true"
