"""Integration tests for pipelines/uncertainty.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from forest_carbon.config import AppConfig, SoilSettings
from forest_carbon.pipelines.uncertainty import (
    _lognormal_params_from_quantiles,
    _run_sobol_national,
    _soc_lognormal_params_vectorized,
)
from forest_carbon.pipelines.uncertainty import (
    run as run_uncertainty,
)
from forest_carbon.runtime import create_run_context

# ---------------------------------------------------------------------------
# Unit tests
# ---------------------------------------------------------------------------


def test_lognormal_params_positive_mean() -> None:
    mu, sigma = _lognormal_params_from_quantiles(q05=50.0, mean=100.0, q95=180.0)
    assert np.isfinite(mu)
    assert sigma > 0.0


def test_lognormal_params_zero_mean() -> None:
    mu, sigma = _lognormal_params_from_quantiles(q05=0.0, mean=0.0, q95=0.0)
    assert mu == 0.0
    assert sigma == pytest.approx(0.3)


def test_soc_lognormal_params_vectorized_shape() -> None:
    means = np.array([50.0, 100.0, 150.0])
    q05 = np.array([30.0, 60.0, 90.0])
    q95 = np.array([80.0, 150.0, 220.0])
    mu, sigma = _soc_lognormal_params_vectorized(means, q05, q95)
    assert mu.shape == (3,)
    assert sigma.shape == (3,)
    assert np.all(sigma > 0)


def test_sobol_national_returns_four_factors() -> None:
    rng = np.random.default_rng(0)
    agb = np.full(20, 100.0, dtype="float32")
    rsr = np.full(20, 0.22, dtype="float32")
    rows = _run_sobol_national(agb, rsr, None, None, n_samples=16, chunk_size=10, rng=rng)
    assert len(rows) == 4
    assert {r["factor"] for r in rows} == {"AGB", "RSR", "CF", "SOC"}


def test_sobol_indices_in_unit_interval() -> None:
    rng = np.random.default_rng(42)
    agb = np.random.default_rng(1).uniform(50, 200, 50).astype("float32")
    rsr = np.full(50, 0.22, dtype="float32")
    rows = _run_sobol_national(agb, rsr, None, None, n_samples=32, chunk_size=25, rng=rng)
    for row in rows:
        assert 0.0 <= row["S1"] <= 1.0, f"S1 out of range for {row['factor']}"
        assert 0.0 <= row["ST"] <= 1.0, f"ST out of range for {row['factor']}"


def test_sobol_st_ge_s1() -> None:
    """Total-order index must be >= first-order index."""
    rng = np.random.default_rng(7)
    agb = np.random.default_rng(2).uniform(50, 200, 50).astype("float32")
    rsr = np.full(50, 0.22, dtype="float32")
    rows = _run_sobol_national(agb, rsr, None, None, n_samples=64, chunk_size=25, rng=rng)
    for row in rows:
        assert row["ST"] >= row["S1"] - 0.05, (
            f"{row['factor']}: ST={row['ST']:.4f} < S1={row['S1']:.4f}"
        )


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


def test_uncertainty_writes_percentile_rasters(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_uncertainty(minimal_config, ctx, state)
    for fname in (
        "Carbon_Total_P05_500m.tif",
        "Carbon_Total_P50_500m.tif",
        "Carbon_Total_P95_500m.tif",
        "Carbon_CI_Width_500m.tif",
    ):
        assert (ctx.rasters_dir / fname).exists(), f"Missing: {fname}"


def test_uncertainty_writes_decomposition_csv(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_uncertainty(minimal_config, ctx, state)
    csv_path = ctx.tables_dir / "uncertainty_decomposition.csv"
    assert csv_path.exists()
    df = pd.read_csv(csv_path)
    assert "factor" in df.columns
    assert "S1" in df.columns, "uncertainty_decomposition.csv must have S1 (Sobol)"
    assert "ST" in df.columns, "uncertainty_decomposition.csv must have ST (Sobol)"
    assert len(df) == 4


def test_uncertainty_sobol_values_valid(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_uncertainty(minimal_config, ctx, state)
    df = pd.read_csv(ctx.tables_dir / "uncertainty_decomposition.csv")
    assert (df["S1"] >= 0.0).all()
    assert (df["S1"] <= 1.0).all()
    assert (df["ST"] >= 0.0).all()
    assert (df["ST"] <= 1.0).all()


def test_uncertainty_p50_between_p05_p95(minimal_config: AppConfig) -> None:
    from forest_carbon.raster_utils import open_raster

    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_uncertainty(minimal_config, ctx, state)
    p05 = open_raster(ctx.rasters_dir / "Carbon_Total_P05_500m.tif").data[0]
    p50 = open_raster(ctx.rasters_dir / "Carbon_Total_P50_500m.tif").data[0]
    p95 = open_raster(ctx.rasters_dir / "Carbon_Total_P95_500m.tif").data[0]
    valid = np.isfinite(p05) & np.isfinite(p50) & np.isfinite(p95)
    assert valid.any(), "No valid pixels in uncertainty output"
    assert np.all(p50[valid] >= p05[valid])
    assert np.all(p95[valid] >= p50[valid])


def test_uncertainty_respects_mc_iterations(minimal_config: AppConfig, tmp_path: Path) -> None:
    """Stage must read iteration count from config.soil.mc_iterations."""
    from dataclasses import replace as dc_replace

    cfg = dc_replace(minimal_config, soil=SoilSettings(mc_iterations=50, mc_chunk_size=50))
    ctx = create_run_context(cfg)
    state: dict[str, Path] = {}
    # Should complete without error using a small N
    run_uncertainty(cfg, ctx, state)
    assert (ctx.tables_dir / "uncertainty_decomposition.csv").exists()


def test_uncertainty_propagates_state(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    state: dict[str, Path] = {}
    run_uncertainty(minimal_config, ctx, state)
    assert "carbon_p50" in state
    assert "carbon_p05" in state
    assert "carbon_p95" in state
