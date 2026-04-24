"""Climate projection stage — AGB projections under CMIP6 climate scenarios.

Algorithm
---------
Step 1 — Training:
A GradientBoostingRegressor is trained on historical bioclimatic variables
(CMIP6 bio01–bio19) as features and AGB 2020 as the target, using forest
pixels (AGB > 0 and all features finite).

After training, spatial block cross-validation (5×5 block grid, GroupKFold)
is performed to produce publication-quality out-of-sample R² and RMSE metrics.
The final model is retrained on all data (standard practice).

Step 2 — Projection:
For each SSP × period combination, predictions are made for every available
GCM using Welford's online algorithm so only O(H×W) memory is needed regardless
of the number of GCMs (no large n_gcms×H×W stack is ever allocated).

A Multivariate Environmental Similarity Surface (MESS) is computed per
SSP/period to flag pixels where future climate falls outside the historical
training envelope.

Step 3 — Summary:
National mean statistics (including CV R², RMSE, and % novel climate) are
tabulated and saved as a CSV.

Inputs
------
* ``config.cmip.cmip6_dir`` — root directory of CMIP6 bioclim rasters.
* ``config.cmip.historical_subdir`` — path suffix for the historical period.
* ``config.rasters.agb_2020`` — AGB target raster (reference grid).

Outputs
-------
Per SSP/period: ``AGB_proj_{ssp}_{period}yr_mean.tif``,
``AGB_proj_{ssp}_{period}yr_sd.tif``, ``AGB_change_{ssp}_{period}yr.tif``,
``MESS_{ssp}_{period}.tif``
``projection_summary.csv``, ``climate_cv_summary.csv``
"""

from __future__ import annotations

import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold

from ..config import AppConfig
from ..plots import save_raster_map
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)

_MIN_FOREST_PIXELS = 100
_PERIOD_HORIZON: dict[str, int] = {
    "2021_2050": 2035,
    "2051_2080": 2065,
    "2071_2100": 2085,
}


def _safe_nanmean(values: np.ndarray) -> float:
    """Return ``nan`` for all-NaN arrays without emitting RuntimeWarning."""
    finite = np.isfinite(values)
    if not finite.any():
        return float("nan")
    return float(np.nanmean(values))


def _canonical_period_label(period: str | int) -> str:
    text = str(period).strip()
    if "_" in text:
        return text
    if "-" in text:
        return text.replace("-", "_")
    if text.isdigit() and len(text) == 8:
        return f"{text[:4]}_{text[4:]}"
    return text


def _discover_gcms(cmip6_dir: Path) -> list[str]:
    """Return subdirectory names of cmip6_dir that are not 'historical'."""
    if not cmip6_dir.exists():
        return []
    return sorted(d.name for d in cmip6_dir.iterdir() if d.is_dir() and d.name != "historical")


def _load_historical_bioclims(
    cmip6_dir: Path,
    historical_subdir: str,
    n_bioclim_vars: int,
    reference,
) -> np.ndarray | None:
    """Load historical bioclimatic variables (bio01–bio{n}) into (n, H, W) array."""
    hist_dir = cmip6_dir / historical_subdir
    bands = []
    for bio_idx in range(1, n_bioclim_vars + 1):
        pattern = f"*bio{bio_idx:02d}*v1_0.tif"
        matches = list(hist_dir.glob(pattern))
        if not matches:
            pattern2 = f"*bio{bio_idx}*v1_0.tif"
            matches = list(hist_dir.glob(pattern2))
        if not matches:
            LOGGER.warning("Historical bio%02d not found in %s", bio_idx, hist_dir)
            return None
        bio_r = align_raster_to_reference(matches[0], reference)
        bands.append(bio_r.data[0])
    return np.stack(bands, axis=0)  # (n_bioclim, H, W)


