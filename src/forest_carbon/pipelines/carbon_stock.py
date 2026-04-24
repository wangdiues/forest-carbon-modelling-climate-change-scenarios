"""Carbon stock and change stage — compute ecosystem carbon pools and CO₂ equivalents.

Algorithm
---------
Total ecosystem carbon stock is derived by combining aboveground (AGB) and
belowground (BGB) biomass pools using the IPCC carbon fraction for forest
biomass (default: 0.47 kg C / kg dry biomass):

    C_stock = (AGB + BGB) × carbon_fraction          [tC/ha]
    CO₂e    = C_stock × co2_conversion_factor         [tCO₂/ha]

where ``co2_conversion_factor = 44/12 ≈ 3.67`` converts tonnes of carbon to
tonnes of CO₂ equivalent.

Annual sequestration rates are estimated as the linear change in carbon stock
between the base year (2014) and the target year (2024).

Outputs
-------
Per-year carbon+CO₂e raster stacks for 2014, 2020, and 2024; annual
sequestration rate rasters; national summary CSV.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import AppConfig
from ..plots import save_raster_map
from ..raster_utils import (
    align_raster_to_reference,
    open_raster,
    pixel_area_array_hectares,
    write_raster,
)
from ..runtime import RunContext
from .bgb_estimation import _ratio_raster
from .common import first_existing_path, state_or_config_path

LOGGER = logging.getLogger(__name__)


def _carbon_stack(agb: np.ndarray, bgb: np.ndarray, config: AppConfig) -> np.ndarray:
    """Return a 2-band array with carbon stock (band 0) and CO₂e (band 1).

    Carbon stock = (AGB + BGB) × carbon_fraction  [live biomass pools]
                 + dead_wood + litter              [IPCC Tier 1 fixed estimates,
                                                    applied only to forest pixels]

    Forest pixels are identified as any pixel where AGB is finite and > 0.
    Dead wood and litter constants come from ``config.soil`` (tC/ha).
    """
    total_biomass = agb + bgb
    carbon_stock = total_biomass * config.science.carbon_fraction
    # IPCC Tier 1: add fixed dead wood + litter pools for forest pixels only.
    forest_mask = np.isfinite(agb) & (agb > 0)
    dead_litter_tC_ha = config.soil.deadwood_tCha + config.soil.litter_tCha
    carbon_stock = carbon_stock + np.where(forest_mask, dead_litter_tC_ha, 0.0)
    co2_equivalent = carbon_stock * config.science.co2_conversion_factor
    return np.stack([carbon_stock.astype("float32"), co2_equivalent.astype("float32")], axis=0)


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the carbon stock and change stage.

    The stage selects the best available 2024 AGB product (ensemble > projected)
    and computes three-year (2014, 2020, 2024) carbon and CO₂e stacks together
    with annualised sequestration rates.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"carbon_2024"`` on success.

    Returns
    -------
    dict[str, Path]
        Keys include ``"carbon_2024"`` and ``"bgb_2024_final"``.
    """
    stage = "carbon_stock"
    LOGGER.info("Running %s", stage)

    agb_2024_path = first_existing_path(
        state,
        [
            ("agb_ensemble", config.rasters.agb_ensemble_100m),
            ("agb_2024_projected", config.rasters.agb_2024_projected),
        ],
        config,
    )
    if agb_2024_path is None:
        raise FileNotFoundError("No 2024 AGB raster is available for the carbon stage.")
    agb_2024 = open_raster(agb_2024_path)
    use_ensemble = agb_2024_path.name == "AGB_Ensemble_100m.tif"

    agb_2014_raw = align_raster_to_reference(config.resolve_path(config.rasters.agb_2014), agb_2024)
    agb_2020_raw = align_raster_to_reference(config.resolve_path(config.rasters.agb_2020), agb_2024)
    bgb_2014 = align_raster_to_reference(
        state_or_config_path(state, "bgb_2014", config, config.rasters.bgb_2014),
        agb_2024,
    )
    bgb_2020 = align_raster_to_reference(
        state_or_config_path(state, "bgb_2020", config, config.rasters.bgb_2020),
        agb_2024,
    )

    # ── GEDI-scale calibration ─────────────────────────────────────────────────
    # ESA CCI (L-band SAR) systematically underestimates dense Bhutan forests
    # due to SAR saturation above ~100 t/ha (mean ESA ~44 t/ha vs GEDI ~196 t/ha).
    # When the GEDI-trained ensemble is available we rescale the historical ESA
    # CCI baselines to GEDI magnitude via a pixel-wise correction factor:
    #
    #   correction[px] = AGB_ensemble[px] / AGB_ESA_2020[px]
    #   AGB_2014_gedi  = AGB_ESA_2014 * correction        (spatial pattern preserved)
    #   AGB_2020_gedi  = AGB_ensemble                     (GEDI-calibrated)
    #   AGB_2024_gedi  = AGB_ensemble + ΔAGB_ESA_scaled   (projected forward)
    #
    # This approach (Baccini et al. 2012; Mitchard et al. 2013) preserves the
    # ESA CCI inter-annual change pattern while correcting its systematic bias.
    if use_ensemble:
        esa_2020 = agb_2020_raw.data[0].astype("float32")
        ensemble_arr = agb_2024.data[0].astype("float32")

        # Pixel-wise correction factor (ensemble ÷ ESA_2020); cap outliers.
        with np.errstate(divide="ignore", invalid="ignore"):
            corr = np.where(esa_2020 > 1.0, ensemble_arr / esa_2020, np.nan)
        finite_corr = corr[np.isfinite(corr)]
        median_corr = float(np.nanmedian(finite_corr)) if len(finite_corr) else 1.0
        corr = np.where(np.isfinite(corr), np.clip(corr, 0.2, 20.0), median_corr)

        agb_2014_arr = np.clip(agb_2014_raw.data[0] * corr, 0.0, None).astype("float32")
        agb_2020_arr = ensemble_arr  # ensemble IS the GEDI-calibrated 2020 AGB

        # 2024: project the ESA-scale Δ(2020→2024) onto the GEDI baseline.
        agb_proj_path = state.get("agb_2024_projected") or config.resolve_path(
            config.rasters.agb_2024_projected
        )
        if agb_proj_path and Path(agb_proj_path).exists():
            agb_proj = align_raster_to_reference(agb_proj_path, agb_2024)
            delta_esa = (agb_proj.data[0] - esa_2020).astype("float32")
            agb_2024_arr = np.clip(ensemble_arr + delta_esa * median_corr, 0.0, None).astype(
                "float32"
            )
        else:
            agb_2024_arr = ensemble_arr  # fallback: no projection available

        LOGGER.info(
            "GEDI calibration applied: median correction=%.2f×  "
            "AGB means: ESA_2014=%.1f → GEDI_2014=%.1f t/ha | "
            "ESA_2020=%.1f → GEDI_2020=%.1f t/ha | GEDI_2024=%.1f t/ha",
            median_corr,
            float(np.nanmean(agb_2014_raw.data[0])),
            float(np.nanmean(agb_2014_arr)),
            float(np.nanmean(esa_2020)),
            float(np.nanmean(agb_2020_arr)),
            float(np.nanmean(agb_2024_arr)),
        )
    else:
        agb_2014_arr = agb_2014_raw.data[0].astype("float32")
        agb_2020_arr = agb_2020_raw.data[0].astype("float32")
        agb_2024_arr = agb_2024.data[0].astype("float32")

    # Use the BGB 2024 already computed by bgb_estimation when the grids match,
    # avoiding a redundant shapefile read and rasterization.  When ensemble AGB is
    # used (100 m vs 500 m), the grids will differ so we must recompute.
    bgb_2024_state_path = state.get("bgb_2024")
    if bgb_2024_state_path and Path(bgb_2024_state_path).exists():
        bgb_2024_aligned = align_raster_to_reference(bgb_2024_state_path, agb_2024)
        bgb_2024 = bgb_2024_aligned.data[0].astype("float32")
        LOGGER.info("carbon_stock: loaded bgb_2024 from pipeline state (%s).", bgb_2024_state_path)
    else:
        ratio = _ratio_raster(config, agb_2024, stage=stage)
        bgb_2024 = (agb_2024.data[0] * ratio).astype("float32")
        LOGGER.info("carbon_stock: recomputed bgb_2024 from forest-type shapefile.")
    bgb_2024_name = "BGB_Ensemble_100m.tif" if use_ensemble else "BGB_2024_500m.tif"
    bgb_2024_path = write_raster(
        context.rasters_dir / bgb_2024_name,
        bgb_2024,
        agb_2024.profile,
        band_names=["BGB_2024_t_ha"],
    )

    carbon_2014 = _carbon_stack(agb_2014_arr, bgb_2014.data[0], config)
    carbon_2020 = _carbon_stack(agb_2020_arr, bgb_2020.data[0], config)
    carbon_2024 = _carbon_stack(agb_2024_arr, bgb_2024, config)

    carbon_dir = context.rasters_dir / "final_carbon_products"
    carbon_dir.mkdir(parents=True, exist_ok=True)
    carbon_2014_path = write_raster(
        carbon_dir / "Carbon_CO2_2014.tif",
        carbon_2014,
        agb_2024.profile,
        band_names=["Carbon_2014_tC_ha", "CO2eq_2014_tCO2_ha"],
    )
    carbon_2020_path = write_raster(
        carbon_dir / "Carbon_CO2_2020.tif",
        carbon_2020,
        agb_2024.profile,
        band_names=["Carbon_2020_tC_ha", "CO2eq_2020_tCO2_ha"],
    )
    carbon_2024_path = write_raster(
        carbon_dir / "Carbon_CO2_2024.tif",
        carbon_2024,
        agb_2024.profile,
        band_names=["Carbon_2024_tC_ha", "CO2eq_2024_tCO2_ha"],
    )

    time_period_years = config.science.target_year - config.science.base_year
    annual_carbon_seq = ((carbon_2024[0] - carbon_2014[0]) / time_period_years).astype("float32")
    annual_co2_seq = ((carbon_2024[1] - carbon_2014[1]) / time_period_years).astype("float32")
    annual_carbon_path = write_raster(
        carbon_dir / "Annual_Carbon_Sequestration_Rate.tif",
        annual_carbon_seq,
        agb_2024.profile,
        band_names=["Annual_Carbon_Sequestration_Rate_tC_ha_yr"],
    )
    annual_co2_path = write_raster(
        carbon_dir / "Annual_CO2_Sequestration_Rate.tif",
        annual_co2_seq,
        agb_2024.profile,
        band_names=["Annual_CO2_Sequestration_Rate_tCO2_ha_yr"],
    )

    # Geodesic pixel-area array — correct for geographic (EPSG:4326) and projected CRS.
    # For EPSG:4326, area varies by latitude; using a scalar would introduce a
    # systematic ~10-20% error in national carbon totals.
    pixel_area_ha = pixel_area_array_hectares(agb_2024.profile)

    # RS-based forest area (pixels where carbon > 0)
    forest_mask_2020 = carbon_2020[0] > 0
    rs_forest_area_Mha = float(np.nansum(pixel_area_ha[forest_mask_2020]) / 1e6)
    nfi_area = config.science.nfi_forest_area_mha

    def _rs_total(band: np.ndarray) -> float:
        return float(np.nansum(band * pixel_area_ha) / 1e6)

    def _nfi_scaled(rs_total: float) -> float:
        """Scale RS national total to NFI forest area using mean density."""
        if rs_forest_area_Mha > 0:
            return rs_total / rs_forest_area_Mha * nfi_area
        return rs_total

    totals_c = [_rs_total(carbon_2014[0]), _rs_total(carbon_2020[0]), _rs_total(carbon_2024[0])]
    totals_co2 = [_rs_total(carbon_2014[1]), _rs_total(carbon_2020[1]), _rs_total(carbon_2024[1])]

    LOGGER.info(
        "National carbon stock (RS area=%.3f Mha, NFI area=%.3f Mha): "
        "RS-total=%.1f MtC | NFI-area-scaled=%.1f MtC (2020)",
        rs_forest_area_Mha,
        nfi_area,
        totals_c[1],
        _nfi_scaled(totals_c[1]),
    )

    summary = pd.DataFrame(
        {
            "Year": [config.science.base_year, 2020, config.science.target_year],
            "Total_Carbon_Stock_MtC": totals_c,
            "Total_CO2_Equivalent_MtCO2": totals_co2,
            "NFI_area_scaled_Carbon_MtC": [_nfi_scaled(t) for t in totals_c],
            "RS_forest_area_Mha": [rs_forest_area_Mha] * 3,
            "NFI_forest_area_Mha": [nfi_area] * 3,
        }
    )
    summary_path = context.tables_dir / "national_carbon_stock_summary.csv"
    summary.to_csv(summary_path, index=False)

    # Elevation-band stratified carbon summary
    try:
        dem_raster = align_raster_to_reference(config.resolve_path(config.rasters.dem), agb_2024)
        elevation = dem_raster.data[0]
        elevation_bands = [
            (0, 1000, "0-1000m"),
            (1000, 2000, "1000-2000m"),
            (2000, 3000, "2000-3000m"),
            (3000, 4000, "3000-4000m"),
            (4000, 10_000, ">4000m"),
        ]
        elev_rows = []
        for lo, hi, label in elevation_bands:
            band_mask = np.isfinite(elevation) & (elevation >= lo) & (elevation < hi)
            for year, carb in zip(
                [config.science.base_year, 2020, config.science.target_year],
                [carbon_2014, carbon_2020, carbon_2024], strict=False,
            ):
                masked = np.where(band_mask, carb[0], np.nan)
                elev_rows.append(
                    {
                        "Elevation_Band": label,
                        "Year": year,
                        "Total_Carbon_Stock_MtC": float(np.nansum(masked * pixel_area_ha) / 1e6),
                    }
                )
        elev_df = pd.DataFrame(elev_rows)
        elev_path = context.tables_dir / "carbon_by_elevation_band.csv"
        elev_df.to_csv(elev_path, index=False)
        context.register_artifact(
            name="carbon_by_elevation_band",
            path=elev_path,
            stage=stage,
            artifact_type="table",
            description="Carbon stock by elevation band (0-1000m, …, >4000m) for all years.",
        )
        LOGGER.info("Elevation-band stratification written to %s", elev_path)
    except Exception as exc:
        LOGGER.warning("Elevation-band stratification skipped: %s", exc)

    carbon_map = save_raster_map(
        carbon_2024[0],
        agb_2024.profile,
        context.maps_dir / "Carbon_Stock_2024_Map.png",
        title="Total Carbon Stock in 2024",
        cmap="Greens",
        colorbar_label="Carbon (tC/ha)",
    )
    sequestration_map = save_raster_map(
        annual_carbon_seq,
        agb_2024.profile,
        context.maps_dir / "Annual_Carbon_Sequestration_Rate_Map.png",
        title="Annual Carbon Sequestration Rate (2014-2024)",
        cmap="RdYlGn",
        colorbar_label="Carbon sequestration (tC/ha/yr)",
        midpoint=0.0,
    )

    for name, path, units, description in (
        (
            "bgb_2024_final",
            bgb_2024_path,
            "t/ha",
            "BGB raster recalculated to match the final AGB grid.",
        ),
        ("carbon_2014", carbon_2014_path, "tC/ha,tCO2/ha", "Carbon and CO2 raster stack for 2014."),
        ("carbon_2020", carbon_2020_path, "tC/ha,tCO2/ha", "Carbon and CO2 raster stack for 2020."),
        ("carbon_2024", carbon_2024_path, "tC/ha,tCO2/ha", "Carbon and CO2 raster stack for 2024."),
        (
            "annual_carbon_sequestration_rate",
            annual_carbon_path,
            "tC/ha/yr",
            "Annualized carbon sequestration rate raster.",
        ),
        (
            "annual_co2_sequestration_rate",
            annual_co2_path,
            "tCO2/ha/yr",
            "Annualized CO2 sequestration rate raster.",
        ),
    ):
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type="raster",
            units=units,
            description=description,
        )
    for name, path, artifact_type, description in (
        ("national_carbon_stock_summary", summary_path, "table", "National carbon summary table."),
        ("carbon_stock_2024_map", carbon_map, "figure", "Rendered 2024 carbon stock map."),
        (
            "annual_carbon_sequestration_rate_map",
            sequestration_map,
            "figure",
            "Rendered annual sequestration rate map.",
        ),
    ):
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type=artifact_type,
            description=description,
        )

    if use_ensemble:
        context.register_artifact(
            name="bgb_ensemble",
            path=bgb_2024_path,
            stage=stage,
            artifact_type="raster",
            units="t/ha",
            description="BGB raster aligned to the ensemble AGB product.",
        )
        state["bgb_ensemble"] = bgb_2024_path
    state["bgb_2024_final"] = bgb_2024_path
    state["carbon_2024"] = carbon_2024_path
    return {
        "bgb_2024_final": bgb_2024_path,
        "carbon_2024": carbon_2024_path,
        **({"bgb_ensemble": bgb_2024_path} if use_ensemble else {}),
    }
