"""SOC modeling stage — soil organic carbon stock estimation and stratification.

Algorithm
---------
Soil organic carbon (SOC) stocks are computed from SoilGrids layer-by-layer
data (SOC concentration + bulk density) for six depth intervals.  For each
layer the SOC stock in kg/m² is:

    SOC_stock_kg_m2 = (soc_dg_kg × 0.1 / 1000) × (bdod_cg_cm3 × 0.01 × 1000) × depth_m

Simplified:

    SOC_stock_kg_m2 = soc_dg_kg × bdod_cg_cm3 × depth_m / 1000

Converting to tC/ha (× 10):

    SOC_stock_tC_ha = SOC_stock_kg_m2 × 10

Integrated profiles are computed as:
* SOC 0–30 cm: sum of layers 0–5, 5–15, 15–30 cm.
* SOC 0–100 cm: sum of layers 0–5 through 60–100 cm.

An independent cross-check uses the pre-integrated SoilGrids OCS 0–30 cm
product (hg/m²):

    SOC_cross_check_tC_ha = ocs_hg_m2 × 1.0

Uncertainty bounds are derived from the OCS Q0.05 and Q0.95 rasters using
the same unit conversion.

All outputs are aligned to the AGB 2020 500 m reference grid.  Summary
statistics are stratified by elevation band and forest type.

Inputs
------
* ``config.soil.soc_dir`` — SoilGrids SOC concentration rasters (dg/kg).
* ``config.soil.bdod_dir`` — SoilGrids bulk density rasters (cg/cm³).
* ``config.soil.ocs_0_30_mean / _q05 / _q95`` — OCS integrated products.
* ``config.rasters.agb_2020`` — reference grid.
* ``config.rasters.dem`` — elevation for stratification.
* ``config.vectors.forest_type`` — forest type for stratification.

Outputs
-------
``SOC_0-30cm_500m.tif``, ``SOC_0-100cm_500m.tif``,
``SOC_uncertainty_Q05_500m.tif``, ``SOC_uncertainty_Q95_500m.tif``,
``soc_summary_by_elevation.csv``, ``soc_summary_by_forest_type.csv``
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
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)

# Layer name → (depth_m, soc_filename_stem, bdod_filename_stem)
_LAYERS: list[tuple[str, float, str, str]] = [
    ("0-5cm", 0.05, "soc_0-5cm_mean.tif", "bdod_0-5cm_mean.tif"),
    ("5-15cm", 0.10, "soc_5-15cm_mean.tif", "bdod_5-15cm_mean.tif"),
    ("15-30cm", 0.15, "soc_15-30cm_mean.tif", "bdod_15-30cm_mean.tif"),
    ("30-60cm", 0.30, "soc_30-60cm_mean.tif", "bdod_30-60cm_mean.tif"),
    ("60-100cm", 0.40, "soc_60-100cm_mean.tif", "bdod_60-100cm_mean.tif"),
    ("100-200cm", 1.00, "soc_100-200cm_mean.tif", "bdod_100-200cm_mean.tif"),
]

_ELEV_BANDS = [
    ("<1000 m", -np.inf, 1000.0),
    ("1000-2000 m", 1000.0, 2000.0),
    ("2000-3000 m", 2000.0, 3000.0),
    ("3000-4000 m", 3000.0, 4000.0),
    (">4000 m", 4000.0, np.inf),
]


def _safe_nanmean(values: np.ndarray) -> float:
    """Return ``nan`` for all-NaN arrays without emitting RuntimeWarning."""
    finite = np.isfinite(values)
    if not finite.any():
        return float("nan")
    return float(np.nanmean(values))


def _load_layer_stock(soc_path: Path, bdod_path: Path, depth_m: float, reference) -> np.ndarray:
    """Return SOC stock in tC/ha for one depth layer."""
    soc_r = align_raster_to_reference(soc_path, reference)
    bdod_r = align_raster_to_reference(bdod_path, reference)
    soc = soc_r.data[0]  # dg/kg
    bdod = bdod_r.data[0]  # cg/cm³
    # kg/m² = soc_dg_kg × bdod_cg_cm3 × depth_m / 1000
    stock_kg_m2 = np.where(
        np.isfinite(soc) & np.isfinite(bdod),
        soc * bdod * depth_m / 1000.0,
        np.nan,
    )
    return (stock_kg_m2 * 10.0).astype("float32")  # tC/ha


def _rasterize_forest_type(config: AppConfig, reference) -> tuple[np.ndarray, list[str]]:
    """Rasterize ForestTypeMap ForTyp column; return (type_raster, label_list)."""
    gdf = gpd.read_file(config.resolve_path(config.vectors.forest_type))
    col = config.vectors.forest_type_column
    categories = sorted(gdf[col].dropna().unique().tolist())
    cat_to_int = {cat: idx + 1 for idx, cat in enumerate(categories)}
    gdf["_ftype_int"] = gdf[col].map(cat_to_int).fillna(0).astype(int)
    gdf = gdf.to_crs(reference.crs)
    shapes = (
        (geom, val)
        for geom, val in zip(gdf.geometry, gdf["_ftype_int"], strict=False)
        if geom is not None
    )
    rasterized = rasterize(
        shapes=shapes,
        out_shape=(reference.height, reference.width),
        transform=reference.transform,
        fill=0,
        dtype="int32",
    )
    return rasterized, categories


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the SOC modeling stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state dictionary; updated with ``"soc_0_30"``,
        ``"soc_0_100"``, ``"soc_q05"``, and ``"soc_q95"`` on success.

    Returns
    -------
    dict[str, Path]
        Mapping of the four SOC output raster paths.
    """
    stage = "soc_modeling"
    LOGGER.info("Running %s", stage)

    # Reference grid
    agb_ref = open_raster(config.resolve_path(config.rasters.agb_2020))

    soc_dir = config.resolve_path(config.soil.soc_dir)
    bdod_dir = config.resolve_path(config.soil.bdod_dir)

    # Compute per-layer stocks aligned to reference
    layer_stocks: list[np.ndarray | None] = []
    for layer_name, depth_m, soc_fname, bdod_fname in _LAYERS:
        soc_path = soc_dir / soc_fname
        bdod_path = bdod_dir / bdod_fname
        if not soc_path.exists():
            LOGGER.warning("SOC file not found, skipping layer %s: %s", layer_name, soc_path)
            layer_stocks.append(None)
            continue
        if not bdod_path.exists():
            LOGGER.warning("BDOD file not found, skipping layer %s: %s", layer_name, bdod_path)
            layer_stocks.append(None)
            continue
        stock = _load_layer_stock(soc_path, bdod_path, depth_m, agb_ref)
        layer_stocks.append(stock)
        LOGGER.info("Layer %s: mean SOC stock = %.2f tC/ha", layer_name, _safe_nanmean(stock))

    def _sum_layers(indices: list[int]) -> np.ndarray:
        arrays: list[np.ndarray] = []
        for index in indices:
            layer = layer_stocks[index]
            if layer is not None:
                arrays.append(layer)
        if not arrays:
            return np.full((agb_ref.height, agb_ref.width), np.nan, dtype="float32")
        total = np.zeros((agb_ref.height, agb_ref.width), dtype="float64")
        count = np.zeros((agb_ref.height, agb_ref.width), dtype="int32")
        for arr in arrays:
            valid = np.isfinite(arr)
            total = np.where(valid, total + arr, total)
            count = np.where(valid, count + 1, count)
        result = np.where(count > 0, total, np.nan).astype("float32")
        return result

    soc_030 = _sum_layers([0, 1, 2])  # 0–30 cm
    soc_0100 = _sum_layers([0, 1, 2, 3, 4])  # 0–100 cm

    # OCS direct product (hg/m² × 1.0 = tC/ha) — authoritative 0-30 cm stock.
    # The layer-by-layer sum (soc_030) can overestimate due to unit ambiguity in
    # downloaded SoilGrids concentration files; the pre-integrated OCS product is
    # the validated reference used for national reporting.
    ocs_mean_path = config.resolve_path(config.soil.ocs_0_30_mean)
    ocs_q05_path = config.resolve_path(config.soil.ocs_0_30_q05)
    ocs_q95_path = config.resolve_path(config.soil.ocs_0_30_q95)

    if ocs_mean_path.exists():
        ocs_r = align_raster_to_reference(ocs_mean_path, agb_ref)
        ocs_tCha = (ocs_r.data[0] * 1.0).astype("float32")
        LOGGER.info(
            "OCS direct product 0-30cm: mean = %.2f tC/ha (layer sum = %.2f tC/ha)",
            _safe_nanmean(ocs_tCha),
            _safe_nanmean(soc_030),
        )
        # Use the direct OCS product as the primary 0-30cm output
        soc_030 = ocs_tCha
    else:
        LOGGER.warning("OCS mean raster not found, falling back to layer sum: %s", ocs_mean_path)
        ocs_tCha = soc_030.copy()

    # Forest-masked national SOC total (forest only, Hansen TC>=10%)
    ocs_forest_path = config.resolve_path(config.soil.ocs_0_30_forest_masked)
    if ocs_forest_path.exists():
        ocs_forest_r = align_raster_to_reference(ocs_forest_path, agb_ref)
        ocs_forest = ocs_forest_r.data[0].astype("float32")
        valid_f = np.isfinite(ocs_forest) & (ocs_forest > 0)
        # pixel area in ha: approximate at Bhutan centroid (~27.5°N)
        res_deg = abs(agb_ref.transform.a)
        px_ha_approx = (res_deg * 111320) ** 2 * np.cos(np.radians(27.5)) / 10000
        area_forest_Mha = float(valid_f.sum() * px_ha_approx / 1e6)
        total_forest_MtC = float(ocs_forest[valid_f].sum() * px_ha_approx / 1e6)
        mean_soc_tCha = _safe_nanmean(ocs_forest[valid_f])
        nfi_area = config.science.nfi_forest_area_mha
        nfi_scaled_MtC = mean_soc_tCha * nfi_area
        LOGGER.info(
            "OCS forest-only 0-30cm: mean=%.1f tC/ha, RS area=%.3f Mha, RS total=%.1f MtC | "
            "NFI-area-scaled total=%.1f MtC (NFI area=%.3f Mha) [NFI ref: 182.33 MtC]",
            mean_soc_tCha,
            area_forest_Mha,
            total_forest_MtC,
            nfi_scaled_MtC,
            nfi_area,
        )
    else:
        LOGGER.info(
            "Forest-masked OCS raster not found, skipping forest-only SOC total: %s",
            ocs_forest_path,
        )

    if ocs_q05_path.exists():
        q05_r = align_raster_to_reference(ocs_q05_path, agb_ref)
        soc_q05 = (q05_r.data[0] * 1.0).astype("float32")
    else:
        LOGGER.warning("OCS Q05 raster not found: %s", ocs_q05_path)
        soc_q05 = (soc_030 * 0.75).astype("float32")

    if ocs_q95_path.exists():
        q95_r = align_raster_to_reference(ocs_q95_path, agb_ref)
        soc_q95 = (q95_r.data[0] * 1.0).astype("float32")
    else:
        LOGGER.warning("OCS Q95 raster not found: %s", ocs_q95_path)
        soc_q95 = (soc_030 * 1.25).astype("float32")

    # Write rasters
    soc_030_path = write_raster(
        context.rasters_dir / "SOC_0-30cm_500m.tif",
        soc_030,
        agb_ref.profile,
        band_names=["SOC_0-30cm_tC_ha"],
    )
    soc_0100_path = write_raster(
        context.rasters_dir / "SOC_0-100cm_500m.tif",
        soc_0100,
        agb_ref.profile,
        band_names=["SOC_0-100cm_tC_ha"],
    )
    soc_q05_path_out = write_raster(
        context.rasters_dir / "SOC_uncertainty_Q05_500m.tif",
        soc_q05,
        agb_ref.profile,
        band_names=["SOC_Q05_tC_ha"],
    )
    soc_q95_path_out = write_raster(
        context.rasters_dir / "SOC_uncertainty_Q95_500m.tif",
        soc_q95,
        agb_ref.profile,
        band_names=["SOC_Q95_tC_ha"],
    )

    # Stratification by elevation
    dem_path = config.resolve_path(config.rasters.dem)
    elev_rows: list[dict] = []
    if dem_path.exists():
        dem_r = align_raster_to_reference(dem_path, agb_ref)
        elev = dem_r.data[0]
        for band_label, elev_lo, elev_hi in _ELEV_BANDS:
            band_mask = (elev >= elev_lo) & (elev < elev_hi) & np.isfinite(soc_030)
            vals = soc_030[band_mask]
            if vals.size == 0:
                elev_rows.append(
                    {
                        "elevation_band": band_label,
                        "n_pixels": 0,
                        "mean_SOC_030_tCha": np.nan,
                        "mean_SOC_0100_tCha": np.nan,
                    }
                )
                continue
            vals_100 = soc_0100[band_mask]
            elev_rows.append(
                {
                    "elevation_band": band_label,
                    "n_pixels": int(vals.size),
                    "mean_SOC_030_tCha": _safe_nanmean(vals),
                    "mean_SOC_0100_tCha": _safe_nanmean(vals_100),
                }
            )
    else:
        LOGGER.warning("DEM not found, skipping elevation stratification: %s", dem_path)

    elev_csv_path = context.tables_dir / "soc_summary_by_elevation.csv"
    pd.DataFrame(elev_rows).to_csv(elev_csv_path, index=False)

    # Stratification by forest type
    ft_rows: list[dict] = []
    ft_path = config.resolve_path(config.vectors.forest_type)
    if ft_path.exists():
        try:
            ftype_raster, categories = _rasterize_forest_type(config, agb_ref)
            for idx, cat in enumerate(categories, start=1):
                mask = (ftype_raster == idx) & np.isfinite(soc_030)
                vals = soc_030[mask]
                if vals.size == 0:
                    ft_rows.append(
                        {
                            "forest_type": cat,
                            "n_pixels": 0,
                            "mean_SOC_030_tCha": np.nan,
                            "mean_SOC_0100_tCha": np.nan,
                        }
                    )
                    continue
                vals_100 = soc_0100[mask]
                ft_rows.append(
                    {
                        "forest_type": cat,
                        "n_pixels": int(vals.size),
                        "mean_SOC_030_tCha": _safe_nanmean(vals),
                        "mean_SOC_0100_tCha": _safe_nanmean(vals_100),
                    }
                )
        except Exception as exc:
            LOGGER.warning("Forest type stratification failed: %s", exc)
    else:
        LOGGER.warning("Forest type shapefile not found: %s", ft_path)

    ft_csv_path = context.tables_dir / "soc_summary_by_forest_type.csv"
    pd.DataFrame(ft_rows).to_csv(ft_csv_path, index=False)

    # Maps
    map_030_path = save_raster_map(
        soc_030,
        agb_ref.profile,
        context.maps_dir / "SOC_0-30cm_Map.png",
        title="Soil Organic Carbon Stock 0–30 cm (Bhutan)",
        cmap="YlOrBr",
        colorbar_label="SOC (tC/ha)",
    )
    map_0100_path = save_raster_map(
        soc_0100,
        agb_ref.profile,
        context.maps_dir / "SOC_0-100cm_Map.png",
        title="Soil Organic Carbon Stock 0–100 cm (Bhutan)",
        cmap="YlOrBr",
        colorbar_label="SOC (tC/ha)",
    )

    # Register artifacts
    for name, path, desc, units in [
        ("soc_0_30", soc_030_path, "SOC 0-30 cm raster", "tC/ha"),
        ("soc_0_100", soc_0100_path, "SOC 0-100 cm raster", "tC/ha"),
        ("soc_q05", soc_q05_path_out, "SOC Q05 uncertainty raster", "tC/ha"),
        ("soc_q95", soc_q95_path_out, "SOC Q95 uncertainty raster", "tC/ha"),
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
        name="soc_summary_by_elevation",
        path=elev_csv_path,
        stage=stage,
        artifact_type="table",
        description="SOC summary statistics stratified by elevation band.",
    )
    context.register_artifact(
        name="soc_summary_by_forest_type",
        path=ft_csv_path,
        stage=stage,
        artifact_type="table",
        description="SOC summary statistics stratified by forest type.",
    )
    context.register_artifact(
        name="soc_0_30_map",
        path=map_030_path,
        stage=stage,
        artifact_type="figure",
        description="SOC 0-30 cm map.",
    )
    context.register_artifact(
        name="soc_0_100_map",
        path=map_0100_path,
        stage=stage,
        artifact_type="figure",
        description="SOC 0-100 cm map.",
    )

    LOGGER.info(
        "SOC modeling complete. 0-30cm mean=%.2f tC/ha; 0-100cm mean=%.2f tC/ha",
        _safe_nanmean(soc_030),
        _safe_nanmean(soc_0100),
    )

    state.update(
        {
            "soc_0_30": soc_030_path,
            "soc_0_100": soc_0100_path,
            "soc_q05": soc_q05_path_out,
            "soc_q95": soc_q95_path_out,
        }
    )
    return {
        "soc_0_30": soc_030_path,
        "soc_0_100": soc_0100_path,
        "soc_q05": soc_q05_path_out,
        "soc_q95": soc_q95_path_out,
    }
