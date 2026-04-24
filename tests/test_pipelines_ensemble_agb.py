"""Integration tests for pipelines/ensemble_agb.py."""

from __future__ import annotations

from dataclasses import replace as dc_replace
from pathlib import Path

import pandas as pd

from forest_carbon.config import AppConfig
from forest_carbon.pipelines.ensemble_agb import run as run_ensemble
from forest_carbon.runtime import create_run_context


def test_ensemble_agb_writes_outputs(minimal_config: AppConfig, gedi_csv: Path) -> None:
    cfg = dc_replace(
        minimal_config,
        modeling=dc_replace(minimal_config.modeling, rf_prediction_chunk_size=16),
        rasters=dc_replace(
            minimal_config.rasters,
            sentinel_sar_vv=minimal_config.rasters.sentinel_ndvi,
            sentinel_sar_vh=minimal_config.rasters.sentinel_rededge,
        ),
        tables=dc_replace(minimal_config.tables, gedi_csv=str(gedi_csv)),
    )

    ctx = create_run_context(cfg)
    state: dict[str, Path] = {}
    result = run_ensemble(cfg, ctx, state)

    assert "agb_ensemble" in result
    assert (ctx.rasters_dir / "AGB_Ensemble_100m.tif").exists()
    assert (ctx.tables_dir / "ensemble_weights.csv").exists()
    assert (ctx.tables_dir / "rf_model_cv_folds.csv").exists()
    assert (ctx.tables_dir / "rf_model_cv_performance.csv").exists()
    assert (ctx.maps_dir / "AGB_Ensemble_Map.png").exists()
    assert "agb_ensemble" in state

    weights = pd.read_csv(ctx.tables_dir / "ensemble_weights.csv").iloc[0]
    total_weight = float(weights["weight_rf"]) + float(weights["weight_esa"])
    assert 0.99 <= total_weight <= 1.01
