# StarCraft II PPO Agent Makefile
# Common tasks for training, evaluation, and setup

.PHONY: help install dev-install quick-start setup-maps setup-windows setup-linux setup-macos \
	train train-ppo train-mlpp test test-live test-bot test-model test-macos ci-test \
	setup-remote-dev test-remote sync-and-run lint lint-core format type-check \
	clean clean-models clean-logs clean-wandb clean-all build check-env detect-platform status

# Default target
help:
	@echo "StarCraft II PPO Agent - Available Commands:"
	@echo ""
	@echo "Setup Commands:"
	@echo "  install          Install locked runtime dependencies with uv"
	@echo "  dev-install      Install locked runtime and dev dependencies"
	@echo "  setup-maps       Setup maps for current platform"
	@echo "  setup-windows    Setup for Windows"
	@echo "  setup-linux      Setup for Linux"
	@echo "  setup-macos      Setup for macOS"
	@echo ""
	@echo "Training Commands:"
	@echo "  train            Run basic PPO training"
	@echo "  train-ppo        Run PPO training (explicit)"
	@echo "  train-mlpp       Run MLPP training"
	@echo ""
	@echo "Testing Commands:"
	@echo "  test             Run headless unit tests"
	@echo "  test-live        Run SC2 and model integration tests"
	@echo "  test-bot         Test the bot directly"
	@echo "  test-model       Test a trained model"
	@echo "  ci-test          Headless pytest on PYTHON_VERSION (used by CI)"
	@echo ""
	@echo "Quality Commands:"
	@echo "  lint             Ruff on src/, run/, and tests/ (enforced in CI)"
	@echo "  lint-core        Ruff on the IPC-critical modules and tests/ only"
	@echo "  format           Ruff format on src/, run/, and tests/"
	@echo "  type-check       mypy on src/config.py, src/ipc.py, src/sc2env.py, tests/"
	@echo "                   (optional PYTHON_VERSION=3.11 selects the interpreter)"
	@echo ""
	@echo "Utility Commands:"
	@echo "  clean            Clean temporary files"
	@echo "  clean-models     Clean trained models"
	@echo "  clean-logs       Clean log files"
	@echo "  clean-wandb      Clean wandb files"
	@echo "  clean-all        Clean everything"
	@echo "  build            Build the package"
	@echo "  check-env        Check environment setup"
	@echo ""

# Installation
install:
	@echo "Installing dependencies with uv..."
	uv sync --locked

# Map setup (platform-specific)
setup-maps:
	@echo "Setting up maps for current platform..."
	@if [ "$$(uname)" = "Darwin" ]; then \
		echo "macOS detected - running macOS setup..."; \
		cd run/macos && uv run python setup_maps.py; \
	elif [ "$$(uname)" = "Linux" ]; then \
		echo "Linux detected - running Linux setup..."; \
		cd run/linux && uv run python download_maps.py; \
	else \
		echo "Windows detected - please run: cd run/windows && .\\setup_maps.ps1"; \
	fi

# Platform-specific setup
setup-windows:
	@echo "Setting up for Windows..."
	@echo "Please run the following commands in PowerShell:"
	@echo "  cd run/windows"
	@echo "  .\\setup_maps.ps1"
	@echo "  uv run create_simple_map.py"

setup-linux:
	@echo "Setting up for Linux..."
	cd run/linux && uv run python download_maps.py

setup-macos:
	@echo "Setting up for macOS with CrossOver..."
	cd run/macos && uv run python setup_maps.py
	@uv run python src/sc2_crossover_launcher_v3.py

# Training commands
train: train-ppo

train-ppo:
	@echo "Starting PPO training..."
	uv run src/trainppo.py

train-mlpp:
	@echo "Starting MLPP training..."
	uv run src/load-train-mlpp.py

# Testing commands
# Tool targets pass --extra dev: when PYTHON_VERSION differs from the existing
# .venv, uv rebuilds it with default dependencies only, and pytest or mypy would
# otherwise resolve to whatever is on PATH instead of the locked version.
test:
	@echo "Running headless unit tests..."
	uv run --extra dev pytest -q tests

ci-test:
	@test -n "$(PYTHON_VERSION)" || (echo "Set PYTHON_VERSION (e.g. 3.12)"; exit 1)
	@echo "Running CI headless tests (Python $(PYTHON_VERSION))..."
	uv run --extra dev --python "$(PYTHON_VERSION)" pytest -q tests

test-live: test-bot test-model

test-bot:
	@echo "Testing bot directly..."
	uv run src/test_bot.py

# macOS-specific test
test-macos:
	@echo "Testing bot with CrossOver setup..."
	@uv run python src/sc2_crossover_launcher_v3.py
	@uv run python src/test_bot_enhanced.py

# Remote development with Parallels Windows VM
setup-remote-dev:
	@echo "Setting up remote development with Parallels Windows VM..."
	@./scripts/setup_remote_dev.sh

