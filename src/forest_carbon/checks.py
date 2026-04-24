"""Preflight, smoke, and sanity validation for the forest-carbon pipeline.

Three complementary check types are provided:

``run_smoke``
    Fast import check — verifies that all pipeline modules load without error
    and that output directories can be created.  Run this first to catch
    environment or installation issues.

``run_preflight``
    File-existence and schema check — verifies that every required input file
    is present on disk and that CSV/shapefile schemas match the configured
    column names.  Should be run before executing any pipeline stages.

``run_sanity``
    Scientific integrity check — validates that physics constants (carbon
    fraction, CO₂ conversion factor), root-to-shoot ratios, and randomness
    configuration are consistent with published values.  Should be run after
    changing ``config/scenarios.yaml``.

All functions return a :class:`CheckReport` that separates errors (blocking),
warnings (advisory), and informational messages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path

import pandas as pd

from .config import AppConfig
from .constants import ALLOWED_CO2_FACTORS, PIPELINE_STAGES
from .vector_utils import vector_columns


@dataclass(slots=True)
class CheckReport:
    """Aggregated results from a single check run.

    Attributes
    ----------
    name:
        Identifier for the check type (``"smoke"``, ``"preflight"``,
        ``"sanity"``).
    errors:
        List of blocking failure messages.  A non-empty list means the check
        failed and the pipeline should not proceed.
    warnings:
        List of advisory messages that do not block execution but should be
        reviewed.
    infos:
        List of informational pass messages.
    ok:
        ``True`` when there are no errors (warnings are permitted).
    """

    name: str
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return ``True`` when there are no errors."""
        return not self.errors


def _require_path(report: CheckReport, label: str, path: Path) -> None:
    if path.exists():
        report.infos.append(f"[PASS] {label}: {path}")
    else:
        report.errors.append(f"[FAIL] Missing {label}: {path}")


def _require_any(report: CheckReport, label: str, paths: list[Path]) -> None:
    if any(path.exists() for path in paths):
        report.infos.append(f"[PASS] {label}: one or more candidate files found")
    else:
        candidates = ", ".join(str(path) for path in paths)
        report.errors.append(f"[FAIL] Missing {label}: none of [{candidates}] exist")


def _check_csv_columns(report: CheckReport, label: str, path: Path, columns: list[str]) -> None:
    if not path.exists():
        return
    available = set(pd.read_csv(path, nrows=1).columns)
    missing = [column for column in columns if column not in available]
    if missing:
        report.errors.append(f"[FAIL] {label} missing columns: {', '.join(missing)}")
    else:
        report.infos.append(f"[PASS] {label} columns verified")


def _check_vector_columns(report: CheckReport, label: str, path: Path, columns: list[str]) -> None:
    if not path.exists():
        return
    available = set(vector_columns(path))
    missing = [column for column in columns if column not in available]
    if missing:
        report.errors.append(f"[FAIL] {label} missing columns: {', '.join(missing)}")
    else:
        report.infos.append(f"[PASS] {label} columns verified")


def run_smoke(config: AppConfig) -> CheckReport:
    report = CheckReport(name="smoke")
    report.infos.append(f"[PASS] Config loaded from {config.config_path}")

    config.output_root.mkdir(parents=True, exist_ok=True)
    config.runs_root.mkdir(parents=True, exist_ok=True)
    report.infos.append(f"[PASS] Output directories are available under {config.output_root}")

    for stage in PIPELINE_STAGES:
        import_module(f"forest_carbon.pipelines.{stage}")
    report.infos.append("[PASS] All pipeline modules import successfully")
    return report


