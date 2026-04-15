"""Tests for checks.py — preflight, smoke, and sanity check functions."""
from __future__ import annotations

from pathlib import Path

import pytest

from forest_carbon.checks import run_preflight, run_sanity, run_smoke
from forest_carbon.config import AppConfig, ModelingSettings, ScienceSettings


# ---------------------------------------------------------------------------
# run_smoke
# ---------------------------------------------------------------------------


def test_run_smoke_passes_with_valid_config(minimal_config: AppConfig) -> None:
    report = run_smoke(minimal_config)
    assert report.ok
    assert report.name == "smoke"


def test_run_smoke_creates_output_directories(minimal_config: AppConfig) -> None:
    run_smoke(minimal_config)
    assert minimal_config.output_root.exists()
    assert minimal_config.runs_root.exists()


def test_run_smoke_all_pipeline_modules_importable(minimal_config: AppConfig) -> None:
    report = run_smoke(minimal_config)
    assert any("pipeline modules" in info for info in report.infos)


# ---------------------------------------------------------------------------
# run_sanity
# ---------------------------------------------------------------------------


def test_run_sanity_passes_with_default_constants(minimal_config: AppConfig) -> None:
    report = run_sanity(minimal_config)
    assert report.ok


def test_run_sanity_warns_on_non_standard_carbon_fraction(minimal_config: AppConfig) -> None:
    import dataclasses

    alt = dataclasses.replace(minimal_config, science=ScienceSettings(carbon_fraction=0.50))
    report = run_sanity(alt)
    assert any("Carbon fraction" in w for w in report.warnings)


def test_run_sanity_fails_on_invalid_co2_factor(minimal_config: AppConfig) -> None:
    import dataclasses

    alt = dataclasses.replace(minimal_config, science=ScienceSettings(co2_conversion_factor=99.9))
    report = run_sanity(alt)
    assert not report.ok
    assert any("CO2 conversion" in e for e in report.errors)


def test_run_sanity_fails_when_root_shoot_ratio_out_of_range(minimal_config: AppConfig) -> None:
    import dataclasses

    bad_science = ScienceSettings(root_shoot_ratios={"Broadleaf": 1.5})
    alt = dataclasses.replace(minimal_config, science=bad_science)
    report = run_sanity(alt)
    assert not report.ok
    assert any("root-to-shoot" in e for e in report.errors)


def test_run_sanity_reports_random_seed(minimal_config: AppConfig) -> None:
    report = run_sanity(minimal_config)
    assert any("Random seed" in info for info in report.infos)


# ---------------------------------------------------------------------------
# run_preflight
# ---------------------------------------------------------------------------


def test_run_preflight_passes_when_agb_files_exist(minimal_config: AppConfig) -> None:
    report = run_preflight(minimal_config, stages=["agb_projection"])
    assert report.ok, report.errors


def test_run_preflight_fails_when_agb_raster_missing(minimal_config: AppConfig, tmp_path: Path) -> None:
    import dataclasses
    from forest_carbon.config import RasterInputs

    bad = dataclasses.replace(
        minimal_config,
        rasters=dataclasses.replace(
            minimal_config.rasters,
            agb_2014=str(tmp_path / "does_not_exist.tif"),
        ),
    )
    report = run_preflight(bad, stages=["agb_projection"])
    assert not report.ok


def test_run_preflight_passes_bgb_when_forest_type_exists(minimal_config: AppConfig) -> None:
    report = run_preflight(minimal_config, stages=["bgb_estimation"])
    assert report.ok, report.errors


def test_run_preflight_validates_npp_rasters_exist(minimal_config: AppConfig) -> None:
    report = run_preflight(minimal_config, stages=["npp_trends"])
    assert report.ok, report.errors


def test_run_preflight_with_no_stages_checks_everything(minimal_config: AppConfig) -> None:
    report = run_preflight(minimal_config)
    # Preflight may warn/fail due to missing optional inputs, but the function must complete
    assert isinstance(report.ok, bool)
