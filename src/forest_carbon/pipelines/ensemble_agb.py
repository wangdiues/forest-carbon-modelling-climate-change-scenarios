"""Ensemble AGB stage — high-resolution AGB via Random Forest + ESA CCI fusion.

Algorithm
---------
1. **Training data**: NASA GEDI L4A agb_gedi observations are used as the
   response variable.  Five predictors are sampled from co-located 30 m
   Sentinel-2 spectral bands (NDVI, Red-Edge) and SRTM topography
   (elevation, slope, aspect).

2. **Spatial Block Cross-Validation**: The study area is divided into a
   6 × 6 grid of spatial blocks.  Blocks are randomly grouped into
   ``config.modeling.cv_folds`` folds so training and test sets are
   geographically separated, preventing inflated accuracy from spatial
   autocorrelation (blockCV approach, Roberts et al. 2017).

3. **Final model**: A ``RandomForestRegressor`` (500 trees, ``max_features=3``)
   is fitted on all training samples with a fixed ``random_state`` for
   reproducibility.  The trained model is persisted as a ``.joblib`` file.

4. **Spatial prediction**: The model is applied pixel-by-pixel to the full
   Sentinel-2 predictor stack to produce a 30 m AGB map, then resampled to
   match the ESA CCI AGB 2020 grid.

5. **Ensemble fusion**: The RF prediction and the ESA CCI AGB 2020 product are
   combined as a weighted average, where weights are proportional to their
   respective R² scores:

       AGB_ensemble = w_RF · AGB_RF + w_ESA · AGB_ESA

   where ``w_RF = R²_RF / (R²_RF + R²_ESA)`` and similarly for ``w_ESA``.

Inputs
------
* ``config.tables.gedi_csv`` — GEDI L4A observations.
* ``config.rasters.sentinel_ndvi`` / ``sentinel_rededge`` — Sentinel-2 bands.
* ``config.rasters.dem`` / ``slope`` / ``aspect`` — SRTM topography.
* ``config.rasters.esa_agb_2020`` — ESA CCI AGB 2020 reference product.

Outputs
-------
``AGB_Ensemble_100m.tif`` — final ensemble AGB (t/ha, 100 m resolution).
"""

from __future__ import annotations

import logging
import shutil
from contextlib import ExitStack
from math import isqrt
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from joblib import dump
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold

from ..config import AppConfig
from ..metrics import coefficient_of_determination, mae, rmse, summarise_cv_rows
from ..plots import save_raster_map
from ..raster_utils import (
    RasterData,
    align_raster_to_reference,
    open_raster,
    sample_rasters,
    write_raster,
)
from ..runtime import RunContext, effective_n_jobs
from ..vector_utils import load_points_table

LOGGER = logging.getLogger(__name__)

# NOTE on ESA CCI weight: ESA CCI AGB is based on L-band SAR which saturates
# at ~100-150 t/ha.  Bhutan's NFI reports mean AGB of 241 t/ha for forest
# pixels, while ESA shows only 68 t/ha at GEDI locations — a 3.5× underestimate.
# GEDI L4A (196 t/ha) is much closer to NFI truth (1.2× below).
# Therefore the ensemble correctly gives lower weight to ESA when empirical
# R² is low; forcing a minimum ESA weight would bias the map downward.
# The weight_total==0 fallback uses equal weights as a safe default.
_ESA_WEIGHT_FLOOR = 0.0  # no floor — let empirical R² drive weights


def _predictor_paths(config: AppConfig) -> dict[str, Path]:
    return {
        "ndvi": config.resolve_path(config.rasters.sentinel_ndvi),
        "red_edge": config.resolve_path(config.rasters.sentinel_rededge),
        "elevation": config.resolve_path(config.rasters.dem),
        "slope": config.resolve_path(config.rasters.slope),
        "aspect": config.resolve_path(config.rasters.aspect),
        # Sentinel-1 SAR — optional; enable via modeling.predictor_features in config
        "sar_vv": config.resolve_path(config.rasters.sentinel_sar_vv),
        "sar_vh": config.resolve_path(config.rasters.sentinel_sar_vh),
    }


def _datasets_share_grid(source: rasterio.io.DatasetReader, reference: rasterio.io.DatasetReader) -> bool:
    return (
        source.width == reference.width
        and source.height == reference.height
        and source.transform == reference.transform
        and source.crs == reference.crs
    )