def _load_bioclims_gcm(
    cmip6_dir: Path,
    gcm: str,
    period: str,
    ssp: str,
    n_bioclim_vars: int,
    reference,
) -> np.ndarray | None:
    """Load bio01–bio{n} for one GCM/SSP/period into a (n, H, W) array.

    Tries two directory layouts:
      1. cmip6_dir / gcm / period / ssp
      2. cmip6_dir / gcm / {period}/{ssp}   (flat subpath join)

    Returns None if any expected file is missing.
    """
    candidate_dirs = [
        cmip6_dir / gcm / period / ssp,
        cmip6_dir / gcm / f"{period}/{ssp}",
    ]
    gcm_dir = next((d for d in candidate_dirs if d.exists()), None)
    if gcm_dir is None:
        return None

    bands = []
    for bio_idx in range(1, n_bioclim_vars + 1):
        pattern = f"*bio{bio_idx:02d}*v1_0.tif"
        matches = list(gcm_dir.glob(pattern))
        if not matches:
            pattern2 = f"*bio{bio_idx}*v1_0.tif"
            matches = list(gcm_dir.glob(pattern2))
        if not matches:
            LOGGER.debug("Missing bio%02d in %s", bio_idx, gcm_dir)
            return None
        bio_r = align_raster_to_reference(matches[0], reference)
        bands.append(bio_r.data[0])
    return np.stack(bands, axis=0)  # (n_bioclim, H, W)


# ---------------------------------------------------------------------------
# Change 1: Spatial block cross-validation
# ---------------------------------------------------------------------------


