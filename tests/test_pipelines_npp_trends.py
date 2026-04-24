"""Integration tests for pipelines/npp_trends.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.npp_trends import _trend_metrics
from forest_carbon.pipelines.npp_trends import run as run_npp
from forest_carbon.raster_utils import open_raster
from forest_carbon.runtime import create_run_context

# ---------------------------------------------------------------------------
# Unit tests for _trend_metrics
# ---------------------------------------------------------------------------


def test_trend_metrics_known_linear_series() -> None:
    years = np.array([2014.0, 2015.0, 2016.0, 2017.0, 2018.0])
    values = years * 2.0  # perfect linear trend, slope = 2
    slope, intercept, pvalue = _trend_metrics(years, values, min_observations=4)
    assert pytest.approx(slope, rel=1e-3) == 2.0
    assert not np.isnan(pvalue)


def test_trend_metrics_returns_nan_below_min_observations() -> None:
    years = np.array([2014.0, 2015.0, 2016.0])
    values = np.array([100.0, 110.0, 120.0])
    slope, intercept, pvalue = _trend_metrics(years, values, min_observations=4)
    assert np.isnan(slope)
    assert np.isnan(intercept)
    assert np.isnan(pvalue)


def test_trend_metrics_filters_nan_values() -> None:
    years = np.array([2014.0, 2015.0, 2016.0, 2017.0, 2018.0])
    values = np.array([100.0, np.nan, 120.0, 130.0, 140.0])
    # 4 valid observations >= min_observations=4 → should not return nan
    slope, intercept, pvalue = _trend_metrics(years, values, min_observations=4)
    assert not np.isnan(slope)


def test_trend_metrics_pvalue_in_unit_interval() -> None:
    rng = np.random.default_rng(99)
    years = np.arange(2014.0, 2025.0)
    values = years + rng.normal(0, 5, len(years))
    slope, _, pvalue = _trend_metrics(years, values, min_observations=4)
    assert 0.0 <= pvalue <= 1.0


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_npp_trends_produces_slope_raster(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    result = run_npp(minimal_config, ctx, state)
    assert "npp_theil_sen_slope" in result
    assert result["npp_theil_sen_slope"].exists()


def test_npp_trends_produces_p_value_raster(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_npp(minimal_config, ctx, state)
    yr_range = f"{minimal_config.science.npp_start_year}-{minimal_config.science.npp_end_year}"
    p_val_path = ctx.rasters_dir / "NPP_trends" / f"NPP_Mann_Kendall_P_Value_{yr_range}.tif"
    assert p_val_path.exists()


def test_npp_trends_produces_national_average_csv(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_npp(minimal_config, ctx, state)
    csv_path = ctx.tables_dir / "national_average_npp.csv"
    assert csv_path.exists()
    import pandas as pd

    df = pd.read_csv(csv_path)
    n_years = minimal_config.science.npp_end_year - minimal_config.science.npp_start_year + 1
    assert len(df) == n_years


def test_npp_trends_slope_raster_has_finite_pixels(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    result = run_npp(minimal_config, ctx, state)
    rd = open_raster(result["npp_theil_sen_slope"])
    # At least some pixels should be finite
    assert np.any(np.isfinite(rd.data))
