"""NPP trend analysis stage — pixel-wise productivity trends via Theil-Sen + Mann-Kendall.

Algorithm
---------
Net Primary Productivity (NPP) trends are estimated independently for every
pixel across the 11-year MODIS NPP time series (2014–2024) using two
complementary methods:

1. **Theil-Sen slope estimator** — a robust, non-parametric regression method
   that computes the median of all pairwise slopes between observations.  It is
   resistant to outlier years caused by cloud contamination or fire disturbance,
   making it preferable to ordinary least squares for sparse time series.

2. **Mann-Kendall significance test** — a non-parametric test for monotonic
   trends.  Pixels with p < ``config.modeling.npp_significance_level`` (default
   0.05) are classified as having a statistically significant trend.

Processing is chunked (``config.modeling.npp_chunk_size`` pixels per iteration)
to avoid loading the full raster stack into memory simultaneously.

Minimum observations: pixels with fewer than ``config.modeling.npp_min_observations``
valid (non-NaN) years receive NaN in all output bands.

Inputs
------
* ``config.rasters.npp_dir`` / ``npp_pattern`` — directory of annual MODIS
  MOD17A3HGF NPP GeoTIFFs (one per year, 2014–2024).

Outputs
-------
* Theil-Sen slope raster (gC/m²/yr²)
* Mann-Kendall p-value raster
* Significant-trends-only raster (masked to p < 0.05)
* Three-band trend stack (slope / intercept / p-value)
* National average NPP time-series CSV + line plot
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import kendalltau, theilslopes

from ..config import AppConfig
from ..plots import save_line_plot, save_raster_map
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext, effective_n_jobs

LOGGER = logging.getLogger(__name__)


def _process_chunk(pixel_rows: np.ndarray, years: np.ndarray, min_observations: int) -> np.ndarray:
    """Compute trend metrics for a block of pixels; returns shape (n_pixels, 3)."""
    return np.asarray(
        [_trend_metrics(years, pv, min_observations) for pv in pixel_rows],
        dtype="float32",
    )


def _trend_metrics(
    years: np.ndarray, values: np.ndarray, min_observations: int
) -> tuple[float, float, float]:
    """Compute Theil-Sen slope, intercept, and Mann-Kendall p-value for one pixel.

    Returns ``(nan, nan, nan)`` when fewer than *min_observations* finite values
    are present in *values*.
    """
    mask = np.isfinite(values)
    if int(mask.sum()) < min_observations:
        return np.nan, np.nan, np.nan
    clean_years = years[mask]
    clean_values = values[mask]
    slope, intercept, _, _ = theilslopes(clean_values, clean_years)
    tau = kendalltau(clean_years, clean_values)
    return float(slope), float(intercept), float(tau.pvalue)


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the NPP trend analysis stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"npp_theil_sen_slope"`` on success.

    Returns
    -------
    dict[str, Path]
        ``{"npp_theil_sen_slope": <path to slope GeoTIFF>}``
    """
    stage = "npp_trends"
    LOGGER.info("Running %s", stage)

    npp_years = tuple(range(config.science.npp_start_year, config.science.npp_end_year + 1))
    yr_range = f"{config.science.npp_start_year}-{config.science.npp_end_year}"

    expected_paths = config.expected_npp_paths()
    reference = open_raster(expected_paths[0])
    stack = np.stack(
        [
            (reference if index == 0 else align_raster_to_reference(path, reference)).data[0]
            for index, path in enumerate(expected_paths)
        ],
        axis=0,
    )

    flat_stack = stack.reshape(len(npp_years), -1).T
    years = np.asarray(npp_years, dtype="float64")

    chunk_size = config.modeling.npp_chunk_size
    n_pixels = flat_stack.shape[0]
    chunks = [
        flat_stack[start : min(start + chunk_size, n_pixels)]
        for start in range(0, n_pixels, chunk_size)
    ]
    # Use thread-based parallelism (scipy releases the GIL for theilslopes).
    # max_workers <= 0 means "auto", i.e. use all available cores.
    n_jobs = effective_n_jobs(config.runtime.max_workers)
    results_list: list[np.ndarray] = Parallel(n_jobs=n_jobs, prefer="threads")(
        delayed(_process_chunk)(chunk, years, config.modeling.npp_min_observations)
        for chunk in chunks
    )
    combined = np.vstack(results_list)
    slope = combined[:, 0]
    intercept = combined[:, 1]
    p_value = combined[:, 2]

    slope_grid = slope.reshape(reference.height, reference.width)
    intercept_grid = intercept.reshape(reference.height, reference.width)
    p_value_grid = p_value.reshape(reference.height, reference.width)
    significant_grid = np.where(
        p_value_grid < config.modeling.npp_significance_level,
        slope_grid,
        np.nan,
    ).astype("float32")

    trend_dir = context.rasters_dir / "NPP_trends"
    trend_dir.mkdir(parents=True, exist_ok=True)
    slope_path = write_raster(
        trend_dir / f"NPP_Theil_Sen_Slope_{yr_range}.tif",
        slope_grid,
        reference.profile,
        band_names=["NPP_Theil_Sen_Slope_gC_m2_yr2"],
    )
    p_value_path = write_raster(
        trend_dir / f"NPP_Mann_Kendall_P_Value_{yr_range}.tif",
        p_value_grid,
        reference.profile,
        band_names=["NPP_Mann_Kendall_P_Value"],
    )
    significant_path = write_raster(
        trend_dir / f"NPP_Significant_Trend_p005_{yr_range}.tif",
        significant_grid,
        reference.profile,
        band_names=["NPP_Significant_Trend_gC_m2_yr2"],
    )
    trend_stack_path = write_raster(
        trend_dir / f"NPP_Trend_Stack_{yr_range}.tif",
        np.stack([slope_grid, intercept_grid, p_value_grid], axis=0),
        reference.profile,
        band_names=["Theil_Sen_Slope", "Intercept", "P_Value"],
    )

    slope_map = save_raster_map(
        slope_grid,
        reference.profile,
        context.maps_dir / "NPP_Trend_Slope_Map.png",
        title=f"NPP Trend (Theil-Sen Slope) {yr_range}",
        cmap="BrBG",
        colorbar_label="NPP trend (gC/m2/yr2)",
        midpoint=0.0,
    )
    significant_map = save_raster_map(
        significant_grid,
        reference.profile,
        context.maps_dir / "NPP_Significant_Trend_Map.png",
        title=f"Significant NPP Trends (p < 0.05) {yr_range}",
        cmap="BrBG",
        colorbar_label="Significant NPP trend (gC/m2/yr2)",
        midpoint=0.0,
    )

    national_average = pd.DataFrame(
        {
            "year": list(npp_years),
            "mean_npp": [float(np.nanmean(stack[index])) for index in range(stack.shape[0])],
        }
    )
    national_average_path = context.tables_dir / "national_average_npp.csv"
    national_average.to_csv(national_average_path, index=False)
    line_plot = save_line_plot(
        national_average,
        x_column="year",
        y_column="mean_npp",
        output_path=context.figures_dir / "National_Average_NPP_Trend.png",
        title="Average Annual NPP Across Bhutan (2014-2024)",
        x_label="Year",
        y_label="Mean NPP (g C / m2 / year)",
    )

    for name, path, artifact_type, description in (
        ("npp_theil_sen_slope", slope_path, "raster", "Theil-Sen slope raster for NPP."),
        (
            "npp_mann_kendall_p_value",
            p_value_path,
            "raster",
            "Mann-Kendall p-value raster for NPP.",
        ),
        (
            "npp_significant_trend",
            significant_path,
            "raster",
            "Significant NPP trend raster using the configured p-value threshold.",
        ),
        (
            "npp_trend_stack",
            trend_stack_path,
            "raster",
            "Combined slope/intercept/p-value raster stack.",
        ),
        ("npp_trend_slope_map", slope_map, "figure", "Rendered NPP slope map."),
        (
            "npp_significant_trend_map",
            significant_map,
            "figure",
            "Rendered significant NPP trend map.",
        ),
        ("national_average_npp", national_average_path, "table", "National average NPP summary."),
        ("national_average_npp_plot", line_plot, "figure", "National average NPP trend plot."),
    ):
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type=artifact_type,
            units="gC/m2/yr" if artifact_type == "raster" else "",
            description=description,
        )

    state["npp_theil_sen_slope"] = slope_path
    return {"npp_theil_sen_slope": slope_path}
