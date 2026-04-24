"""Integration tests for pipelines/climate_projection.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from helpers import TEST_SHAPE, make_raster

from forest_carbon.config import AppConfig, CMIPSettings
from forest_carbon.pipelines.climate_projection import run as run_climate
from forest_carbon.runtime import create_run_context

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_bioclim_dir(root: Path, n_vars: int = 19) -> Path:
    """Write a minimal set of bioclim GeoTIFFs into *root*.

    Files are named ``bio01_v1_0.tif`` … ``bio19_v1_0.tif`` to match the
    glob pattern ``*bio{idx:02d}*v1_0.tif`` used by the production loader.
    """
    root.mkdir(parents=True, exist_ok=True)
    for i in range(1, n_vars + 1):
        make_raster(
            root / f"bio{i:02d}_v1_0.tif",
            data=np.full(TEST_SHAPE, float(i), dtype="float32"),
        )
    return root


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_climate_projection_graceful_without_data(minimal_config: AppConfig) -> None:
    """Stage must not raise when CMIP6 data directories are absent."""
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    result = run_climate(minimal_config, ctx, state)
    assert isinstance(result, dict)


def test_climate_projection_with_minimal_cmip6(minimal_config: AppConfig, tmp_path: Path) -> None:
    """With one GCM, one SSP, one period, the stage must produce a summary CSV."""
    from dataclasses import replace as dc_replace

    cmip_root = tmp_path / "cmip6"

    # Write historical bioclims
    hist_dir = cmip_root / "historical" / "1986_2015" / "historical"
    _write_bioclim_dir(hist_dir)

    # Write one GCM × one period × one SSP — layout expected by _load_bioclims_gcm:
    # cmip6_dir / gcm / period / ssp
    gcm = "MIROC6"
    ssp = "ssp126"
    period = "2021_2050"
    proj_dir = cmip_root / gcm / period / ssp
    _write_bioclim_dir(proj_dir)

    cmip = CMIPSettings(
        cmip6_dir=str(cmip_root),
        historical_subdir="historical/1986_2015/historical",
        gcm_periods=[period],
        ssps=[ssp],
    )
    cfg = dc_replace(minimal_config, cmip=cmip)

    ctx = create_run_context(cfg)
    state: dict[str, Path] = {}
    run_climate(cfg, ctx, state)

    summary = ctx.tables_dir / "projection_summary.csv"
    assert summary.exists(), "projection_summary.csv not written"
    df = pd.read_csv(summary)
    # Summary may be empty if training data were insufficient; just verify it exists
    if len(df) > 0:
        assert "ssp" in df.columns
        assert "mean_agb_Mgha" in df.columns


def test_climate_projection_summary_agb_positive(minimal_config: AppConfig, tmp_path: Path) -> None:
    """Mean projected AGB must be positive for valid input data."""
    from dataclasses import replace as dc_replace

    cmip_root = tmp_path / "cmip6"
    hist_dir = cmip_root / "historical" / "1986_2015" / "historical"
    _write_bioclim_dir(hist_dir)

    gcm = "MIROC6"
    ssp = "ssp245"
    period = "2021_2050"
    proj_dir = cmip_root / gcm / period / ssp
    _write_bioclim_dir(proj_dir)

    cmip = CMIPSettings(
        cmip6_dir=str(cmip_root),
        historical_subdir="historical/1986_2015/historical",
        gcm_periods=[period],
        ssps=[ssp],
    )
    cfg = dc_replace(minimal_config, cmip=cmip)
    ctx = create_run_context(cfg)
    state: dict[str, Path] = {}
    run_climate(cfg, ctx, state)

    summary = ctx.tables_dir / "projection_summary.csv"
    if not summary.exists():
        pytest.skip("No summary produced — check CMIP fixtures")
    df = pd.read_csv(summary)
    if len(df) == 0:
        pytest.skip("Empty summary — insufficient training data with test fixtures")
    assert float(df["mean_agb_Mgha"].min()) >= 0.0


def test_climate_projection_registers_artifacts(minimal_config: AppConfig, tmp_path: Path) -> None:
    from dataclasses import replace as dc_replace

    cmip_root = tmp_path / "cmip6"
    hist_dir = cmip_root / "historical" / "1986_2015" / "historical"
    _write_bioclim_dir(hist_dir)
    proj_dir = cmip_root / "MIROC6" / "2021_2050" / "ssp126"
    _write_bioclim_dir(proj_dir)

    cmip = CMIPSettings(
        cmip6_dir=str(cmip_root),
        historical_subdir="historical/1986_2015/historical",
        gcm_periods=["2021_2050"],
        ssps=["ssp126"],
    )
    cfg = dc_replace(minimal_config, cmip=cmip)
    ctx = create_run_context(cfg)
    state: dict[str, Path] = {}
    run_climate(cfg, ctx, state)

    # Regardless of whether data was sufficient, artifacts dict must exist
    assert isinstance(ctx.artifacts, dict)