def run_sanity(config: AppConfig, run_dir: str | Path | None = None) -> CheckReport:
    report = CheckReport(name="sanity")
    carbon_fraction = config.science.carbon_fraction
    if abs(carbon_fraction - 0.47) < 1e-9:
        report.infos.append("[PASS] Carbon fraction is set to 0.47")
    else:
        report.warnings.append(f"[WARN] Carbon fraction differs from 0.47: {carbon_fraction}")

    co2_factor = config.science.co2_conversion_factor
    if any(abs(co2_factor - allowed) < 1e-9 for allowed in ALLOWED_CO2_FACTORS):
        report.infos.append("[PASS] CO2 conversion factor is scientifically consistent")
    else:
        report.errors.append(f"[FAIL] Unexpected CO2 conversion factor: {co2_factor}")

    if config.modeling.random_seed is None:
        report.errors.append("[FAIL] Random seed is not configured")
    else:
        report.infos.append(f"[PASS] Random seed is set to {config.modeling.random_seed}")

    invalid_ratios = {
        key: value
        for key, value in config.science.root_shoot_ratios.items()
        if value < 0 or value > 1
    }
    if invalid_ratios:
        report.errors.append(f"[FAIL] Invalid root-to-shoot ratios: {invalid_ratios}")
    else:
        report.infos.append("[PASS] Root-to-shoot ratios are within [0, 1]")

    manifest_path = (
        Path(run_dir) / config.project.latest_manifest_name
        if run_dir
        else config.latest_manifest_path
    )
    if manifest_path.exists():
        report.infos.append(f"[PASS] Output manifest found at {manifest_path}")
    else:
        report.warnings.append(f"[WARN] Output manifest not found at {manifest_path}")
    return report


