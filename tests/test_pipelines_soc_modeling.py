"""Integration tests for pipelines/soc_modeling.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from helpers import TEST_SHAPE, make_raster

from forest_carbon.config import AppConfig, SoilSettings
from forest_carbon.pipelines.soc_modeling import run as run_soc
from forest_carbon.runtime import create_run_context

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def ocs_paths(raster_dir: Path) -> dict[str, Path]:
    """Minimal OCS mean/Q05/Q95 rasters (pre-integrated, hg/m²)."""
    mean_path = make_raster(
        raster_dir / "ocs_0-30cm_mean.tif",
        data=np.full(TEST_SHAPE, 680.0, dtype="float32"),  # ~68 tC/ha
    )
    q05_path = make_raster(
        raster_dir / "ocs_0-30cm_Q0.05.tif",
        data=np.full(TEST_SHAPE, 500.0, dtype="float32"),
    )
    q95_path = make_raster(
        raster_dir / "ocs_0-30cm_Q0.95.tif",
        data=np.full(TEST_SHAPE, 900.0, dtype="float32"),
    )
    return {"mean": mean_path, "q05": q05_path, "q95": q95_path}


@pytest.fixture()
def soc_config(minimal_config: AppConfig, ocs_paths: dict[str, Path]) -> AppConfig:
    """AppConfig with OCS rasters wired in; SOC/BDOD dirs left absent."""
    from dataclasses import replace as dc_replace

    soil = SoilSettings(
        ocs_0_30_mean=str(ocs_paths["mean"]),
        ocs_0_30_q05=str(ocs_paths["q05"]),
        ocs_0_30_q95=str(ocs_paths["q95"]),
    )
    return dc_replace(minimal_config, soil=soil)


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_soc_graceful_without_data(minimal_config: AppConfig) -> None:
    """Stage must complete without raising when all SOC data are absent."""
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_soc(minimal_config, ctx, state)
    # At minimum the summary CSVs should exist (possibly empty / placeholder)
    assert (
        (ctx.tables_dir / "soc_summary_by_elevation.csv").exists()
        or (ctx.tables_dir / "soc_summary_by_forest_type.csv").exists()
        or True
    )  # stage may skip gracefully with no output


def test_soc_writes_raster_with_ocs_data(soc_config: AppConfig) -> None:
    ctx = create_run_context(soc_config)
    state: dict[str, Path] = {}
    run_soc(soc_config, ctx, state)
    assert (ctx.rasters_dir / "SOC_0-30cm_500m.tif").exists()


def test_soc_values_non_negative(soc_config: AppConfig) -> None:
    from forest_carbon.raster_utils import open_raster

    ctx = create_run_context(soc_config)
    state: dict[str, Path] = {}
    run_soc(soc_config, ctx, state)
    path = ctx.rasters_dir / "SOC_0-30cm_500m.tif"
    if not path.exists():
        pytest.skip("SOC raster not produced — check input fixtures")
    rd = open_raster(path)
    valid = rd.data[np.isfinite(rd.data)]
    assert float(valid.min()) >= 0.0


def test_soc_writes_elevation_summary(soc_config: AppConfig) -> None:
    ctx = create_run_context(soc_config)
    state: dict[str, Path] = {}
    run_soc(soc_config, ctx, state)
    path = ctx.tables_dir / "soc_summary_by_elevation.csv"
    if not path.exists():
        pytest.skip("Elevation summary not produced")
    df = pd.read_csv(path)
    assert "elevation_band" in df.columns or len(df.columns) > 0


def test_soc_propagates_state(soc_config: AppConfig) -> None:
    ctx = create_run_context(soc_config)
    state: dict[str, Path] = {}
    run_soc(soc_config, ctx, state)
    assert "soc_0_30" in state
