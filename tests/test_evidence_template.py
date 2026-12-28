"""Headless checks for the version 1 evidence packet template (Issue #34).

Issue #34 asks for a packet format that records a future offline run without
committing maps, replays, or checkpoint weights, and without claiming a result
the repository does not hold. The schema's own regular expressions are applied
with ``re`` because the project carries no JSON Schema validator; both patterns
use only syntax that ECMA-262 and Python share.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "results" / "evidence-template-v1"
SCHEMA_PATH = TEMPLATE_DIR / "manifest.schema.json"
ENVIRONMENT_PATH = TEMPLATE_DIR / "environment.example.json"

RESULT_KEY = re.compile(r"win|loss|tie|reward|return|score|elo", re.IGNORECASE)
HOST_KEY = re.compile(r"host|user|machine|computer|home|cwd", re.IGNORECASE)
LOCAL_PATH = re.compile(r"^(/|~|[A-Za-z]:[\\/]|\\\\)|[\\/](Users|home)[\\/]")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _walk(value: Any, key: str = "") -> Iterator[tuple[str, Any]]:
    yield key, value
    if isinstance(value, dict):
        for child_key, child in value.items():
            yield from _walk(child, child_key)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child, key)


def _artifact_path_accepted(path: str) -> bool:
    path_schema = _load_json(SCHEMA_PATH)["$defs"]["artifact"]["properties"]["path"]
    return bool(re.search(path_schema["pattern"], path)) and not re.search(
        path_schema["not"]["pattern"], path
    )


def test_manifest_schema_is_draft_2020_12_with_version_one() -> None:
    schema = _load_json(SCHEMA_PATH)

    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["schema_version"] == {"const": 1}
    assert (
        schema["properties"]["external_checkpoint"]["properties"]["committed"]["const"]
        is False
    )


def test_environment_example_parses_as_template_without_claims() -> None:
    environment = _load_json(ENVIRONMENT_PATH)

    assert environment["schema_version"] == 1
    assert environment["packet_id"] == "evidence-template-v1-example"
    assert environment["status"] == "template-only-no-run-claimed"
    assert environment["results_claimed"] is False
    assert environment["code_sha"] == "0" * 40
    assert environment["wandb_mode"] == "offline"


def test_environment_example_holds_no_result_values() -> None:
    claimed = [
        (key, value)
        for key, value in _walk(_load_json(ENVIRONMENT_PATH))
        if RESULT_KEY.search(key) and value is not None
    ]

    assert claimed == []


def test_environment_example_holds_no_host_specific_values() -> None:
    entries = list(_walk(_load_json(ENVIRONMENT_PATH)))

    assert [key for key, _ in entries if HOST_KEY.search(key)] == []
    assert [
        value
        for _, value in entries
        if isinstance(value, str) and LOCAL_PATH.search(value)
    ] == []


@pytest.mark.parametrize(
    "path",
    [
        "maps/AbyssalReefLE.SC2Map",
        "Simple64.SC2Map",
        "replays/match-001.SC2Replay",
        "checkpoints/2880000.zip",
        "models/latest.ZIP",
        "abyssalreefle.sc2map",
    ],
)
def test_artifact_path_rejects_map_replay_and_checkpoint_binaries(path: str) -> None:
    assert not _artifact_path_accepted(path)


@pytest.mark.parametrize(
    "path",
    [
        "environment.json",
        "metrics-summary.json",
        "README.md",
        "tensorboard/PPO_0-scalars.json",
    ],
)
def test_artifact_path_accepts_json_and_markdown_summaries(path: str) -> None:
    assert _artifact_path_accepted(path)
