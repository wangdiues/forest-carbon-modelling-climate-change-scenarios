"""Integration tests for pipelines/agb_projection.py."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.agb_projection import run
from forest_carbon.raster_utils import open_raster
from forest_carbon.runtime import create_run_context


def test_agb_projection_produces_output_raster(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    result = run(minimal_config, ctx, state)
    assert "agb_2024_projected" in result
    assert result["agb_2024_projected"].exists()


def test_agb_projection_output_is_non_negative(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    result = run(minimal_config, ctx, state)
    rd = open_raster(result["agb_2024_projected"])
    valid = rd.data[np.isfinite(rd.data)]
    assert float(valid.min()) >= 0.0


def test_agb_projection_writes_alpha_csv(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run(minimal_config, ctx, state)
    alpha_csv = ctx.tables_dir / "alpha_coefficient.csv"
    assert alpha_csv.exists()


def test_agb_projection_writes_regression_summary(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run(minimal_config, ctx, state)
    summary = ctx.tables_dir / "agb_evi_regression_summary.txt"
    assert summary.exists()
    content = summary.read_text()
    assert "alpha=" in content


def test_agb_projection_registers_artifacts(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run(minimal_config, ctx, state)
    assert "agb_2024_projected" in ctx.artifacts


def test_agb_projection_propagates_to_state(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run(minimal_config, ctx, state)
    assert "agb_2024_projected" in state
