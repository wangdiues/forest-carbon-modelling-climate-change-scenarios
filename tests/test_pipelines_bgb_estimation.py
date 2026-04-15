"""Integration tests for pipelines/bgb_estimation.py."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.agb_projection import run as run_agb
from forest_carbon.pipelines.bgb_estimation import run as run_bgb
from forest_carbon.raster_utils import open_raster
from forest_carbon.runtime import create_run_context


def _run_bgb(config: AppConfig) -> tuple[dict[str, Path], object]:
    ctx = create_run_context(config)
    state: dict[str, Path] = {}
    run_agb(config, ctx, state)
    run_bgb(config, ctx, state)
    return state, ctx


def test_bgb_estimation_produces_three_rasters(minimal_config: AppConfig) -> None:
    state, _ = _run_bgb(minimal_config)
    for key in ("bgb_2014", "bgb_2020", "bgb_2024"):
        assert key in state, f"Missing key: {key}"
        assert state[key].exists()


def test_bgb_estimation_output_is_non_negative(minimal_config: AppConfig) -> None:
    state, _ = _run_bgb(minimal_config)
    rd = open_raster(state["bgb_2024"])
    valid = rd.data[np.isfinite(rd.data)]
    assert float(valid.min()) >= 0.0


def test_bgb_estimation_proportional_to_agb(minimal_config: AppConfig) -> None:
    """BGB should be a fraction of AGB; the ratio should be within [0, 1]."""
    state, _ = _run_bgb(minimal_config)
    agb = open_raster(state["agb_2024_projected"]).data[0]
    bgb = open_raster(state["bgb_2024"]).data[0]
    mask = np.isfinite(agb) & np.isfinite(bgb) & (agb > 0)
    ratios = bgb[mask] / agb[mask]
    assert float(ratios.max()) <= 1.0


def test_bgb_estimation_registers_artifacts(minimal_config: AppConfig) -> None:
    _, ctx = _run_bgb(minimal_config)
    assert "bgb_2024" in ctx.artifacts
