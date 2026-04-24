"""End-to-end integration tests for the forest_carbon pipeline.

These tests run multiple pipeline stages in sequence using the minimal synthetic
fixtures from conftest.py.  They verify:

* multi-stage state propagation (outputs of early stages feed later ones)
* the manifest CSV is written on success
* the manifest CSV is written even when a stage raises an exception
* the artifact registry is populated correctly
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from forest_carbon.config import AppConfig
from forest_carbon.pipeline_runner import run_pipeline

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _manifest_path(context) -> Path:
    return context.run_dir / "OUTPUT_MANIFEST.csv"


# ---------------------------------------------------------------------------
# Happy-path multi-stage run
# ---------------------------------------------------------------------------


def test_e2e_agb_bgb_carbon_stages(minimal_config: AppConfig) -> None:
    """Running agb_projection → bgb_estimation → carbon_stock populates state correctly."""
    context = run_pipeline(
        minimal_config,
        stages=["agb_projection", "bgb_estimation", "carbon_stock"],
        skip_preflight=True,
    )
    manifest = _manifest_path(context)
    assert manifest.exists(), "OUTPUT_MANIFEST.csv must be written on success"
    df = pd.read_csv(manifest)
    stage_names = set(df["stage"])
    assert "agb_projection" in stage_names
    assert "bgb_estimation" in stage_names
    assert "carbon_stock" in stage_names
    assert (minimal_config.output_root / "run_metadata.json").exists()
    assert (minimal_config.output_root / "OUTPUT_MANIFEST.csv").exists()
    assert (minimal_config.output_root / "PROVENANCE.md").exists()
    assert (minimal_config.output_root / "rasters").exists()
    assert (minimal_config.output_root / "maps").exists()
    assert (minimal_config.output_root / "tables").exists()
    assert (minimal_config.output_root / "figures").exists()
    assert (minimal_config.output_root / "models").exists()


def test_e2e_agb_projection_outputs_rasters(minimal_config: AppConfig) -> None:
    """agb_projection must write both the central estimate and CI rasters."""
    context = run_pipeline(
        minimal_config,
        stages=["agb_projection"],
        skip_preflight=True,
    )
    rasters_dir = context.rasters_dir
    assert (rasters_dir / "AGB_2024_projected_500m.tif").exists()
    assert (rasters_dir / "AGB_2024_CI_low_500m.tif").exists()
    assert (rasters_dir / "AGB_2024_CI_high_500m.tif").exists()


def test_e2e_manifest_written_on_stage_failure(minimal_config: AppConfig) -> None:
    """OUTPUT_MANIFEST.csv must be written even when a stage raises an exception.

    This tests the try/finally guarantee in pipeline_runner.run_pipeline.
    """
    from unittest.mock import patch

    from forest_carbon.pipeline_runner import STAGE_FUNCTIONS

    def _failing_stage(config, context, state):
        raise RuntimeError("Simulated stage failure")

    patched = dict(STAGE_FUNCTIONS)
    patched["agb_projection"] = _failing_stage

    with patch.dict(STAGE_FUNCTIONS, patched, clear=False):
        with pytest.raises(RuntimeError, match="Simulated stage failure"):
            run_pipeline(
                minimal_config,
                stages=["agb_projection"],
                skip_preflight=True,
            )
        # The context is not returned on failure, but the manifest is written
        # inside finally — verify by checking the latest run directory.
        # We inspect via the config output root.
        runs_root = minimal_config.runs_root
        run_dirs = sorted(runs_root.iterdir()) if runs_root.exists() else []
        assert run_dirs, "At least one run directory must exist after a failed run"
        latest_manifest = run_dirs[-1] / "OUTPUT_MANIFEST.csv"
        assert latest_manifest.exists(), (
            "OUTPUT_MANIFEST.csv must be written in finally block even on stage failure"
        )


# ---------------------------------------------------------------------------
# NPP trend stage (standalone)
# ---------------------------------------------------------------------------


def test_e2e_npp_trends_stage(minimal_config: AppConfig) -> None:
    """npp_trends stage must produce the slope raster and the national average CSV."""
    context = run_pipeline(
        minimal_config,
        stages=["npp_trends"],
        skip_preflight=True,
    )
    trend_dir = context.rasters_dir / "NPP_trends"
    assert (trend_dir / "NPP_Theil_Sen_Slope_2014-2024.tif").exists()
    assert (context.tables_dir / "national_average_npp.csv").exists()
