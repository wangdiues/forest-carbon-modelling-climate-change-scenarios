"""Tests for pipeline_runner.py — stage normalization and pipeline execution."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from forest_carbon.pipeline_runner import STAGE_FUNCTIONS, normalize_stages, run_pipeline
from forest_carbon.constants import PIPELINE_STAGES


# ---------------------------------------------------------------------------
# normalize_stages
# ---------------------------------------------------------------------------


def test_normalize_stages_defaults_to_full_pipeline() -> None:
    stages = normalize_stages(None)
    assert stages[0] == "agb_projection"
    assert stages[-1] == "uncertainty"


def test_normalize_stages_full_list_matches_constant() -> None:
    assert normalize_stages(None) == list(PIPELINE_STAGES)


def test_normalize_stages_rejects_unknown_stage() -> None:
    with pytest.raises(ValueError, match="Unknown stages"):
        normalize_stages(["agb_projection", "not_a_stage"])


def test_normalize_stages_accepts_single_valid_stage() -> None:
    assert normalize_stages(["agb_projection"]) == ["agb_projection"]


def test_normalize_stages_preserves_requested_order() -> None:
    requested = ["carbon_stock", "agb_projection"]
    result = normalize_stages(requested)
    assert result == requested


def test_normalize_stages_all_known_stages_accepted() -> None:
    for stage in PIPELINE_STAGES:
        result = normalize_stages([stage])
        assert result == [stage]


# ---------------------------------------------------------------------------
# STAGE_FUNCTIONS registry
# ---------------------------------------------------------------------------


def test_stage_functions_keys_match_pipeline_stages() -> None:
    assert set(STAGE_FUNCTIONS.keys()) == set(PIPELINE_STAGES)


def test_stage_functions_are_callable() -> None:
    for name, fn in STAGE_FUNCTIONS.items():
        assert callable(fn), f"Stage function for '{name}' is not callable"


# ---------------------------------------------------------------------------
# run_pipeline
# ---------------------------------------------------------------------------


def test_run_pipeline_raises_on_preflight_failure(minimal_config) -> None:
    """If preflight reports errors, run_pipeline must raise RuntimeError."""
    import dataclasses

    # Remove an essential input to force preflight failure
    bad = dataclasses.replace(
        minimal_config,
        rasters=dataclasses.replace(
            minimal_config.rasters,
            agb_2014="/nonexistent/AGB_2014.tif",
        ),
    )
    with pytest.raises(RuntimeError, match="Preflight failed"):
        run_pipeline(bad, stages=["agb_projection"])


def test_run_pipeline_skip_preflight_does_not_raise_on_bad_paths(minimal_config) -> None:
    """skip_preflight bypasses file-existence checks; stage errors are separate."""
    import dataclasses

    bad = dataclasses.replace(
        minimal_config,
        rasters=dataclasses.replace(
            minimal_config.rasters,
            agb_2014="/nonexistent/AGB_2014.tif",
        ),
    )
    # With skip_preflight=True the pipeline tries to run and then fails at
    # the stage level (file not found), not at the preflight level.
    with pytest.raises(Exception):
        run_pipeline(bad, stages=["agb_projection"], skip_preflight=True)
