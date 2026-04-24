"""AGB projection stage — project aboveground biomass from 2020 to 2024.

Algorithm
---------
The stage fits a no-intercept ordinary linear regression between the
2014→2020 EVI change (ΔEVI) and the 2014→2020 AGB change (ΔAGB) across all
pixels with valid observations:

    ΔAGB = α · ΔEVI

The fitted sensitivity coefficient *α* is then applied to the 2020→2024 EVI
linear trend (``evi_slope``) to extrapolate AGB:

    AGB_2024 = AGB_2020 + evi_slope · (2024 − 2020) · α

Negative projected values are clipped to zero.  All inputs are reprojected to
the AGB 2020 reference grid before use.

Inputs
------
* ``config.rasters.agb_2014`` / ``agb_2020`` — ESA CCI AGB 500 m rasters.
* ``config.rasters.evi_2014`` / ``evi_2020`` / ``evi_slope`` — MODIS EVI
  mean composites and their 2014–2020 annual slope.

Outputs
-------
``AGB_2024_projected_500m.tif`` — projected AGB (t/ha, 500 m resolution).
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from ..config import AppConfig
from ..metrics import summarise_predictions
from ..plots import save_raster_map
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the AGB projection stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state dictionary; updated with ``"agb_2024_projected"``
        on success.

    Returns
    -------
    dict[str, Path]
        ``{"agb_2024_projected": <path to output GeoTIFF>}``
    """
    stage = "agb_projection"
    LOGGER.info("Running %s", stage)

    agb_2020 = open_raster(config.resolve_path(config.rasters.agb_2020))
    agb_2014 = align_raster_to_reference(config.resolve_path(config.rasters.agb_2014), agb_2020)
    evi_2014 = align_raster_to_reference(config.resolve_path(config.rasters.evi_2014), agb_2020)
    evi_2020 = align_raster_to_reference(config.resolve_path(config.rasters.evi_2020), agb_2020)
    evi_slope = align_raster_to_reference(config.resolve_path(config.rasters.evi_slope), agb_2020)

    agb_diff = agb_2020.data[0] - agb_2014.data[0]
    evi_diff = evi_2020.data[0] - evi_2014.data[0]
    # Restrict regression to pixels where both AGB epochs are positive and finite.
    # Including pixels where AGB_2014=0 but AGB_2020>0 (coverage differences
    # between products) introduces spurious large ΔAGB values uncorrelated with
    # ΔEVI and leads to a negative/near-zero alpha coefficient.
    agb_2014_vals = agb_2014.data[0]
    agb_2020_vals = agb_2020.data[0]
    valid_mask = (
        np.isfinite(agb_diff) & np.isfinite(evi_diff) & (agb_2014_vals > 0) & (agb_2020_vals > 0)
    )
    n_dropped = int(np.sum(np.isfinite(agb_diff) & np.isfinite(evi_diff)) - np.sum(valid_mask))
    if n_dropped > 0:
        LOGGER.info(
            "AGB projection: excluded %d pixel(s) where AGB_2014=0 or AGB_2020=0 "
            "to avoid spurious regression from coverage differences between products.",
            n_dropped,
        )
    if not np.any(valid_mask):
        raise ValueError("No overlapping valid pixels found for AGB projection.")

    x_values = evi_diff[valid_mask].reshape(-1, 1)
    y_values = agb_diff[valid_mask]
    model = LinearRegression(fit_intercept=False)
    model.fit(x_values, y_values)
    alpha = float(model.coef_[0])
    fitted = model.predict(x_values)
    summary = summarise_predictions(y_values, fitted)

    # Naive baseline: predict zero change (AGB_2024 = AGB_2020)
    naive_fitted = np.zeros_like(y_values)
    naive_summary = summarise_predictions(y_values, naive_fitted)
    LOGGER.info(
        "Model comparison — EVI regression: R²=%.3f RMSE=%.2f t/ha | "
        "naive (no-change): R²=%.3f RMSE=%.2f t/ha",
        summary["r2"],
        summary["rmse"],
        naive_summary["r2"],
        naive_summary["rmse"],
    )

    # Bootstrap 95% CI for the alpha coefficient (500 resamples)
    rng = np.random.default_rng(config.modeling.random_seed)
    boot_alphas = []
    for _ in range(500):
        idx = rng.integers(0, len(x_values), size=len(x_values))
        boot_model = LinearRegression(fit_intercept=False)
        boot_model.fit(x_values[idx], y_values[idx])
        boot_alphas.append(float(boot_model.coef_[0]))
    alpha_ci_low = float(np.percentile(boot_alphas, 2.5))
    alpha_ci_high = float(np.percentile(boot_alphas, 97.5))
    LOGGER.info(
        "Alpha coefficient: %.4f (95%% bootstrap CI: %.4f – %.4f)",
        alpha,
        alpha_ci_low,
        alpha_ci_high,
    )
    if alpha_ci_low <= 0 <= alpha_ci_high:
        LOGGER.warning(
            "Alpha 95%% CI [%.3f, %.3f] spans zero — EVI-AGB sensitivity is "
            "not statistically significant at this site.  Projections should be "
            "interpreted with caution; consider using a no-change baseline instead.",
            alpha_ci_low,
            alpha_ci_high,
        )

    year_delta = config.science.target_year - config.science.projection_base_year
    projected_agb = agb_2020.data[0] + (evi_slope.data[0] * year_delta * alpha)
    projected_agb_ci_low = agb_2020.data[0] + (evi_slope.data[0] * year_delta * alpha_ci_low)
    projected_agb_ci_high = agb_2020.data[0] + (evi_slope.data[0] * year_delta * alpha_ci_high)

    # Clip to biologically plausible bounds: 0 to 800 t/ha (dense tropical montane max).
    n_clipped_low = int(np.sum(np.isfinite(projected_agb) & (projected_agb < 0)))
    n_clipped_high = int(np.sum(np.isfinite(projected_agb) & (projected_agb > 800)))
    if n_clipped_low:
        LOGGER.warning(
            "AGB projection: %d pixel(s) clipped from negative to 0 t/ha.", n_clipped_low
        )
    if n_clipped_high:
        LOGGER.warning(
            "AGB projection: %d pixel(s) clipped from >800 to 800 t/ha "
            "(EVI-AGB relationship saturates at high biomass).",
            n_clipped_high,
        )
    projected_agb = np.clip(projected_agb, 0, 800).astype("float32")
    projected_agb_ci_low = np.clip(projected_agb_ci_low, 0, 800).astype("float32")
    projected_agb_ci_high = np.clip(projected_agb_ci_high, 0, 800).astype("float32")

    raster_path = write_raster(
        context.rasters_dir / "AGB_2024_projected_500m.tif",
        projected_agb,
        agb_2020.profile,
        band_names=["AGB_2024_projected_t_ha"],
    )
    # Publish to the canonical config path so checks.py and downstream stages
    # can locate the file regardless of whether version_outputs is enabled.
    _canon_agb = config.resolve_path(config.rasters.agb_2024_projected)
    if _canon_agb != raster_path:
        _canon_agb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(raster_path, _canon_agb)

    ci_low_path = write_raster(
        context.rasters_dir / "AGB_2024_CI_low_500m.tif",
        projected_agb_ci_low,
        agb_2020.profile,
        band_names=["AGB_2024_CI_low_t_ha"],
    )
    ci_high_path = write_raster(
        context.rasters_dir / "AGB_2024_CI_high_500m.tif",
        projected_agb_ci_high,
        agb_2020.profile,
        band_names=["AGB_2024_CI_high_t_ha"],
    )
    table_path = context.tables_dir / "alpha_coefficient.csv"
    pd.DataFrame(
        [
            {
                **summary,
                "alpha": alpha,
                "alpha_ci_low_95": alpha_ci_low,
                "alpha_ci_high_95": alpha_ci_high,
                "naive_r2": naive_summary["r2"],
                "naive_rmse": naive_summary["rmse"],
                "n_pixels_clipped_to_zero": n_clipped_low,
                "n_pixels_clipped_to_800": n_clipped_high,
            }
        ]
    ).to_csv(table_path, index=False)

    model_summary_path = context.tables_dir / "agb_evi_regression_summary.txt"
    model_summary_path.write_text(
        "\n".join(
            [
                "AGB Projection Regression Summary",
                f"alpha={alpha}",
                f"n={int(summary['n'])}",
                f"r2={summary['r2']}",
                f"corr_r2={summary['corr_r2']}",
                f"rmse={summary['rmse']}",
                f"mae={summary['mae']}",
                f"mbe={summary['mbe']}",
            ]
        ),
        encoding="utf-8",
    )

    map_path = save_raster_map(
        projected_agb,
        agb_2020.profile,
        context.maps_dir / "AGB_2024_Projected_Map.png",
        title="Projected Aboveground Biomass (AGB) for 2024 in Bhutan",
        cmap="viridis",
        colorbar_label="AGB (t/ha)",
    )

    context.register_artifact(
        name="agb_2024_projected",
        path=raster_path,
        stage=stage,
        artifact_type="raster",
        units="t/ha",
        description="Projected 2024 aboveground biomass raster.",
    )
    context.register_artifact(
        name="agb_2024_ci_low",
        path=ci_low_path,
        stage=stage,
        artifact_type="raster",
        units="t/ha",
        description="95% bootstrap CI lower bound for projected 2024 AGB.",
    )
    context.register_artifact(
        name="agb_2024_ci_high",
        path=ci_high_path,
        stage=stage,
        artifact_type="raster",
        units="t/ha",
        description="95% bootstrap CI upper bound for projected 2024 AGB.",
    )
    context.register_artifact(
        name="alpha_coefficient_csv",
        path=table_path,
        stage=stage,
        artifact_type="table",
        description="Alpha coefficient and regression metrics.",
    )
    context.register_artifact(
        name="agb_projection_summary_txt",
        path=model_summary_path,
        stage=stage,
        artifact_type="text",
        description="Human-readable regression summary for the AGB projection model.",
    )
    context.register_artifact(
        name="agb_2024_projected_map",
        path=map_path,
        stage=stage,
        artifact_type="figure",
        description="Rendered AGB 2024 map.",
    )

    state["agb_2024_projected"] = raster_path
    return {"agb_2024_projected": raster_path}
