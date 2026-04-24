"""Disturbance analysis stage — forest loss, fire, litter, and deadwood carbon.

Algorithm
---------
Forest Loss (Hansen GFC, 2014–2023):
* Pixels where ``lossyear`` is in [14, 23] are flagged as disturbed.
* Carbon released = AGB_2014 × loss_mask × carbon_fraction (tC/ha).
* CO₂ equivalent = carbon × 3.67 (tCO₂/ha).

Fire (MODIS Burned Area, 2014–2024):
* Fire frequency = MODIS_BurnedArea / 11 (proportion of years burned).
* Combustion fraction 0.35 (IPCC Tier 1 default).
* Fire carbon = AGB_2020 × fire_mask × combustion_fraction × carbon_fraction.

Dead Wood and Litter (IPCC Tier 1 spatial):
* Constants from NFI: litter = 7.37 tC/ha, deadwood = 3.16 tC/ha.
* Applied uniformly over all forested pixels derived from ForestTypeMap.

Disturbance Probability Map:
* disturbance_prob = (loss_mask + fire_frequency.clip(0,1)) / 2

All rasters are aligned to the AGB 2020 500 m reference grid.

Inputs
------
* ``config.soil.disturbance_lossyear`` — Hansen lossyear raster.
* ``config.soil.disturbance_fire`` — MODIS burned area raster.
* ``config.rasters.agb_2014`` / ``agb_2020`` — AGB rasters.
* ``config.vectors.forest_type`` — forest type polygon shapefile.

Outputs
-------
``Forest_Loss_Carbon_tCha.tif``, ``Fire_Carbon_tCha.tif``,
``Disturbance_Probability.tif``, ``Litter_Carbon_tCha.tif``,
``DeadWood_Carbon_tCha.tif``, ``disturbance_summary.csv``
"""

from __future__ import annotations

import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize

from ..config import AppConfig
from ..plots import save_raster_map
from ..raster_utils import (
    align_raster_to_reference,
    open_raster,
    pixel_area_array_hectares,
    write_raster,
)
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)

_FIRE_YEARS = 11  # 2014-2024 inclusive