def run_preflight(config: AppConfig, stages: list[str] | None = None) -> CheckReport:
    selected = set(stages or PIPELINE_STAGES)
    report = CheckReport(name="preflight")

    if "agb_projection" in selected:
        _require_path(report, "AGB 2014 raster", config.resolve_path(config.rasters.agb_2014))
        _require_path(report, "AGB 2020 raster", config.resolve_path(config.rasters.agb_2020))
        _require_path(report, "EVI 2014 raster", config.resolve_path(config.rasters.evi_2014))
        _require_path(report, "EVI 2020 raster", config.resolve_path(config.rasters.evi_2020))
        _require_path(report, "EVI slope raster", config.resolve_path(config.rasters.evi_slope))

    if "bgb_estimation" in selected:
        _require_path(report, "Forest type vector", config.resolve_path(config.vectors.forest_type))
        _check_vector_columns(
            report,
            "Forest type vector",
            config.resolve_path(config.vectors.forest_type),
            [config.vectors.forest_type_column],
        )
        if "agb_projection" not in selected:
            _require_path(
                report,
                "Projected AGB 2024 raster",
                config.resolve_path(config.rasters.agb_2024_projected),
            )

    if "ensemble_agb" in selected:
        _require_path(report, "GEDI table", config.resolve_path(config.tables.gedi_csv))
        _check_csv_columns(
            report,
            "GEDI table",
            config.resolve_path(config.tables.gedi_csv),
            [
                config.columns.gedi.longitude,
                config.columns.gedi.latitude,
                config.columns.gedi.agb_observed,
            ],
        )
        _require_path(
            report, "Sentinel NDVI raster", config.resolve_path(config.rasters.sentinel_ndvi)
        )
        _require_path(
            report, "Sentinel RedEdge raster", config.resolve_path(config.rasters.sentinel_rededge)
        )
        _require_path(report, "DEM raster", config.resolve_path(config.rasters.dem))
        _require_path(report, "Slope raster", config.resolve_path(config.rasters.slope))
        _require_path(report, "Aspect raster", config.resolve_path(config.rasters.aspect))
        _require_path(report, "ESA AGB raster", config.resolve_path(config.rasters.esa_agb_2020))

    if "carbon_stock" in selected:
        _require_path(report, "AGB 2014 raster", config.resolve_path(config.rasters.agb_2014))
        _require_path(report, "AGB 2020 raster", config.resolve_path(config.rasters.agb_2020))
        _require_path(report, "Forest type vector", config.resolve_path(config.vectors.forest_type))
        if "bgb_estimation" not in selected:
            _require_path(report, "BGB 2014 raster", config.resolve_path(config.rasters.bgb_2014))
            _require_path(report, "BGB 2020 raster", config.resolve_path(config.rasters.bgb_2020))
        if "ensemble_agb" not in selected and "agb_projection" not in selected:
            _require_any(
                report,
                "Final 2024 AGB raster",
                [
                    config.resolve_path(config.rasters.agb_ensemble_100m),
                    config.resolve_path(config.rasters.agb_2024_projected),
                ],
            )

    if "npp_trends" in selected:
        for path in config.expected_npp_paths():
            _require_path(report, f"NPP raster {path.name}", path)

    if "validation" in selected:
        _require_path(report, "NFI table", config.resolve_path(config.tables.nfi_csv))
        _check_csv_columns(
            report,
            "NFI table",
            config.resolve_path(config.tables.nfi_csv),
            [
                config.columns.nfi.longitude,
                config.columns.nfi.latitude,
                config.columns.nfi.agb_observed,
                config.columns.nfi.bgb_observed,
            ],
        )
        if "ensemble_agb" not in selected and "agb_projection" not in selected:
            _require_any(
                report,
                "Predicted AGB raster",
                [
                    config.resolve_path(config.rasters.agb_ensemble_100m),
                    config.resolve_path(config.rasters.agb_2024_projected),
                ],
            )
        if "carbon_stock" not in selected and "bgb_estimation" not in selected:
            _require_any(
                report,
                "Predicted BGB raster",
                [
                    config.resolve_path(config.rasters.bgb_ensemble_100m),
                    config.resolve_path(config.rasters.bgb_2024),
                ],
            )

    if "soc_modeling" in selected:
        _require_path(
            report,
            "OCS 0-30cm mean raster",
            config.resolve_path(config.soil.ocs_0_30_mean),
        )
        _require_path(
            report,
            "SOC 0-5cm concentration raster",
            config.resolve_path(config.soil.soc_dir) / "soc_0-5cm_mean.tif",
        )
        _require_path(
            report,
            "Bulk density 0-5cm raster",
            config.resolve_path(config.soil.bdod_dir) / "bdod_0-5cm_mean.tif",
        )

    if "disturbance" in selected:
        _require_path(
            report,
            "Hansen lossyear raster",
            config.resolve_path(config.soil.disturbance_lossyear),
        )
        _require_path(
            report,
            "MODIS burned area raster",
            config.resolve_path(config.soil.disturbance_fire),
        )

    if "climate_projection" in selected:
        cmip6_dir = config.resolve_path(config.cmip.cmip6_dir)
        if not cmip6_dir.exists():
            report.errors.append(f"[FAIL] Missing CMIP6 bioclims directory: {cmip6_dir}")
        else:
            gcm_dirs = [d for d in cmip6_dir.iterdir() if d.is_dir() and d.name != "historical"]
            if not gcm_dirs:
                report.errors.append(
                    f"[FAIL] No GCM subdirectories found in CMIP6 dir: {cmip6_dir}"
                )
            else:
                # Check that at least one GCM directory contains bio rasters
                any_found = any(
                    list(gcm_dir.glob("**/*bio01*v1_0.tif"))
                    or list(gcm_dir.glob("**/*bio1*v1_0.tif"))
                    for gcm_dir in gcm_dirs
                )
                if any_found:
                    report.infos.append(
                        f"[PASS] CMIP6 bioclim directory contains {len(gcm_dirs)} GCM(s)"
                    )
                else:
                    report.errors.append(
                        f"[FAIL] No bio01 bioclim files found under any GCM directory in {cmip6_dir}"
                    )

    if "uncertainty" in selected:
        _require_path(report, "AGB 2020 raster", config.resolve_path(config.rasters.agb_2020))
        soc_path = config.resolve_path(config.soil.ocs_0_30_mean)
        if not soc_path.exists() and "soc_modeling" not in selected:
            report.warnings.append(
                f"[WARN] SOC raster not found at {soc_path} and soc_modeling stage is not "
                "selected — SOC will be excluded from Monte Carlo uncertainty."
            )
        elif soc_path.exists():
            report.infos.append(f"[PASS] SOC raster found: {soc_path}")

    return report
