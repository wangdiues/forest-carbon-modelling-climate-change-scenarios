"""Integration tests for pipelines/carbon_stock.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.agb_projection import run as run_agb
from forest_carbon.pipelines.bgb_estimation import run as run_bgb
from forest_carbon.pipelines.carbon_stock import _carbon_stack
from forest_carbon.pipelines.carbon_stock import run as run_carbon
from forest_carbon.raster_utils import open_raster
from forest_carbon.runtime import create_run_context


def _run_carbon(config: AppConfig):
    ctx = create_run_context(config)
    state: dict[str, Path] = {}
    run_agb(config, ctx, state)
    run_bgb(config, ctx, state)
    run_carbon(config, ctx, state)
    return state, ctx


# ---------------------------------------------------------------------------
# Unit test for _carbon_stack
# ---------------------------------------------------------------------------


def test_carbon_stack_values(minimal_config: AppConfig) -> None:
    agb = np.array([[100.0, 200.0]])
    bgb = np.array([[25.0, 50.0]])
    stack = _carbon_stack(agb, bgb, minimal_config)
    # Band 0 = C stock = (AGB + BGB) * carbon_fraction + dead_wood + litter
    # All pixels are forest (agb > 0), so dead_litter is added to both.
    dead_litter = minimal_config.soil.deadwood_tCha + minimal_config.soil.litter_tCha
    expected_c = (agb + bgb) * minimal_config.science.carbon_fraction + dead_litter
    np.testing.assert_allclose(stack[0], expected_c, rtol=1e-5)


def test_carbon_stack_co2_band(minimal_config: AppConfig) -> None:
    agb = np.array([[100.0]])
    bgb = np.array([[25.0]])
    stack = _carbon_stack(agb, bgb, minimal_config)
    # Band 1 = CO2e = C_stock * co2_conversion_factor
    dead_litter = minimal_config.soil.deadwood_tCha + minimal_config.soil.litter_tCha
    c_stock = (agb + bgb) * minimal_config.science.carbon_fraction + dead_litter
    expected_co2 = c_stock * minimal_config.science.co2_conversion_factor
    np.testing.assert_allclose(stack[1], expected_co2, rtol=1e-5)


def test_carbon_stack_non_forest_pixels_excluded(minimal_config: AppConfig) -> None:
    """Zero-AGB (non-forest) pixels must not receive dead wood + litter."""
    agb = np.array([[0.0, 100.0]])
    bgb = np.array([[0.0, 25.0]])
    stack = _carbon_stack(agb, bgb, minimal_config)
    dead_litter = minimal_config.soil.deadwood_tCha + minimal_config.soil.litter_tCha
    # Non-forest pixel: no dead_litter addition
    expected_non_forest = 0.0 * minimal_config.science.carbon_fraction
    np.testing.assert_allclose(stack[0, 0, 0], expected_non_forest, atol=1e-6)
    # Forest pixel: dead_litter added
    expected_forest = 125.0 * minimal_config.science.carbon_fraction + dead_litter
    np.testing.assert_allclose(stack[0, 0, 1], expected_forest, rtol=1e-5)


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_carbon_stock_produces_three_year_rasters(minimal_config: AppConfig) -> None:
    state, ctx = _run_carbon(minimal_config)
    final_dir = ctx.rasters_dir / "final_carbon_products"
    for fname in ("Carbon_CO2_2014.tif", "Carbon_CO2_2020.tif", "Carbon_CO2_2024.tif"):
        assert (final_dir / fname).exists()


def test_carbon_stock_national_summary_csv(minimal_config: AppConfig) -> None:
    state, ctx = _run_carbon(minimal_config)
    summary_path = ctx.tables_dir / "national_carbon_stock_summary.csv"
    assert summary_path.exists()
    df = pd.read_csv(summary_path)
    assert len(df) == 3
    assert "Total_Carbon_Stock_MtC" in df.columns


def test_carbon_stock_values_positive(minimal_config: AppConfig) -> None:
    state, ctx = _run_carbon(minimal_config)
    final_dir = ctx.rasters_dir / "final_carbon_products"
    rd = open_raster(final_dir / "Carbon_CO2_2024.tif")
    valid = rd.data[np.isfinite(rd.data)]
    assert float(valid.min()) >= 0.0


def test_carbon_stock_propagates_carbon_2024_to_state(minimal_config: AppConfig) -> None:
    state, _ = _run_carbon(minimal_config)
    assert "carbon_2024" in state
    assert state["carbon_2024"].exists()