def _forest_mask_from_shapefile(config: AppConfig, reference) -> np.ndarray:
    """Return boolean array (H, W) marking forested pixels."""
    gdf = gpd.read_file(config.resolve_path(config.vectors.forest_type))
    col = config.vectors.forest_mask_column
    if col in gdf.columns:
        forest_values = set(config.vectors.forest_mask_values)
        forest_gdf = gdf[gdf[col].isin(forest_values)].copy()
    else:
        forest_gdf = gdf.copy()
    forest_gdf = forest_gdf.to_crs(reference.crs)
    shapes = ((geom, 1) for geom in forest_gdf.geometry if geom is not None)
    mask = rasterize(
        shapes=shapes,
        out_shape=(reference.height, reference.width),
        transform=reference.transform,
        fill=0,
        dtype="uint8",
    )
    return np.asarray(mask, dtype=bool)


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the disturbance analysis stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state dictionary; updated with ``"disturbance_prob"``,
        ``"forest_loss_carbon"``, ``"fire_carbon"``, and
        ``"disturbance_summary"`` on success.

    Returns
    -------
    dict[str, Path]
        Mapping of output raster paths.
    """
    stage = "disturbance"
    LOGGER.info("Running %s", stage)

    agb_ref = open_raster(config.resolve_path(config.rasters.agb_2020))
    agb_2014_r = align_raster_to_reference(config.resolve_path(config.rasters.agb_2014), agb_ref)
    agb_2014 = agb_2014_r.data[0]
    agb_2020 = agb_ref.data[0]

    cf = config.science.carbon_fraction
    co2_factor = config.science.co2_conversion_factor

    # ------------------------------------------------------------------
    # Forest Loss
    # ------------------------------------------------------------------
    lossyear_path = config.resolve_path(config.soil.disturbance_lossyear)
    if lossyear_path.exists():
        loss_r = align_raster_to_reference(lossyear_path, agb_ref, resampling="nearest")
        lossyear = loss_r.data[0]
        forest_loss_mask = (lossyear >= 14.0) & (lossyear <= 23.0)
    else:
        LOGGER.warning("Hansen lossyear raster not found: %s — using zero loss mask", lossyear_path)
        forest_loss_mask = np.zeros((agb_ref.height, agb_ref.width), dtype=bool)
        lossyear = np.zeros((agb_ref.height, agb_ref.width), dtype="float32")

    loss_agb_Mgha = np.where(forest_loss_mask & np.isfinite(agb_2014), agb_2014, 0.0)
    loss_carbon_tCha = loss_agb_Mgha * cf
    loss_co2_tCO2ha = loss_carbon_tCha * co2_factor

    # ------------------------------------------------------------------
    # Fire
    # ------------------------------------------------------------------
    fire_path = config.resolve_path(config.soil.disturbance_fire)
    combustion_fraction = config.soil.combustion_fraction
    if fire_path.exists():
        fire_r = align_raster_to_reference(fire_path, agb_ref, resampling="nearest")
        fire_count = fire_r.data[0]
        fire_count = np.where(np.isfinite(fire_count), fire_count, 0.0)
    else:
        LOGGER.warning("MODIS burned area raster not found: %s — using zero fire", fire_path)
        fire_count = np.zeros((agb_ref.height, agb_ref.width), dtype="float32")

    fire_mask = fire_count > 0.0
    fire_frequency = np.clip(fire_count / _FIRE_YEARS, 0.0, 1.0)
    fire_carbon_tCha = np.where(
        fire_mask & np.isfinite(agb_2020),
        agb_2020 * combustion_fraction * cf,
        0.0,
    ).astype("float32")

    # ------------------------------------------------------------------
    # Forest mask for litter / deadwood
    # ------------------------------------------------------------------
    ft_path = config.resolve_path(config.vectors.forest_type)
    if ft_path.exists():
        try:
            forest_mask = _forest_mask_from_shapefile(config, agb_ref)
        except Exception as exc:
            LOGGER.warning("Could not derive forest mask from shapefile: %s", exc)
            forest_mask = np.isfinite(agb_2020) & (agb_2020 > 0.0)
    else:
        LOGGER.warning("Forest type shapefile not found: %s — using AGB>0 as forest mask", ft_path)
        forest_mask = np.isfinite(agb_2020) & (agb_2020 > 0.0)

    litter_tCha_const = config.soil.litter_tCha
    deadwood_tCha_const = config.soil.deadwood_tCha

    litter_arr = np.where(forest_mask, litter_tCha_const, 0.0).astype("float32")
    deadwood_arr = np.where(forest_mask, deadwood_tCha_const, 0.0).astype("float32")

    # ------------------------------------------------------------------
    # Disturbance probability
    # ------------------------------------------------------------------
    dist_prob = np.clip(
        (forest_loss_mask.astype("float32") + fire_frequency.astype("float32")) / 2.0,
        0.0,
        1.0,
    ).astype("float32")

    # ------------------------------------------------------------------
    # Summary (total carbon by disturbance type in MtC)
    # ------------------------------------------------------------------
    # Geodesic pixel area (ha per pixel, 2-D array). For geographic CRS this
    # varies by latitude; using the naive degree² formula would give ~2e-9 ha
    # per pixel for 500 m EPSG:4326 data instead of the correct ~22 ha.
    pixel_area_ha = pixel_area_array_hectares(agb_ref.profile)

    def _total_MtC(arr_tCha: np.ndarray) -> float:
        return float(np.nansum(arr_tCha * pixel_area_ha) / 1e6)

    summary_rows = [
        {
            "disturbance_type": "forest_loss",
            "total_carbon_MtC": _total_MtC(loss_carbon_tCha),
            "total_co2eq_MtCO2": _total_MtC(loss_co2_tCO2ha),
        },
        {
            "disturbance_type": "fire",
            "total_carbon_MtC": _total_MtC(fire_carbon_tCha),
            "total_co2eq_MtCO2": _total_MtC(fire_carbon_tCha * co2_factor),
        },
        {
            "disturbance_type": "litter",
            "total_carbon_MtC": _total_MtC(litter_arr),
            "total_co2eq_MtCO2": _total_MtC(litter_arr * co2_factor),
        },
        {
            "disturbance_type": "deadwood",
            "total_carbon_MtC": _total_MtC(deadwood_arr),
            "total_co2eq_MtCO2": _total_MtC(deadwood_arr * co2_factor),
        },
    ]

    LOGGER.info(
        "Disturbance summary: forest_loss=%.3f MtC, fire=%.3f MtC, "
        "litter=%.3f MtC, deadwood=%.3f MtC",
        summary_rows[0]["total_carbon_MtC"],
        summary_rows[1]["total_carbon_MtC"],
        summary_rows[2]["total_carbon_MtC"],
        summary_rows[3]["total_carbon_MtC"],
    )

    # ------------------------------------------------------------------
    # Write rasters
    # ------------------------------------------------------------------
    loss_carbon_arr = loss_carbon_tCha.astype("float32")

    loss_path = write_raster(
        context.rasters_dir / "Forest_Loss_Carbon_tCha.tif",
        loss_carbon_arr,
        agb_ref.profile,
        band_names=["Forest_Loss_Carbon_tC_ha"],
    )
    fire_path_out = write_raster(
        context.rasters_dir / "Fire_Carbon_tCha.tif",
        fire_carbon_tCha,
        agb_ref.profile,
        band_names=["Fire_Carbon_tC_ha"],
    )
    dist_prob_path = write_raster(
        context.rasters_dir / "Disturbance_Probability.tif",
        dist_prob,
        agb_ref.profile,
        band_names=["Disturbance_Probability_0_1"],
    )
    litter_path = write_raster(
        context.rasters_dir / "Litter_Carbon_tCha.tif",
        litter_arr,
        agb_ref.profile,
        band_names=["Litter_Carbon_tC_ha"],
    )
    deadwood_path = write_raster(
        context.rasters_dir / "DeadWood_Carbon_tCha.tif",
        deadwood_arr,
        agb_ref.profile,
        band_names=["DeadWood_Carbon_tC_ha"],
    )

    summary_csv_path = context.tables_dir / "disturbance_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_csv_path, index=False)

    # Maps
    map_loss_path = save_raster_map(
        loss_carbon_arr,
        agb_ref.profile,
        context.maps_dir / "Forest_Loss_Carbon_Map.png",
        title="Forest Loss Carbon (2014–2023) in Bhutan",
        cmap="Reds",
        colorbar_label="Carbon loss (tC/ha)",
    )
    map_fire_path = save_raster_map(
        fire_carbon_tCha,
        agb_ref.profile,
        context.maps_dir / "Fire_Carbon_Map.png",
        title="Fire-Released Carbon (2014–2024) in Bhutan",
        cmap="hot_r",
        colorbar_label="Fire carbon (tC/ha)",
    )
    map_prob_path = save_raster_map(
        dist_prob,
        agb_ref.profile,
        context.maps_dir / "Disturbance_Probability_Map.png",
        title="Disturbance Probability Map — Bhutan",
        cmap="YlOrRd",
        colorbar_label="Probability [0–1]",
    )

    # Register artifacts
    for name, path, desc, units in [
        ("forest_loss_carbon", loss_path, "Forest loss carbon raster", "tC/ha"),
        ("fire_carbon", fire_path_out, "Fire combustion carbon raster", "tC/ha"),
        ("disturbance_prob", dist_prob_path, "Disturbance probability raster", ""),
        ("litter_carbon", litter_path, "Litter carbon raster (IPCC Tier 1)", "tC/ha"),
        ("deadwood_carbon", deadwood_path, "Deadwood carbon raster (IPCC Tier 1)", "tC/ha"),
    ]:
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type="raster",
            units=units,
            description=desc,
        )
    context.register_artifact(
        name="disturbance_summary",
        path=summary_csv_path,
        stage=stage,
        artifact_type="table",
        description="Total carbon loss by disturbance type (MtC).",
    )
    for name, path in [
        ("forest_loss_carbon_map", map_loss_path),
        ("fire_carbon_map", map_fire_path),
        ("disturbance_prob_map", map_prob_path),
    ]:
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type="figure",
            description=f"Map: {name.replace('_', ' ')}.",
        )

    state.update(
        {
            "disturbance_prob": dist_prob_path,
            "forest_loss_carbon": loss_path,
            "fire_carbon": fire_path_out,
            "disturbance_summary": summary_csv_path,
        }
    )
    return {
        "disturbance_prob": dist_prob_path,
        "forest_loss_carbon": loss_path,
        "fire_carbon": fire_path_out,
        "disturbance_summary": summary_csv_path,
    }
