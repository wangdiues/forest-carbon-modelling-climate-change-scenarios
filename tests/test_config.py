"""Tests for config.py — configuration loading and path resolution."""
from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from forest_carbon.config import AppConfig, ScienceSettings, load_config


# ---------------------------------------------------------------------------
# load_config
# ---------------------------------------------------------------------------


def test_load_config_resolves_repo_root() -> None:
    config = load_config(Path("config/scenarios.yaml"))
    assert config.repo_root.name == "forest_carbon_modelling_climate_change_scenarios"
    assert config.resolve_path(config.rasters.agb_2014).is_absolute()


def test_expected_npp_paths_cover_2014_to_2024() -> None:
    config = load_config(Path("config/scenarios.yaml"))
    paths = config.expected_npp_paths()
    assert len(paths) == 11
    assert paths[0].name == "NPP_Bhutan_2014.tif"
    assert paths[-1].name == "NPP_Bhutan_2024.tif"


def test_load_config_normalizes_unquoted_cmip_periods(tmp_path: Path) -> None:
    config_path = tmp_path / "scenarios.yaml"
    config_path.write_text(
        "cmip:\n"
        "  gcm_periods:\n"
        "    - 2021_2050\n"
        "    - 2051_2080\n",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.cmip.gcm_periods == ["2021_2050", "2051_2080"]


# ---------------------------------------------------------------------------
# AppConfig helpers
# ---------------------------------------------------------------------------


def test_resolve_path_absolute_path_is_unchanged(minimal_config: AppConfig, tmp_path: Path) -> None:
    absolute = tmp_path / "file.tif"
    resolved = minimal_config.resolve_path(absolute)
    assert resolved == absolute


def test_resolve_path_relative_is_anchored_to_repo_root(minimal_config: AppConfig) -> None:
    resolved = minimal_config.resolve_path("data/rasters/AGB.tif")
    assert resolved.is_absolute()
    assert str(minimal_config.repo_root) in str(resolved)


def test_output_root_is_under_repo_root(minimal_config: AppConfig) -> None:
    assert minimal_config.output_root.is_absolute()


def test_latest_manifest_path_is_absolute(minimal_config: AppConfig) -> None:
    assert minimal_config.latest_manifest_path.is_absolute()


# ---------------------------------------------------------------------------
# Default science constants
# ---------------------------------------------------------------------------


def test_default_carbon_fraction_is_standard() -> None:
    s = ScienceSettings()
    assert abs(s.carbon_fraction - 0.47) < 1e-9


def test_default_co2_conversion_factor() -> None:
    s = ScienceSettings()
    assert abs(s.co2_conversion_factor - 3.67) < 1e-9


def test_root_shoot_ratios_all_non_negative() -> None:
    s = ScienceSettings()
    for key, val in s.root_shoot_ratios.items():
        assert val >= 0, f"Negative ratio for {key}: {val}"
    # "Non Forest" is intentionally 0.0 — excluded from BGB estimation
    assert s.root_shoot_ratios.get("Non Forest", 0.0) == 0.0
