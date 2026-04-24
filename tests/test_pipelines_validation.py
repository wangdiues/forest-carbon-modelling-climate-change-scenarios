"""Integration tests for pipelines/validation.py."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.agb_projection import run as run_agb
from forest_carbon.pipelines.bgb_estimation import run as run_bgb
from forest_carbon.pipelines.validation import run as run_validation
from forest_carbon.runtime import create_run_context


def _run_validation(config: AppConfig):
    ctx = create_run_context(config)
    state: dict[str, Path] = {}
    run_agb(config, ctx, state)
    run_bgb(config, ctx, state)
    run_validation(config, ctx, state)
    return state, ctx


def test_validation_produces_summary_csv(minimal_config: AppConfig) -> None:
    state, ctx = _run_validation(minimal_config)
    assert "validation_summary" in state
    assert state["validation_summary"].exists()


def test_validation_summary_has_expected_columns(minimal_config: AppConfig) -> None:
    _, ctx = _run_validation(minimal_config)
    df = pd.read_csv(ctx.tables_dir / "validation_metrics_summary.csv")
    for col in ("Pool", "Forest_Type", "n_plots", "R2", "RMSE", "MAE", "MBE"):
        assert col in df.columns, f"Missing column: {col}"


def test_validation_summary_includes_overall_row(minimal_config: AppConfig) -> None:
    _, ctx = _run_validation(minimal_config)
    df = pd.read_csv(ctx.tables_dir / "validation_metrics_summary.csv")
    assert "Overall" in df["Forest_Type"].values


def test_validation_produces_scatter_plots(minimal_config: AppConfig) -> None:
    _, ctx = _run_validation(minimal_config)
    assert (ctx.figures_dir / "AGB_Validation_Scatter.png").exists()
    assert (ctx.figures_dir / "BGB_Validation_Scatter.png").exists()


def test_validation_produces_elevation_band_summary(minimal_config: AppConfig) -> None:
    _, ctx = _run_validation(minimal_config)
    elev_summary = ctx.tables_dir / "validation_by_elevation_band.csv"
    assert elev_summary.exists()
    df = pd.read_csv(elev_summary)
    assert not df.empty
    assert "Elevation_Band" in df.columns


def test_validation_raises_without_agb_raster(minimal_config: AppConfig) -> None:
    import dataclasses

    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}  # empty state — no AGB rasters produced yet
    # Remove the fallback config paths too so nothing is found
    bad = dataclasses.replace(
        minimal_config,
        rasters=dataclasses.replace(
            minimal_config.rasters,
            agb_ensemble_100m="/nonexistent/path.tif",
            agb_2024_projected="/nonexistent/path.tif",
        ),
    )
    with pytest.raises(FileNotFoundError):
        run_validation(bad, ctx, state)
