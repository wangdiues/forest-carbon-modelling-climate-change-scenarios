"""Integration tests for pipelines/figures.py."""

from __future__ import annotations

from dataclasses import replace as dc_replace
from pathlib import Path

import numpy as np
from helpers import TEST_SHAPE, make_raster

from forest_carbon.config import AppConfig, CMIPSettings
from forest_carbon.pipeline_runner import run_pipeline


def _write_bioclim_dir(root: Path, n_vars: int = 19) -> Path:
    """Write a minimal set of bioclim GeoTIFFs into *root*."""
    root.mkdir(parents=True, exist_ok=True)
    for i in range(1, n_vars + 1):
        make_raster(
            root / f"bio{i:02d}_v1_0.tif",
            data=np.full(TEST_SHAPE, float(i), dtype="float32"),
        )
    return root


def test_figures_stage_generates_core_outputs(
    minimal_config: AppConfig,
    gedi_csv: Path,
    tmp_path: Path,
) -> None:
    cmip_root = tmp_path / "cmip6"
    hist_dir = cmip_root / "historical" / "1986_2015" / "historical"
    _write_bioclim_dir(hist_dir)
    proj_dir = cmip_root / "MIROC6" / "2021_2050" / "ssp126"
    _write_bioclim_dir(proj_dir)

    cfg = dc_replace(
        minimal_config,
        rasters=dc_replace(
            minimal_config.rasters,
            sentinel_sar_vv=minimal_config.rasters.sentinel_ndvi,
            sentinel_sar_vh=minimal_config.rasters.sentinel_rededge,
        ),
        tables=dc_replace(minimal_config.tables, gedi_csv=str(gedi_csv)),
        cmip=CMIPSettings(
            cmip6_dir=str(cmip_root),
            historical_subdir="historical/1986_2015/historical",
            gcm_periods=["2021_2050"],
            ssps=["ssp126"],
        ),
    )

    context = run_pipeline(
        cfg,
        stages=[
            "agb_projection",
            "bgb_estimation",
            "ensemble_agb",
            "carbon_stock",
            "npp_trends",
            "validation",
            "soc_modeling",
            "disturbance",
            "climate_projection",
            "uncertainty",
            "figures",
        ],
        skip_preflight=True,
    )

    expected_figures = [
        "Climate_SSP_Trajectories.png",
        "National_Carbon_Stock_Temporal.png",
        "Validation_Performance.png",
        "Spatial_CV_Performance.png",
        "Uncertainty_Decomposition.png",
    ]
    for name in expected_figures:
        assert (context.figures_dir / name).exists(), f"Missing figure: {name}"

    expected_artifacts = [
        "Climate_SSP_Trajectories",
        "National_Carbon_Stock_Temporal",
        "Validation_Performance",
        "Spatial_CV_Performance",
        "Uncertainty_Decomposition",
    ]
    for name in expected_artifacts:
        assert name in context.artifacts