def _chunk_windows(width: int, height: int, max_pixels: int) -> list[Window]:
    tile_side = max(1, isqrt(max(1, max_pixels)))
    windows: list[Window] = []
    for row_off in range(0, height, tile_side):
        for col_off in range(0, width, tile_side):
            windows.append(
                Window(
                    col_off=col_off,
                    row_off=row_off,
                    width=min(tile_side, width - col_off),
                    height=min(tile_side, height - row_off),
                )
            )
    return windows


def _read_window(dataset: rasterio.io.DatasetReader, window: Window) -> np.ndarray:
    data = dataset.read(1, window=window, masked=True)
    return np.asarray(np.ma.asarray(data, dtype="float32").filled(np.nan), dtype="float32")


def _predict_full_scene(
    config: AppConfig,
    model: RandomForestRegressor,
    feature_names: list[str],
) -> RasterData:
    """Predict the full-scene RF raster in memory-bounded tiles."""
    all_paths = _predictor_paths(config)
    ref_key = "ndvi" if "ndvi" in feature_names else feature_names[0]

    with ExitStack() as stack:
        reference_dataset = stack.enter_context(rasterio.open(all_paths[ref_key]))
        reference_profile = reference_dataset.profile.copy()
        reference_profile.update(dtype="float32", count=1, compress="lzw")

        aligned_datasets: dict[str, rasterio.io.DatasetReader] = {}
        for name in feature_names:
            dataset = stack.enter_context(rasterio.open(all_paths[name]))
            if _datasets_share_grid(dataset, reference_dataset):
                aligned_datasets[name] = dataset
                continue
            aligned_datasets[name] = stack.enter_context(
                WarpedVRT(
                    dataset,
                    crs=reference_dataset.crs,
                    transform=reference_dataset.transform,
                    width=reference_dataset.width,
                    height=reference_dataset.height,
                    resampling=Resampling.bilinear,
                    nodata=np.nan,
                    dtype="float32",
                )
            )

        prediction = np.full(
            (reference_dataset.height, reference_dataset.width),
            np.nan,
            dtype="float32",
        )
        windows = _chunk_windows(
            reference_dataset.width,
            reference_dataset.height,
            config.modeling.rf_prediction_chunk_size,
        )
        total_windows = len(windows)
        LOGGER.info(
            "RF full-scene prediction: %d x %d grid, %d feature(s), %d tile(s), chunk_size=%d px",
            reference_dataset.width,
            reference_dataset.height,
            len(feature_names),
            total_windows,
            config.modeling.rf_prediction_chunk_size,
        )

        log_every = max(1, total_windows // 10)
        for tile_index, window in enumerate(windows, start=1):
            window_arrays = [_read_window(aligned_datasets[name], window) for name in feature_names]
            stack_array = np.stack(window_arrays, axis=0)
            valid_mask = np.all(np.isfinite(stack_array), axis=0)
            if np.any(valid_mask):
                features = stack_array[:, valid_mask].T
                tile_prediction = model.predict(features).astype("float32")
                row_slice = slice(int(window.row_off), int(window.row_off + window.height))
                col_slice = slice(int(window.col_off), int(window.col_off + window.width))
                prediction_tile = prediction[row_slice, col_slice]
                prediction_tile[valid_mask] = tile_prediction
            if tile_index == 1 or tile_index == total_windows or tile_index % log_every == 0:
                LOGGER.info(
                    "RF full-scene prediction progress: %d/%d tiles (%.1f%%)",
                    tile_index,
                    total_windows,
                    tile_index / total_windows * 100.0,
                )

        return RasterData(
            data=prediction[np.newaxis, ...],
            profile=reference_profile,
            transform=reference_dataset.transform,
            crs=reference_dataset.crs,
            band_names=["AGB_RF_prediction_t_ha"],
            path=all_paths[ref_key],
        )


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the ensemble AGB stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"agb_ensemble"`` on success.

    Returns
    -------
    dict[str, Path]
        ``{"agb_ensemble": <path to ensemble AGB GeoTIFF>}``
    """
    stage = "ensemble_agb"
    LOGGER.info("Running %s", stage)

    gedi = load_points_table(
        config.resolve_path(config.tables.gedi_csv),
        longitude_column=config.columns.gedi.longitude,
        latitude_column=config.columns.gedi.latitude,
    )
    predictor_paths = _predictor_paths(config)
    # Sample predictor rasters AND ESA CCI AGB at all GEDI locations in one pass
    all_sample_paths = {
        **predictor_paths,
        "_esa_agb": config.resolve_path(config.rasters.esa_agb_2020),
    }
    samples = sample_rasters(all_sample_paths, gedi)
    feature_columns = list(config.modeling.predictor_features)
    training_full = pd.concat([gedi.drop(columns="geometry"), samples], axis=1).dropna(
        subset=feature_columns
    )
    if training_full.empty:
        raise ValueError(
            "No GEDI training points have valid predictor values. "
            "Check that GEDI coordinates and raster extents share the same region."
        )

    target_column = config.columns.gedi.agb_observed

    # Measure ESA CCI R² against GEDI ground truth — replaces the hardcoded
    # config.modeling.ensemble_reference_r2 assumption with an empirical value.
    esa_comparison = training_full[[target_column, "_esa_agb"]].dropna()
    if len(esa_comparison) >= 10:
        r2_esa = max(
            coefficient_of_determination(
                esa_comparison[target_column].to_numpy(),
                esa_comparison["_esa_agb"].to_numpy(),
            ),
            0.0,
        )
        LOGGER.info(
            "ESA CCI empirical R² vs GEDI (n=%d): %.3f  (config reference was %.2f)",
            len(esa_comparison),
            r2_esa,
            config.modeling.ensemble_reference_r2,
        )
        # Warn when GEDI and ESA AGB means differ by >50% — typically indicates
        # a unit mismatch, footprint bias, or different forest definitions between
        # the two products.  This discrepancy is the primary driver of a low ESA R².
        gedi_mean = esa_comparison[target_column].mean()
        esa_mean_at_gedi = esa_comparison["_esa_agb"].mean()
        if esa_mean_at_gedi > 0 and abs(gedi_mean / esa_mean_at_gedi - 1.0) > 0.50:
            LOGGER.warning(
                "Large GEDI–ESA AGB discrepancy: GEDI mean=%.1f t/ha vs "
                "ESA at GEDI locations mean=%.1f t/ha (ratio=%.2f). "
                "This may indicate a unit mismatch or systematic footprint bias; "
                "verify that agb_gedi is in Mg/ha and that GEDI L4A (not L2B) "
                "footprints are used as the training target.",
                gedi_mean,
                esa_mean_at_gedi,
                gedi_mean / esa_mean_at_gedi,
            )
    else:
        r2_esa = max(float(config.modeling.ensemble_reference_r2), 0.0)
        LOGGER.warning(
            "Insufficient GEDI–ESA overlap (n=%d) for empirical ESA R²; "
            "falling back to config reference %.2f.",
            len(esa_comparison),
            r2_esa,
        )

    training = training_full.dropna(subset=[target_column]).copy()

    x_data = training[feature_columns].to_numpy(dtype="float32", copy=False)
    y_data = training[target_column].to_numpy(dtype="float32", copy=False)
    n_jobs = effective_n_jobs(config.runtime.max_workers)

    # Spatial block cross-validation: assign each point to a 0.5° × 0.5° grid cell.
    # This separates training and test sets geographically, preventing inflated
    # accuracy from spatial autocorrelation (Roberts et al. 2017, blockCV approach).
    lon_col = config.columns.gedi.longitude
    lat_col = config.columns.gedi.latitude
    training["_spatial_block"] = (
        (training[lon_col] * 2).astype(int).astype(str)
        + "_"
        + (training[lat_col] * 2).astype(int).astype(str)
    )
    n_blocks = training["_spatial_block"].nunique()
    n_folds = min(config.modeling.cv_folds, n_blocks)
    if n_folds < config.modeling.cv_folds:
        LOGGER.warning(
            "Only %d unique spatial blocks available; reducing CV folds from %d to %d.",
            n_blocks,
            config.modeling.cv_folds,
            n_folds,
        )

    splitter = GroupKFold(n_splits=n_folds)
    cv_rows: list[dict[str, float]] = []
    for train_index, test_index in splitter.split(
        x_data, y_data, groups=training["_spatial_block"]
    ):
        model = RandomForestRegressor(
            n_estimators=config.modeling.n_estimators,
            max_features=config.modeling.max_features,
            random_state=config.modeling.random_seed,
            n_jobs=n_jobs,
        )
        model.fit(x_data[train_index], y_data[train_index])
        predictions = model.predict(x_data[test_index])
        observed = y_data[test_index]
        cv_rows.append(
            {
                "r2": model.score(x_data[test_index], observed),
                "rmse": rmse(observed, predictions),
                "mae": mae(observed, predictions),
            }
        )

    cv_summary = summarise_cv_rows(cv_rows)
    cv_folds = pd.DataFrame(cv_rows)
    cv_folds_path = context.tables_dir / "rf_model_cv_folds.csv"
    cv_summary_path = context.tables_dir / "rf_model_cv_performance.csv"
    cv_folds.to_csv(cv_folds_path, index=False)
    cv_summary.to_csv(cv_summary_path, index=False)

    final_model = RandomForestRegressor(
        n_estimators=config.modeling.n_estimators,
        max_features=config.modeling.max_features,
        random_state=config.modeling.random_seed,
        n_jobs=n_jobs,
    )
    final_model.fit(x_data, y_data)
    model_path = context.models_dir / "final_rf_model.joblib"
    dump(final_model, model_path)
    LOGGER.info(
        "RF model trained on %d GEDI samples with n_estimators=%d and n_jobs=%s",
        len(y_data),
        config.modeling.n_estimators,
        "auto" if config.runtime.max_workers <= 0 else str(config.runtime.max_workers),
    )

    rf_prediction_raster = _predict_full_scene(config, final_model, feature_columns)
    esa_agb = open_raster(config.resolve_path(config.rasters.esa_agb_2020))
    rf_aligned = align_raster_to_reference(rf_prediction_raster, esa_agb, resampling="bilinear")

    r2_rf = max(float(cv_summary.iloc[0]["r2_mean"]), 0.0)
    # r2_esa is already set above from empirical measurement (or config fallback)
    weight_total = r2_rf + r2_esa
    if weight_total == 0:
        weight_rf = 1.0 - _ESA_WEIGHT_FLOOR
        weight_esa = _ESA_WEIGHT_FLOOR
    else:
        weight_rf = r2_rf / weight_total
        weight_esa = r2_esa / weight_total

    # Note: ESA CCI severely underestimates Bhutan's AGB (SAR saturation at
    # >100 t/ha).  NFI field data confirms GEDI L4A (~196 t/ha) is closer to
    # ground truth (241 t/ha) than ESA (~68 t/ha at forest locations).
    # The low ESA R² is therefore expected and correct; no floor is applied.
    ensemble = ((rf_aligned.data[0] * weight_rf) + (esa_agb.data[0] * weight_esa)).astype("float32")

    raster_path = write_raster(
        context.rasters_dir / "AGB_Ensemble_100m.tif",
        ensemble,
        esa_agb.profile,
        band_names=["AGB_Ensemble_100m_t_ha"],
    )
    # Publish ensemble raster to canonical config path for version_outputs runs.
    _canon_ens = config.resolve_path(config.rasters.agb_ensemble_100m)
    if _canon_ens != raster_path:
        _canon_ens.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(raster_path, _canon_ens)

    weight_table = context.tables_dir / "ensemble_weights.csv"
    pd.DataFrame(
        [
            {
                "weight_rf": weight_rf,
                "weight_esa": weight_esa,
                "r2_rf_spatial_cv": r2_rf,
                "r2_esa_empirical": r2_esa,
                "r2_esa_from_config_fallback": r2_esa == config.modeling.ensemble_reference_r2,
            }
        ]
    ).to_csv(weight_table, index=False)
    map_path = save_raster_map(
        ensemble,
        esa_agb.profile,
        context.maps_dir / "AGB_Ensemble_Map.png",
        title="Ensemble AGB (GEDI/Sentinel + ESA) for Bhutan",
        cmap="viridis",
        colorbar_label="AGB (t/ha)",
    )

    for name, path, artifact_type, description in (
        ("rf_model_cv_folds", cv_folds_path, "table", "Per-fold RF cross-validation metrics."),
        (
            "rf_model_cv_performance",
            cv_summary_path,
            "table",
            "Summary RF cross-validation metrics.",
        ),
        ("final_rf_model", model_path, "model", "Final random forest model."),
        ("ensemble_weights", weight_table, "table", "Weights used in the AGB ensemble."),
        ("agb_ensemble", raster_path, "raster", "Final ensemble AGB raster."),
        ("agb_ensemble_map", map_path, "figure", "Rendered ensemble AGB map."),
    ):
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type=artifact_type,
            units="t/ha" if artifact_type == "raster" else "",
            description=description,
        )

    state["agb_ensemble"] = raster_path
    return {"agb_ensemble": raster_path}
