"""Integration tests for pipelines/disturbance.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from helpers import TEST_SHAPE, make_raster

from forest_carbon.config import AppConfig, SoilSettings
from forest_carbon.pipelines.disturbance import run as run_disturbance
from forest_carbon.runtime import create_run_context

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def lossyear_path(raster_dir: Path) -> Path:
    """Hansen GFC lossyear raster: some pixels lost in 2014-2023 (values 14-23)."""
    data = np.zeros(TEST_SHAPE, dtype="float32")
    data[0, :5] = 17.0  # loss in 2017
    data[1, :5] = 21.0  # loss in 2021
    return make_raster(raster_dir / "Hansen_lossyear.tif", data=data)


@pytest.fixture()
def fire_path(raster_dir: Path) -> Path:
    """MODIS burned area: proportion of years burned (0–11 count)."""
    data = np.zeros(TEST_SHAPE, dtype="float32")
    data[2, :5] = 3.0  # burned 3 of 11 years
    return make_raster(raster_dir / "MODIS_BurnedArea.tif", data=data)


@pytest.fixture()
def disturbance_config(
    minimal_config: AppConfig,
    lossyear_path: Path,
    fire_path: Path,
) -> AppConfig:
    """AppConfig with disturbance rasters wired in."""
    from dataclasses import replace as dc_replace

    soil = SoilSettings(
        disturbance_lossyear=str(lossyear_path),
        disturbance_fire=str(fire_path),
    )
    return dc_replace(minimal_config, soil=soil)


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_disturbance_writes_summary_csv(disturbance_config: AppConfig) -> None:
    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    csv_path = ctx.tables_dir / "disturbance_summary.csv"
    assert csv_path.exists()


def test_disturbance_summary_has_expected_columns(disturbance_config: AppConfig) -> None:
    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    df = pd.read_csv(ctx.tables_dir / "disturbance_summary.csv")
    assert "disturbance_type" in df.columns
    assert "total_carbon_MtC" in df.columns


def test_disturbance_writes_loss_raster(disturbance_config: AppConfig) -> None:
    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    assert (ctx.rasters_dir / "Forest_Loss_Carbon_tCha.tif").exists()


def test_disturbance_writes_fire_raster(disturbance_config: AppConfig) -> None:
    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    assert (ctx.rasters_dir / "Fire_Carbon_tCha.tif").exists()


def test_disturbance_carbon_values_non_negative(disturbance_config: AppConfig) -> None:
    from forest_carbon.raster_utils import open_raster

    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    rd = open_raster(ctx.rasters_dir / "Forest_Loss_Carbon_tCha.tif")
    valid = rd.data[np.isfinite(rd.data)]
    assert float(valid.min()) >= 0.0


def test_disturbance_graceful_with_missing_inputs(minimal_config: AppConfig) -> None:
    """Stage must complete (with warnings) when disturbance rasters are absent."""
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    # minimal_config has no disturbance rasters → stage should not raise
    run_disturbance(minimal_config, ctx, state)
    # Summary CSV is still expected (with zeros for missing pools)
    assert (ctx.tables_dir / "disturbance_summary.csv").exists()


def test_disturbance_propagates_state(disturbance_config: AppConfig) -> None:
    ctx = create_run_context(disturbance_config)
    state: dict[str, Path] = {}
    run_disturbance(disturbance_config, ctx, state)
    assert "disturbance_summary" in state