test-remote:
	@echo "Testing bot in Windows VM..."
	@ssh starcraft2-vm "cd starcraft2-ppo-agent && uv run src/test_bot.py"

sync-and-run:
	@echo "Syncing changes and running bot in Windows VM..."
	@./sync_and_run.sh

test-model:
	@echo "Testing trained model..."
	uv run src/test_model.py

# Environment check
check-env:
	@echo "Checking environment setup..."
	@echo "Python version:"
	@uv run python --version
	@echo ""
	@echo "Platform: $$(uname)"
	@echo ""
	@echo "Checking StarCraft II configuration..."
	@uv run python -c "from src.config import IS_WINDOWS, IS_LINUX, IS_MACOS; print('Config loaded successfully')"
	@echo ""
	@echo "Dependencies:"
	@uv run python -c "import sc2, gymnasium, stable_baselines3, wandb; print('All dependencies available')"

# Build
build:
	@echo "Building package..."
	uv build

# Cleanup commands
clean:
	@echo "Cleaning temporary files..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".DS_Store" -delete

# Training writes models/, logs/, wandb/ and replays/ relative to the repository
# root; the src/ copies come from runs that older scripts started inside src/.
clean-models:
	@echo "Cleaning trained models..."
	rm -rf models/ src/models/
	@echo "Models cleaned."

clean-logs:
	@echo "Cleaning log files..."
	rm -rf logs/ src/logs/
	@echo "Logs cleaned."

clean-wandb:
	@echo "Cleaning wandb files..."
	rm -rf wandb/ src/wandb/
	@echo "Wandb files cleaned."

clean-all: clean clean-models clean-logs clean-wandb
	@echo "All cleanup completed."

# Development helpers
dev-install:
	@echo "Installing development dependencies..."
	uv sync --locked --extra dev

lint:
	@echo "Running linter..."
	uv run --extra dev ruff check src/ run/ tests/

lint-core:
	@echo "Running linter on IPC-critical modules..."
	uv run --extra dev ruff check src/config.py src/ipc.py src/sc2env.py tests/

format:
	@echo "Formatting code..."
	uv run --extra dev ruff format src/ run/ tests/

# Two mypy runs: src/ has no __init__.py, so one run that lists src/ipc.py and
# also follows the tests' "src.ipc" imports fails with "Source file found twice".
type-check:
	@echo "Running type checker..."
	uv run --extra dev $(if $(PYTHON_VERSION),--python "$(PYTHON_VERSION)",) mypy --ignore-missing-imports src/config.py src/ipc.py src/sc2env.py
	uv run --extra dev $(if $(PYTHON_VERSION),--python "$(PYTHON_VERSION)",) mypy --ignore-missing-imports tests/

# Quick start for new users
quick-start: install setup-maps check-env
	@echo ""
	@echo "Quick start completed!"
	@echo "Next steps:"
	@echo "1. Configure StarCraft II path in src/config.py"
	@echo "2. Run 'make train' to start training"
	@echo "3. Run 'make test' to run headless unit tests"

# Platform detection and setup
detect-platform:
	@echo "Detected platform: $$(uname)"
	@if [ "$$(uname)" = "Darwin" ]; then \
		echo "macOS detected - use 'make setup-macos'"; \
	elif [ "$$(uname)" = "Linux" ]; then \
		echo "Linux detected - use 'make setup-linux'"; \
	else \
		echo "Windows detected - use 'make setup-windows'"; \
	fi

# Show project status
status:
	@echo "StarCraft II PPO Agent Status:"
	@echo "============================="
	@echo "Platform: $$(uname)"
	@echo "Python: $$(uv run python --version 2>/dev/null || echo 'Not available')"
	@echo "Dependencies: $$(if uv run python -c 'import sc2, gymnasium, stable_baselines3, wandb' 2>/dev/null; then echo 'Installed'; else echo 'Missing'; fi)"
	@echo "Maps directory: $$(if [ -d "Maps" ]; then echo 'Exists ($(shell ls Maps/*.SC2Map 2>/dev/null | wc -l) maps)'; else echo 'Missing'; fi)"
	@echo "Models: $$(n=$$(ls -d models/*/ src/models/*/ 2>/dev/null | wc -l | tr -d ' '); if [ "$$n" -gt 0 ]; then echo "$$n run directories"; else echo 'No models'; fi)"
	@echo "Logs: $$(n=$$(ls -d logs/*/ src/logs/*/ 2>/dev/null | wc -l | tr -d ' '); if [ "$$n" -gt 0 ]; then echo "$$n log directories"; else echo 'No logs'; fi)"
	@echo "W&B: $$(if [ -d wandb ] || [ -d src/wandb ]; then echo 'Offline runs present'; else echo 'None'; fi)"
	@echo "Replays: $$(n=$$(ls replays/*.png 2>/dev/null | wc -l | tr -d ' '); if [ "$$n" -gt 0 ]; then echo "$$n frames"; else echo 'None'; fi)"