def _spatial_block_cv(
    X: np.ndarray,
    y: np.ndarray,
    pixel_indices: np.ndarray,
    H: int,
    W: int,
    model_params: dict,
    n_blocks_per_side: int = 5,
) -> tuple[list[dict], float, float]:
    """Spatial block cross-validation using GroupKFold.

    Divides the Bhutan raster extent into an n×n grid of spatial blocks and
    assigns each training pixel to a block based on its (row, col) position.
    GroupKFold is used so spatially proximal pixels are always held out
    together, preventing spatial autocorrelation from inflating CV metrics.

    Parameters
    ----------
    X : (n_train, n_features) training features
    y : (n_train,) training targets
    pixel_indices : (n_train,) flat pixel indices in the (H×W) raster
    H, W : raster dimensions
    model_params : kwargs passed to GradientBoostingRegressor
    n_blocks_per_side : grid size; total blocks = n_blocks_per_side²

    Returns
    -------
    fold_rows : list of per-fold metric dicts
    cv_r2 : overall out-of-sample R²
    cv_rmse : overall out-of-sample RMSE (Mg/ha)
    """
    rows = pixel_indices // W
    cols = pixel_indices % W
    block_row = (rows * n_blocks_per_side // H).clip(0, n_blocks_per_side - 1)
    block_col = (cols * n_blocks_per_side // W).clip(0, n_blocks_per_side - 1)
    groups = (block_row * n_blocks_per_side + block_col).astype(int)

    n_unique = len(np.unique(groups))
    n_splits = min(n_unique, n_blocks_per_side)
    LOGGER.info(
        "  Spatial CV: %d unique blocks, %d folds, %d training pixels",
        n_unique,
        n_splits,
        len(y),
    )

    cv_model = GradientBoostingRegressor(**model_params)
    gkf = GroupKFold(n_splits=n_splits)

    y_oos = np.full(len(y), np.nan, dtype="float64")
    fold_rows: list[dict] = []
    for fold_idx, (tr_idx, te_idx) in enumerate(gkf.split(X, y, groups)):
        cv_model.fit(X[tr_idx], y[tr_idx])
        preds = cv_model.predict(X[te_idx])
        y_oos[te_idx] = preds
        f_r2 = float(r2_score(y[te_idx], preds))
        f_rmse = float(root_mean_squared_error(y[te_idx], preds))
        n_blocks_held = len(np.unique(groups[te_idx]))
        fold_rows.append(
            {
                "fold": fold_idx + 1,
                "n_test_pixels": int(len(te_idx)),
                "n_blocks_held_out": int(n_blocks_held),
                "r2": round(f_r2, 4),
                "rmse_Mgha": round(f_rmse, 3),
            }
        )
        LOGGER.info(
            "    fold %d/%d: R²=%.4f  RMSE=%.2f Mg/ha  (n=%d)",
            fold_idx + 1,
            n_splits,
            f_r2,
            f_rmse,
            len(te_idx),
        )

    valid = np.isfinite(y_oos)
    if valid.any():
        cv_r2 = float(r2_score(y[valid], y_oos[valid]))
        cv_rmse = float(root_mean_squared_error(y[valid], y_oos[valid]))
    else:
        cv_r2 = cv_rmse = float("nan")

    return fold_rows, cv_r2, cv_rmse


# ---------------------------------------------------------------------------
# Change 2: Welford online mean/variance (O(H×W) memory)
# ---------------------------------------------------------------------------


def _welford_update(
    count: np.ndarray,
    mean: np.ndarray,
    m2: np.ndarray,
    x: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Update running count/mean/M2 with a new 2D raster (Welford's algorithm).

    NaN pixels in *x* are skipped — their accumulators are unchanged.
    """
    valid = np.isfinite(x)
    count_new = np.where(valid, count + 1.0, count)
    delta = np.where(valid, x - mean, 0.0)
    mean_new = np.where(valid, mean + delta / np.maximum(count_new, 1.0), mean)
    delta2 = np.where(valid, x - mean_new, 0.0)
    m2_new = np.where(valid, m2 + delta * delta2, m2)
    return count_new, mean_new, m2_new


# ---------------------------------------------------------------------------
# Change 3: MESS (Multivariate Environmental Similarity Surface)
# ---------------------------------------------------------------------------


def _compute_mess(feat_proj: np.ndarray, feat_train: np.ndarray) -> np.ndarray:
    """Range-based MESS similarity for each projection pixel.

    For each bioclim variable *j*, compute how far each future pixel falls
    within or outside the training range [min_j, max_j], normalised by that
    range.  The MESS for a pixel is the minimum similarity across all variables:

    - MESS >= 0: all variables within the historical training envelope
    - MESS <  0: at least one variable outside the envelope (novel climate)

    The magnitude of negative values indicates how far outside the envelope.

    Parameters
    ----------
    feat_proj  : (n_proj_pixels, n_bioclim) — future climate features
    feat_train : (n_train_pixels, n_bioclim) — historical training features

    Returns
    -------
    ndarray of shape (n_proj_pixels,), dtype float32
    """
    min_tr = feat_train.min(axis=0)  # (n_bioclim,)
    max_tr = feat_train.max(axis=0)  # (n_bioclim,)
    rng = np.maximum(max_tr - min_tr, 1e-8)

    # Per-variable signed similarity:
    #   positive → within [min, max]; negative → outside [min, max]
    below = (feat_proj - min_tr) / rng  # positive when x > min
    above = (max_tr - feat_proj) / rng  # positive when x < max
    similarity = np.minimum(below, above)  # both positive ↔ within range

    return np.asarray(similarity.min(axis=1), dtype="float32")  # (n_proj_pixels,)


# ---------------------------------------------------------------------------
# Main stage entry point
# ---------------------------------------------------------------------------


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the climate projection stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state dictionary; updated with
        ``"climate_projection_summary"`` on success.

    Returns
    -------
    dict[str, Path]
        ``{"climate_projection_summary": <path to CSV>}``
    """
    stage = "climate_projection"
    LOGGER.info("Running %s", stage)

    cmip6_dir = config.resolve_path(config.cmip.cmip6_dir)
    n_bioclim = config.cmip.n_bioclim_vars
    ssps = config.cmip.ssps
    periods = [_canonical_period_label(p) for p in config.cmip.gcm_periods]
    cf = config.science.carbon_fraction
    co2_factor = config.science.co2_conversion_factor

    # Reference grid
    agb_ref = open_raster(config.resolve_path(config.rasters.agb_2020))
    agb_2020 = agb_ref.data[0]  # (H, W)
    H, W = agb_ref.height, agb_ref.width

    # ------------------------------------------------------------------
    # Step 1 — Training on historical bioclims
    # ------------------------------------------------------------------
    LOGGER.info(
        "Loading historical bioclim rasters from %s", cmip6_dir / config.cmip.historical_subdir
    )
    hist_bands = _load_historical_bioclims(
        cmip6_dir, config.cmip.historical_subdir, n_bioclim, agb_ref
    )
    if hist_bands is None:
        LOGGER.warning(
            "Could not load historical bioclim rasters from %s — skipping climate projection",
            cmip6_dir / config.cmip.historical_subdir,
        )
        summary_path = context.tables_dir / "projection_summary.csv"
        pd.DataFrame().to_csv(summary_path, index=False)
        state["climate_projection_summary"] = summary_path
        return {"climate_projection_summary": summary_path}

    agb_flat = agb_2020.ravel()
    feat_flat = hist_bands.reshape(n_bioclim, -1).T  # (H*W, n_bioclim)

    forest_mask = np.isfinite(agb_flat) & (agb_flat > 0.0) & np.all(np.isfinite(feat_flat), axis=1)
    n_train = int(np.sum(forest_mask))
    LOGGER.info("Training pixels (AGB>0, all features finite): %d", n_train)
    if n_train < _MIN_FOREST_PIXELS:
        LOGGER.warning(
            "Insufficient training pixels: %d < %d — skipping climate projection",
            n_train,
            _MIN_FOREST_PIXELS,
        )
        summary_path = context.tables_dir / "projection_summary.csv"
        pd.DataFrame().to_csv(summary_path, index=False)
        state["climate_projection_summary"] = summary_path
        return {"climate_projection_summary": summary_path}

    X_train = feat_flat[forest_mask]  # (n_train, n_bioclim)
    y_train = agb_flat[forest_mask]  # (n_train,)
    pixel_indices = np.where(forest_mask)[0]  # flat pixel positions

    model_params = dict(
        n_estimators=200,
        max_depth=5,
        learning_rate=0.05,
        random_state=config.modeling.random_seed,
    )

    # Final model trained on all data
    model = GradientBoostingRegressor(**model_params)
    model.fit(X_train, y_train)
    y_pred_train = model.predict(X_train)
    r2_train = float(r2_score(y_train, y_pred_train))
    rmse_train = float(root_mean_squared_error(y_train, y_pred_train))
    LOGGER.info("Training complete: R²=%.4f  RMSE=%.2f Mg/ha", r2_train, rmse_train)

    # Spatial block CV (5×5 block grid, GroupKFold)
    LOGGER.info("Running spatial block CV (5x5 grid, 5-fold GroupKFold)...")
    fold_rows, cv_r2, cv_rmse = _spatial_block_cv(
        X_train,
        y_train,
        pixel_indices,
        H,
        W,
        model_params,
        n_blocks_per_side=5,
    )
    LOGGER.info(
        "CV complete: R²=%.4f  RMSE=%.2f Mg/ha  (train R²=%.4f, gap=%.4f)",
        cv_r2,
        cv_rmse,
        r2_train,
        r2_train - cv_r2,
    )

    cv_df = pd.DataFrame(fold_rows)
    cv_df["train_r2"] = round(r2_train, 4)
    cv_df["cv_r2_overall"] = round(cv_r2, 4)
    cv_df["cv_rmse_overall_Mgha"] = round(cv_rmse, 3)
    cv_path = context.tables_dir / "climate_cv_summary.csv"
    cv_df.to_csv(cv_path, index=False)
    context.register_artifact(
        name="climate_cv_summary",
        path=cv_path,
        stage=stage,
        artifact_type="table",
        description=(
            "Spatial block CV metrics for the climate-AGB GradientBoostingRegressor. "
            "Fold-level R²/RMSE and overall out-of-sample R²."
        ),
    )

    model_path = context.models_dir / "climate_agb_model.joblib"
    joblib.dump(model, model_path)
    context.register_artifact(
        name="climate_agb_model",
        path=model_path,
        stage=stage,
        artifact_type="model",
        description="GradientBoostingRegressor trained on historical CMIP6 bioclims vs AGB 2020.",
    )

    # ------------------------------------------------------------------
    # Step 2 — Projections (chunked via Welford + MESS per SSP/period)
    # ------------------------------------------------------------------
    gcms = _discover_gcms(cmip6_dir)
    if not gcms:
        LOGGER.warning("No GCM directories found under %s — skipping projections", cmip6_dir)
        summary_path = context.tables_dir / "projection_summary.csv"
        pd.DataFrame().to_csv(summary_path, index=False)
        state["climate_projection_summary"] = summary_path
        return {"climate_projection_summary": summary_path}

    LOGGER.info("Discovered %d GCMs: %s", len(gcms), gcms)

    summary_rows: list[dict] = []

    for ssp in ssps:
        for period in periods:
            horizon_year = _PERIOD_HORIZON.get(period, 0)
            period_label = period.replace("_", "-")
            LOGGER.info("Projecting SSP=%s  period=%s  horizon=%d", ssp, period, horizon_year)

            # Welford accumulators for AGB and MESS (O(H×W) memory)
            agb_n = np.zeros((H, W), dtype="float64")
            agb_m = np.zeros((H, W), dtype="float64")
            agb_m2 = np.zeros((H, W), dtype="float64")
            mess_n = np.zeros((H, W), dtype="float64")
            mess_m = np.zeros((H, W), dtype="float64")
            mess_m2 = np.zeros((H, W), dtype="float64")
            n_gcms_used = 0

            for gcm in gcms:
                bands = _load_bioclims_gcm(cmip6_dir, gcm, period, ssp, n_bioclim, agb_ref)
                if bands is None:
                    LOGGER.debug(
                        "Skipping GCM=%s SSP=%s period=%s (files missing)", gcm, ssp, period
                    )
                    continue

                feat_proj = bands.reshape(n_bioclim, -1).T  # (H*W, n_bioclim)
                valid_proj = np.all(np.isfinite(feat_proj), axis=1)

                # AGB prediction — update running stats, then discard array
                agb_pred_flat = np.full(H * W, np.nan, dtype="float32")
                if valid_proj.any():
                    agb_pred_flat[valid_proj] = model.predict(feat_proj[valid_proj]).astype(
                        "float32"
                    )
                agb_n, agb_m, agb_m2 = _welford_update(
                    agb_n, agb_m, agb_m2, agb_pred_flat.reshape(H, W)
                )
                del agb_pred_flat

                # MESS — update running stats, then discard array
                mess_flat = np.full(H * W, np.nan, dtype="float32")
                if valid_proj.any():
                    mess_flat[valid_proj] = _compute_mess(feat_proj[valid_proj], X_train)
                mess_n, mess_m, mess_m2 = _welford_update(
                    mess_n, mess_m, mess_m2, mess_flat.reshape(H, W)
                )
                del mess_flat

                n_gcms_used += 1

            if n_gcms_used == 0:
                LOGGER.warning("No GCM data available for SSP=%s period=%s — skipping", ssp, period)
                continue
            if n_gcms_used < 3:
                LOGGER.warning(
                    "Only %d GCM(s) for SSP=%s period=%s (recommend >=3 for robust ensemble)",
                    n_gcms_used,
                    ssp,
                    period,
                )

            # Finalise ensemble mean and SD from Welford accumulators
            agb_mean = np.where(agb_n > 0, agb_m, np.nan).astype("float32")
            agb_sd = np.where(
                agb_n > 1,
                np.sqrt(agb_m2 / np.maximum(agb_n - 1.0, 1.0)),
                np.nan,
            ).astype("float32")
            agb_change = np.where(
                np.isfinite(agb_mean) & np.isfinite(agb_2020),
                agb_mean - agb_2020,
                np.nan,
            ).astype("float32")

            # Mean MESS across GCMs
            mess_raster = np.where(mess_n > 0, mess_m, np.nan).astype("float32")
            valid_mess = np.isfinite(mess_raster)
            if valid_mess.any():
                n_novel = int((mess_raster[valid_mess] < 0).sum())
                pct_novel = round(n_novel / int(valid_mess.sum()) * 100.0, 1)
            else:
                pct_novel = float("nan")

            safe_ssp = ssp.replace("_", "").lower()
            safe_period = period_label

            # Write AGB rasters
            mean_path = write_raster(
                context.rasters_dir / f"AGB_proj_{safe_ssp}_{safe_period}yr_mean.tif",
                agb_mean,
                agb_ref.profile,
                band_names=[f"AGB_proj_{safe_ssp}_{safe_period}_Mgha"],
            )
            sd_path = write_raster(
                context.rasters_dir / f"AGB_proj_{safe_ssp}_{safe_period}yr_sd.tif",
                agb_sd,
                agb_ref.profile,
                band_names=[f"AGB_proj_SD_{safe_ssp}_{safe_period}_Mgha"],
            )
            change_path = write_raster(
                context.rasters_dir / f"AGB_change_{safe_ssp}_{safe_period}yr.tif",
                agb_change,
                agb_ref.profile,
                band_names=[f"AGB_change_{safe_ssp}_{safe_period}_Mgha"],
            )

            # Write MESS raster
            mess_path = write_raster(
                context.rasters_dir / f"MESS_{safe_ssp}_{safe_period}.tif",
                mess_raster,
                agb_ref.profile,
                band_names=[f"MESS_{safe_ssp}_{safe_period}"],
            )

            # Summary maps
            map_path = save_raster_map(
                agb_mean,
                agb_ref.profile,
                context.maps_dir / f"AGB_proj_{safe_ssp}_{safe_period}_Map.png",
                title=f"Projected AGB - {ssp.upper()}  {period_label} (horizon {horizon_year})",
                cmap="viridis",
                colorbar_label="AGB (Mg/ha)",
            )
            change_map_path = save_raster_map(
                agb_change,
                agb_ref.profile,
                context.maps_dir / f"AGB_change_{safe_ssp}_{safe_period}_Map.png",
                title=f"AGB Change vs 2020 - {ssp.upper()}  {period_label}",
                cmap="RdBu",
                colorbar_label="ΔAGB (Mg/ha)",
                midpoint=0.0,
            )
            mess_map_path = save_raster_map(
                mess_raster,
                agb_ref.profile,
                context.maps_dir / f"MESS_{safe_ssp}_{safe_period}_Map.png",
                title=f"Novel Climate (MESS) - {ssp.upper()}  {period_label}",
                cmap="RdYlGn",
                colorbar_label="MESS (range-normalised similarity)",
                midpoint=0.0,
            )

            # Register artifacts
            for nm, pth, desc in [
                (
                    f"agb_proj_{safe_ssp}_{safe_period}_mean",
                    mean_path,
                    f"Mean projected AGB for {ssp} {period_label}.",
                ),
                (
                    f"agb_proj_{safe_ssp}_{safe_period}_sd",
                    sd_path,
                    f"GCM-spread SD of projected AGB for {ssp} {period_label}.",
                ),
                (
                    f"agb_change_{safe_ssp}_{safe_period}",
                    change_path,
                    f"AGB change vs 2020 for {ssp} {period_label}.",
                ),
                (
                    f"mess_{safe_ssp}_{safe_period}",
                    mess_path,
                    f"MESS novel climate map for {ssp} {period_label}.",
                ),
            ]:
                context.register_artifact(
                    name=nm,
                    path=pth,
                    stage=stage,
                    artifact_type="raster",
                    units="Mg/ha",
                    description=desc,
                )
            for nm, pth, desc in [
                (
                    f"agb_proj_{safe_ssp}_{safe_period}_map",
                    map_path,
                    f"Map of projected AGB for {ssp} {period_label}.",
                ),
                (
                    f"agb_change_{safe_ssp}_{safe_period}_map",
                    change_map_path,
                    f"Map of AGB change for {ssp} {period_label}.",
                ),
                (
                    f"mess_{safe_ssp}_{safe_period}_map",
                    mess_map_path,
                    f"MESS novel climate map for {ssp} {period_label}.",
                ),
            ]:
                context.register_artifact(
                    name=nm,
                    path=pth,
                    stage=stage,
                    artifact_type="figure",
                    description=desc,
                )

            mean_agb = _safe_nanmean(agb_mean)
            sd_agb = _safe_nanmean(agb_sd)
            mean_change = _safe_nanmean(agb_change)
            mean_C = mean_agb * cf
            mean_CO2 = mean_C * co2_factor

            summary_rows.append(
                {
                    "ssp": ssp,
                    "period": period_label,
                    "horizon_year": horizon_year,
                    "n_gcms": n_gcms_used,
                    "train_r2": round(r2_train, 4),
                    "cv_r2": round(cv_r2, 4),
                    "cv_rmse_Mgha": round(cv_rmse, 3),
                    "mean_agb_Mgha": round(mean_agb, 3),
                    "sd_agb_Mgha": round(sd_agb, 3),
                    "mean_agb_change_Mgha": round(mean_change, 3),
                    "mean_C_tCha": round(mean_C, 3),
                    "mean_CO2_tCO2ha": round(mean_CO2, 3),
                    "pct_novel_climate": pct_novel if np.isfinite(float(pct_novel)) else None,
                }
            )

            LOGGER.info(
                "  SSP=%s period=%s: mean_AGB=%.1f Mg/ha (ΔAGB=%.1f Mg/ha, "
                "n_gcms=%d, novel=%.1f%%)",
                ssp,
                period_label,
                mean_agb,
                mean_change,
                n_gcms_used,
                pct_novel if np.isfinite(float(pct_novel)) else 0.0,
            )

    # ------------------------------------------------------------------
    # Step 3 — Summary CSV
    # ------------------------------------------------------------------
    summary_path = context.tables_dir / "projection_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)
    context.register_artifact(
        name="climate_projection_summary",
        path=summary_path,
        stage=stage,
        artifact_type="table",
        description=(
            "National mean AGB projections, carbon stock, CV metrics, and "
            "novel-climate fraction by SSP and period."
        ),
    )

    LOGGER.info(
        "Climate projection complete. %d SSP×period combinations processed.",
        len(summary_rows),
    )

    state["climate_projection_summary"] = summary_path
    return {"climate_projection_summary": summary_path}
