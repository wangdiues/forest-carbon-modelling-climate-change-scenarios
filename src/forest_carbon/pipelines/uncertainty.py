"""Uncertainty propagation stage — Monte Carlo carbon stock uncertainty.

Algorithm
---------
Monte Carlo simulation (N=1000 iterations by default) propagates uncertainty
from four input sources:

1. AGB — 20% coefficient of variation, truncated Normal (min 0).
2. Carbon fraction (CF) — Uniform(0.45, 0.50).
3. Root-to-shoot ratio (RSR) — Normal(RSR_pixel, RSR_pixel × 0.15), min 0.
4. SOC (when available) — LogNormal parameterised by Q05/mean/Q95 per pixel.

For each iteration:
    BGB_m    = AGB_m × RSR_m
    C_AGB_m  = AGB_m × CF_m
    C_BGB_m  = BGB_m × CF_m
    C_Total_m = C_AGB_m + C_BGB_m (+ SOC_m if SOC available)

Simulation runs in spatial chunks (default chunk size from
``config.modeling.npp_chunk_size``) to avoid memory exhaustion.

Variance decomposition uses the one-factor-at-a-time (OFAT) approach:
four additional experiments each fix three inputs at their per-pixel median
and vary only one, giving first-order sensitivity fractions.

Inputs
------
* ``config.rasters.agb_2020`` — baseline AGB.
* State ``"soc_0_30"`` (preferred) or ``config.soil.ocs_0_30_mean`` — SOC.
* State ``"soc_q05"`` / ``"soc_q95"`` — SOC uncertainty bounds.
* ``config.vectors.forest_type`` — for RSR rasterization.

Outputs
-------
``Carbon_Total_P05_500m.tif``, ``Carbon_Total_P50_500m.tif``,
``Carbon_Total_P95_500m.tif``, ``Carbon_CI_Width_500m.tif``,
``uncertainty_decomposition.csv``, ``uncertainty_summary.csv``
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
from .common import state_or_config_path

LOGGER = logging.getLogger(__name__)

_N_ITERATIONS = 1000
_AGB_CV = 0.20          # coefficient of variation for AGB
_CF_LO = 0.45
_CF_HI = 0.50
_RSR_CV = 0.15


def _rasterize_rsr(config: AppConfig, reference) -> np.ndarray:
    """Rasterize root-to-shoot ratios per pixel from ForestTypeMap."""
    gdf = gpd.read_file(config.resolve_path(config.vectors.forest_type))
    col = config.vectors.forest_type_column
    rsr_map = config.science.root_shoot_ratios
    gdf["_rsr"] = gdf[col].map(rsr_map).fillna(0.0).astype("float32")
    gdf = gdf.to_crs(reference.crs)
    shapes = (
        (geom, val)
        for geom, val in zip(gdf.geometry, gdf["_rsr"], strict=False)
        if geom is not None
    )
    rsr_arr = rasterize(
        shapes=shapes,
        out_shape=(reference.height, reference.width),
        transform=reference.transform,
        fill=0.0,
        dtype="float32",
    )
    return rsr_arr


def _lognormal_params_from_quantiles(q05: float, mean: float, q95: float) -> tuple[float, float]:
    """Return (mu, sigma) for a LogNormal given Q05, mean, Q95.

    Uses the mean-based mu = ln(mean) - sigma²/2 and estimates sigma from
    the Q05/Q95 spread if both are positive, else falls back to sigma=0.3.
    """
    if mean <= 0.0:
        return 0.0, 0.3
    mu = np.log(max(mean, 1e-6))
    # Estimate sigma from Q05 and Q95 via log quantiles
    if q05 > 0.0 and q95 > q05:
        # Q95 - Q05 in log space ≈ 2 × 1.645 × sigma
        sigma = (np.log(q95) - np.log(q05)) / (2.0 * 1.645)
        sigma = float(np.clip(sigma, 0.01, 2.0))
        # Adjust mu so that E[X] = exp(mu + sigma²/2) ≈ mean
        mu = np.log(max(mean, 1e-6)) - 0.5 * sigma ** 2
    else:
        sigma = 0.3
        mu = np.log(max(mean, 1e-6)) - 0.5 * sigma ** 2
    return float(mu), float(sigma)


def _run_mc_chunk(
    agb_chunk: np.ndarray,      # (chunk_size,) float32
    rsr_chunk: np.ndarray,      # (chunk_size,) float32
    soc_chunk: np.ndarray | None,  # (chunk_size,) or None
    soc_q05_chunk: np.ndarray | None,
    soc_q95_chunk: np.ndarray | None,
    n_iter: int,
    rng: np.random.Generator,
) -> dict[str, np.ndarray]:
    """Run Monte Carlo for one spatial chunk.

    Returns dict of 1-D arrays (chunk_size,) for P05/P50/P95/SD and
    variance contributions from each factor.
    """
    n = len(agb_chunk)
    accumulator = np.zeros((n_iter, n), dtype="float32")
    var_agb_acc  = np.zeros((n_iter, n), dtype="float32")
    var_rsr_acc  = np.zeros((n_iter, n), dtype="float32")
    var_cf_acc   = np.zeros((n_iter, n), dtype="float32")
    var_soc_acc  = np.zeros((n_iter, n), dtype="float32")

    # Precompute medians for OFAT
    agb_med  = np.where(np.isfinite(agb_chunk), agb_chunk, 0.0)
    rsr_med  = np.where(np.isfinite(rsr_chunk), rsr_chunk, 0.0)
    cf_med   = 0.5 * (_CF_LO + _CF_HI)

    # SOC lognormal parameters per pixel
    has_soc = soc_chunk is not None
    if has_soc:
        soc_safe  = np.where(np.isfinite(soc_chunk) & (soc_chunk > 0.0), soc_chunk, 1e-6)
        soc_q05_s = np.where(soc_q05_chunk is not None and np.isfinite(soc_q05_chunk), soc_q05_chunk, soc_safe * 0.5)
        soc_q95_s = np.where(soc_q95_chunk is not None and np.isfinite(soc_q95_chunk), soc_q95_chunk, soc_safe * 1.5)
        # Vectorized lognormal params
        soc_ln_mu    = np.log(np.maximum(soc_safe, 1e-9)) - 0.0  # placeholder
        soc_ln_sigma = np.full(n, 0.3, dtype="float64")
        for px in range(n):
            mu_px, sigma_px = _lognormal_params_from_quantiles(
                float(soc_q05_s[px]),
                float(soc_safe[px]),
                float(soc_q95_s[px]),
            )
            soc_ln_mu[px]    = mu_px
            soc_ln_sigma[px] = sigma_px
        soc_med = np.exp(soc_ln_mu + 0.5 * soc_ln_sigma ** 2).astype("float32")
    else:
        soc_med = np.zeros(n, dtype="float32")

    for m in range(n_iter):
        # Sample stochastic inputs
        agb_m = np.maximum(
            0.0,
            rng.normal(agb_med, agb_med * _AGB_CV).astype("float32"),
        )
        cf_m  = float(rng.uniform(_CF_LO, _CF_HI))
        rsr_m = np.maximum(
            0.0,
            rng.normal(rsr_med, np.maximum(rsr_med * _RSR_CV, 1e-9)).astype("float32"),
        )

        bgb_m    = agb_m * rsr_m
        c_agb_m  = agb_m * cf_m
        c_bgb_m  = bgb_m * cf_m

        if has_soc:
            soc_m = np.exp(
                rng.normal(soc_ln_mu, soc_ln_sigma).astype("float32")
            ).astype("float32")
            soc_m = np.maximum(0.0, soc_m)
            c_total_m = c_agb_m + c_bgb_m + soc_m
        else:
            c_total_m = c_agb_m + c_bgb_m

        accumulator[m] = c_total_m

        # OFAT: vary only AGB, fix others at median
        agb_only = np.maximum(
            0.0,
            rng.normal(agb_med, agb_med * _AGB_CV).astype("float32"),
        )
        bgb_only = agb_only * rsr_med
        c_agb_only = (agb_only + bgb_only) * cf_med
        c_agb_only += soc_med if has_soc else 0.0
        var_agb_acc[m] = c_agb_only

        # OFAT: vary only RSR
        rsr_only = np.maximum(
            0.0,
            rng.normal(rsr_med, np.maximum(rsr_med * _RSR_CV, 1e-9)).astype("float32"),
        )
        bgb_rsr_only = agb_med * rsr_only
        c_rsr_only = (agb_med + bgb_rsr_only) * cf_med
        c_rsr_only += soc_med if has_soc else 0.0
        var_rsr_acc[m] = c_rsr_only

        # OFAT: vary only CF
        cf_only_v = float(rng.uniform(_CF_LO, _CF_HI))
        bgb_cf_only = agb_med * rsr_med
        c_cf_only = (agb_med + bgb_cf_only) * cf_only_v
        c_cf_only += soc_med if has_soc else 0.0
        var_cf_acc[m] = c_cf_only

        # OFAT: vary only SOC
        if has_soc:
            soc_only_m = np.exp(
                rng.normal(soc_ln_mu, soc_ln_sigma).astype("float32")
            ).astype("float32")
            soc_only_m = np.maximum(0.0, soc_only_m)
            c_soc_only = (agb_med + agb_med * rsr_med) * cf_med + soc_only_m
            var_soc_acc[m] = c_soc_only

    p05 = np.nanpercentile(accumulator, 5, axis=0).astype("float32")
    p50 = np.nanpercentile(accumulator, 50, axis=0).astype("float32")
    p95 = np.nanpercentile(accumulator, 95, axis=0).astype("float32")
    sd  = np.nanstd(accumulator, axis=0).astype("float32")

    # Restore NaN for pixels where AGB input was nodata: the 0-substitution at
    # line 131 keeps the MC loop numerically stable, but results for those
    # pixels are meaningless and must not be written to the output rasters.
    valid_px = np.isfinite(agb_chunk)
    p05 = np.where(valid_px, p05, np.nan)
    p50 = np.where(valid_px, p50, np.nan)
    p95 = np.where(valid_px, p95, np.nan)
    sd  = np.where(valid_px, sd,  np.nan)

    var_agb = float(np.nanmean(np.nanvar(var_agb_acc, axis=0)))
    var_rsr = float(np.nanmean(np.nanvar(var_rsr_acc, axis=0)))
    var_cf  = float(np.nanmean(np.nanvar(var_cf_acc,  axis=0)))
    var_soc = float(np.nanmean(np.nanvar(var_soc_acc, axis=0))) if has_soc else 0.0

    return {
        "p05": p05, "p50": p50, "p95": p95, "sd": sd,
        "var_agb": var_agb, "var_rsr": var_rsr, "var_cf": var_cf, "var_soc": var_soc,
    }


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the Monte Carlo uncertainty propagation stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"carbon_p05"``, ``"carbon_p50"``,
        ``"carbon_p95"``, and ``"uncertainty_decomp"`` on success.

    Returns
    -------
    dict[str, Path]
        Mapping of the four output raster paths and decomposition CSV.
    """
    stage = "uncertainty"
    LOGGER.info("Running %s", stage)

    n_iter = _N_ITERATIONS
    chunk_size = config.modeling.npp_chunk_size
    rng = np.random.default_rng(config.modeling.random_seed)

    # Reference grid
    agb_ref = open_raster(config.resolve_path(config.rasters.agb_2020))
    agb_2020 = agb_ref.data[0]
    H, W = agb_ref.height, agb_ref.width

    # RSR raster
    ft_path = config.resolve_path(config.vectors.forest_type)
    if ft_path.exists():
        try:
            rsr_arr = _rasterize_rsr(config, agb_ref)
            LOGGER.info("RSR raster generated from forest type map.")
        except Exception as exc:
            LOGGER.warning("RSR rasterization failed (%s); using zero RSR", exc)
            rsr_arr = np.zeros((H, W), dtype="float32")
    else:
        LOGGER.warning("Forest type shapefile not found: %s; using zero RSR", ft_path)
        rsr_arr = np.zeros((H, W), dtype="float32")

    # SOC inputs
    soc_030: np.ndarray | None = None
    soc_q05_arr: np.ndarray | None = None
    soc_q95_arr: np.ndarray | None = None

    soc_path_candidate = state.get("soc_0_30")
    if soc_path_candidate is None:
        ocs_path = config.resolve_path(config.soil.ocs_0_30_mean)
        if ocs_path.exists():
            soc_path_candidate = ocs_path
        else:
            LOGGER.warning(
                "SOC raster not available in state or at %s — SOC will be excluded from MC",
                ocs_path,
            )

    if soc_path_candidate is not None and Path(soc_path_candidate).exists():
        soc_r = align_raster_to_reference(soc_path_candidate, agb_ref)
        soc_030 = soc_r.data[0]
        LOGGER.info("SOC loaded: mean=%.2f tC/ha", float(np.nanmean(soc_030)))

        q05_path = state.get("soc_q05")
        q95_path = state.get("soc_q95")
        if q05_path is not None and Path(q05_path).exists():
            soc_q05_arr = align_raster_to_reference(q05_path, agb_ref).data[0]
        else:
            q05_cfg = config.resolve_path(config.soil.ocs_0_30_q05)
            if q05_cfg.exists():
                soc_q05_arr = align_raster_to_reference(q05_cfg, agb_ref).data[0]
        if q95_path is not None and Path(q95_path).exists():
            soc_q95_arr = align_raster_to_reference(q95_path, agb_ref).data[0]
        else:
            q95_cfg = config.resolve_path(config.soil.ocs_0_30_q95)
            if q95_cfg.exists():
                soc_q95_arr = align_raster_to_reference(q95_cfg, agb_ref).data[0]

    # Flatten all inputs
    agb_flat  = agb_2020.ravel()
    rsr_flat  = rsr_arr.ravel()
    soc_flat  = soc_030.ravel()  if soc_030  is not None else None
    soc_q05_f = soc_q05_arr.ravel() if soc_q05_arr is not None else None
    soc_q95_f = soc_q95_arr.ravel() if soc_q95_arr is not None else None

    n_total = H * W
    p05_flat = np.full(n_total, np.nan, dtype="float32")
    p50_flat = np.full(n_total, np.nan, dtype="float32")
    p95_flat = np.full(n_total, np.nan, dtype="float32")
    sd_flat  = np.full(n_total, np.nan, dtype="float32")

    var_agb_total = 0.0
    var_rsr_total = 0.0
    var_cf_total  = 0.0
    var_soc_total = 0.0
    n_chunks_done = 0

    LOGGER.info(
        "Monte Carlo: N=%d iterations, chunk_size=%d, n_pixels=%d, SOC=%s",
        n_iter, chunk_size, n_total, "included" if soc_030 is not None else "excluded",
    )

    for chunk_start in range(0, n_total, chunk_size):
        chunk_end = min(chunk_start + chunk_size, n_total)
        idx = slice(chunk_start, chunk_end)

        agb_c  = agb_flat[idx]
        rsr_c  = rsr_flat[idx]
        soc_c  = soc_flat[idx]  if soc_flat  is not None else None
        q05_c  = soc_q05_f[idx] if soc_q05_f is not None else None
        q95_c  = soc_q95_f[idx] if soc_q95_f is not None else None

        # Only process pixels that have valid AGB
        valid = np.isfinite(agb_c)
        if not valid.any():
            continue

        results = _run_mc_chunk(
            agb_c, rsr_c, soc_c, q05_c, q95_c, n_iter, rng,
        )

        p05_flat[chunk_start:chunk_end] = results["p05"]
        p50_flat[chunk_start:chunk_end] = results["p50"]
        p95_flat[chunk_start:chunk_end] = results["p95"]
        sd_flat[chunk_start:chunk_end]  = results["sd"]

        var_agb_total += results["var_agb"]
        var_rsr_total += results["var_rsr"]
        var_cf_total  += results["var_cf"]
        var_soc_total += results["var_soc"]
        n_chunks_done += 1

    LOGGER.info("Monte Carlo complete (%d chunks processed)", n_chunks_done)

    # Reshape outputs
    p05_arr = p05_flat.reshape(H, W)
    p50_arr = p50_flat.reshape(H, W)
    p95_arr = p95_flat.reshape(H, W)
    sd_arr  = sd_flat.reshape(H, W)
    ci_width = (p95_arr - p05_arr).astype("float32")

    # ------------------------------------------------------------------
    # Write rasters
    # ------------------------------------------------------------------
    p05_path = write_raster(
        context.rasters_dir / "Carbon_Total_P05_500m.tif",
        p05_arr,
        agb_ref.profile,
        band_names=["Carbon_Total_P05_tC_ha"],
    )
    p50_path = write_raster(
        context.rasters_dir / "Carbon_Total_P50_500m.tif",
        p50_arr,
        agb_ref.profile,
        band_names=["Carbon_Total_P50_tC_ha"],
    )
    p95_path = write_raster(
        context.rasters_dir / "Carbon_Total_P95_500m.tif",
        p95_arr,
        agb_ref.profile,
        band_names=["Carbon_Total_P95_tC_ha"],
    )
    ci_path = write_raster(
        context.rasters_dir / "Carbon_CI_Width_500m.tif",
        ci_width,
        agb_ref.profile,
        band_names=["Carbon_CI_Width_tC_ha"],
    )

    # ------------------------------------------------------------------
    # Variance decomposition
    # ------------------------------------------------------------------
    var_total = var_agb_total + var_rsr_total + var_cf_total + var_soc_total
    if var_total > 0.0:
        frac_agb = var_agb_total / var_total
        frac_rsr = var_rsr_total / var_total
        frac_cf  = var_cf_total  / var_total
        frac_soc = var_soc_total / var_total
    else:
        frac_agb = frac_rsr = frac_cf = frac_soc = 0.25

    decomp_rows = [
        {"factor": "AGB",            "variance_fraction": round(frac_agb, 4)},
        {"factor": "RSR",            "variance_fraction": round(frac_rsr, 4)},
        {"factor": "carbon_fraction","variance_fraction": round(frac_cf,  4)},
        {"factor": "SOC",            "variance_fraction": round(frac_soc, 4)},
    ]
    decomp_path = context.tables_dir / "uncertainty_decomposition.csv"
    pd.DataFrame(decomp_rows).to_csv(decomp_path, index=False)

    LOGGER.info(
        "Variance decomposition: AGB=%.1f%%, RSR=%.1f%%, CF=%.1f%%, SOC=%.1f%%",
        frac_agb * 100, frac_rsr * 100, frac_cf * 100, frac_soc * 100,
    )

    # ------------------------------------------------------------------
    # Summary CSV (national means)
    # ------------------------------------------------------------------
    summary_rows = [{
        "metric": "P05",  "mean_tCha": float(np.nanmean(p05_arr)),
    }, {
        "metric": "P50",  "mean_tCha": float(np.nanmean(p50_arr)),
    }, {
        "metric": "P95",  "mean_tCha": float(np.nanmean(p95_arr)),
    }, {
        "metric": "CI_width", "mean_tCha": float(np.nanmean(ci_width)),
    }]
    summary_path = context.tables_dir / "uncertainty_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)

    LOGGER.info(
        "Carbon uncertainty: P05=%.1f  P50=%.1f  P95=%.1f  CI_width=%.1f (tC/ha, national mean)",
        float(np.nanmean(p05_arr)),
        float(np.nanmean(p50_arr)),
        float(np.nanmean(p95_arr)),
        float(np.nanmean(ci_width)),
    )

    # Maps
    map_p50_path = save_raster_map(
        p50_arr, agb_ref.profile,
        context.maps_dir / "Carbon_Total_P50_Map.png",
        title="Total Carbon Stock P50 (Bhutan)",
        cmap="YlGn",
        colorbar_label="Carbon (tC/ha)",
    )
    map_ci_path = save_raster_map(
        ci_width, agb_ref.profile,
        context.maps_dir / "Carbon_CI_Width_Map.png",
        title="Carbon Stock CI Width (P95-P05) — Bhutan",
        cmap="OrRd",
        colorbar_label="CI Width (tC/ha)",
    )

    # Register artifacts
    for name, path, desc in [
        ("carbon_p05",     p05_path, "5th-percentile total carbon stock"),
        ("carbon_p50",     p50_path, "Median total carbon stock"),
        ("carbon_p95",     p95_path, "95th-percentile total carbon stock"),
        ("carbon_ci_width",ci_path,  "Confidence interval width (P95-P05)"),
    ]:
        context.register_artifact(
            name=name, path=path, stage=stage,
            artifact_type="raster", units="tC/ha", description=desc,
        )
    context.register_artifact(
        name="uncertainty_decomp",
        path=decomp_path,
        stage=stage,
        artifact_type="table",
        description="First-order variance decomposition by input factor.",
    )
    context.register_artifact(
        name="uncertainty_summary",
        path=summary_path,
        stage=stage,
        artifact_type="table",
        description="National mean carbon stock uncertainty summary.",
    )
    context.register_artifact(
        name="carbon_p50_map",
        path=map_p50_path,
        stage=stage,
        artifact_type="figure",
        description="Map of median total carbon stock.",
    )
    context.register_artifact(
        name="carbon_ci_width_map",
        path=map_ci_path,
        stage=stage,
        artifact_type="figure",
        description="Map of carbon stock CI width.",
    )

    state.update({
        "carbon_p50":       p50_path,
        "carbon_p05":       p05_path,
        "carbon_p95":       p95_path,
        "uncertainty_decomp": decomp_path,
    })
    return {
        "carbon_p50":       p50_path,
        "carbon_p05":       p05_path,
        "carbon_p95":       p95_path,
        "uncertainty_decomp": decomp_path,
    }
