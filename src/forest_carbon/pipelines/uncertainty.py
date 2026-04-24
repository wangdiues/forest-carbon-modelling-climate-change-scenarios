"""Uncertainty propagation stage — Monte Carlo carbon stock uncertainty.

Algorithm
---------
Monte Carlo simulation (N = ``config.soil.mc_iterations``) propagates
uncertainty from four input sources:

1. AGB — 20% coefficient of variation, truncated Normal (min 0).
2. Carbon fraction (CF) — Uniform(0.45, 0.50).
3. Root-to-shoot ratio (RSR) — Normal(RSR_pixel, RSR_pixel × 0.15), min 0.
4. SOC (when available) — LogNormal parameterised by Q05/mean/Q95 per pixel.

For each iteration:
    BGB_m    = AGB_m × RSR_m
    C_AGB_m  = AGB_m × CF_m
    C_BGB_m  = BGB_m × CF_m
    C_Total_m = C_AGB_m + C_BGB_m (+ SOC_m if SOC available)

Simulation runs in spatial chunks (``config.soil.mc_chunk_size`` pixels per
iteration) to avoid memory exhaustion.

Variance decomposition uses the Saltelli (2010) estimator for Sobol global
sensitivity indices.  A base sample matrix A and a resample matrix B are drawn
(each size ``_N_SOBOL`` × n_pixels), and k cross-matrices C_i (B with column i
replaced by A) yield first-order (S1) and total-order (ST) Sobol indices for
the four factor groups: AGB observation error, RSR model structure, CF model
structure, and SOC uncertainty.  The computation is chunked over pixels so
memory usage is O(mc_chunk_size × _N_SOBOL) regardless of raster size.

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
from typing import TypedDict

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize

from ..config import AppConfig
from ..plots import save_raster_map
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)

_AGB_CV = 0.20  # coefficient of variation for AGB
_CF_LO = 0.45
_CF_HI = 0.50
_RSR_CV = 0.15
_N_SOBOL = 256  # base sample count for Saltelli; total evals = _N_SOBOL * (k+2)


class SobolRow(TypedDict):
    factor: str
    S1: float
    ST: float


def _safe_nanmean(values: np.ndarray) -> float:
    """Return ``nan`` for all-NaN arrays without emitting RuntimeWarning."""
    finite = np.isfinite(values)
    if not finite.any():
        return float("nan")
    return float(np.nanmean(values))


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
    return np.asarray(rsr_arr, dtype="float32")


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
        mu = np.log(max(mean, 1e-6)) - 0.5 * sigma**2
    else:
        sigma = 0.3
        mu = np.log(max(mean, 1e-6)) - 0.5 * sigma**2
    return float(mu), float(sigma)


def _soc_lognormal_params_vectorized(
    soc_mean: np.ndarray,
    soc_q05: np.ndarray | None,
    soc_q95: np.ndarray | None,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized lognormal (mu, sigma) for every pixel from mean/Q05/Q95."""
    safe_mean = np.maximum(soc_mean, 1e-9)
    sigma = np.full(len(soc_mean), 0.3, dtype="float64")
    if soc_q05 is not None and soc_q95 is not None:
        valid = (soc_q05 > 0.0) & (soc_q95 > soc_q05)
        sigma = np.where(
            valid,
            np.clip(
                (np.log(np.maximum(soc_q95, 1e-9)) - np.log(np.maximum(soc_q05, 1e-9)))
                / (2.0 * 1.645),
                0.01,
                2.0,
            ),
            0.3,
        )
    mu = np.log(safe_mean) - 0.5 * sigma**2
    return mu.astype("float64"), sigma.astype("float64")


def _run_mc_chunk(
    agb_chunk: np.ndarray,
    rsr_chunk: np.ndarray,
    soc_ln_mu_chunk: np.ndarray | None,
    soc_ln_sigma_chunk: np.ndarray | None,
    n_iter: int,
    rng: np.random.Generator,
) -> dict[str, np.ndarray]:
    """Run Monte Carlo for one spatial chunk; returns P05/P50/P95/SD arrays."""
    n = len(agb_chunk)
    agb_safe = np.where(np.isfinite(agb_chunk), agb_chunk, 0.0).astype("float32")
    rsr_safe = np.where(np.isfinite(rsr_chunk), rsr_chunk, 0.0).astype("float32")
    has_soc = soc_ln_mu_chunk is not None and soc_ln_sigma_chunk is not None

    accumulator = np.zeros((n_iter, n), dtype="float32")
    for m in range(n_iter):
        agb_m = np.maximum(
            0.0, rng.normal(agb_safe, np.maximum(agb_safe * _AGB_CV, 1e-9)).astype("float32")
        )
        cf_m = float(rng.uniform(_CF_LO, _CF_HI))
        rsr_m = np.maximum(
            0.0, rng.normal(rsr_safe, np.maximum(rsr_safe * _RSR_CV, 1e-9)).astype("float32")
        )
        c_total_m = agb_m * (1.0 + rsr_m) * cf_m
        if has_soc:
            assert soc_ln_mu_chunk is not None and soc_ln_sigma_chunk is not None
            soc_m = np.maximum(
                0.0, np.exp(rng.normal(soc_ln_mu_chunk, soc_ln_sigma_chunk)).astype("float32")
            )
            c_total_m = c_total_m + soc_m
        accumulator[m] = c_total_m

    valid_px = np.isfinite(agb_chunk)
    p05 = np.where(valid_px, np.nanpercentile(accumulator, 5, axis=0), np.nan).astype("float32")
    p50 = np.where(valid_px, np.nanpercentile(accumulator, 50, axis=0), np.nan).astype("float32")
    p95 = np.where(valid_px, np.nanpercentile(accumulator, 95, axis=0), np.nan).astype("float32")
    sd = np.where(valid_px, np.nanstd(accumulator, axis=0), np.nan).astype("float32")
    return {"p05": p05, "p50": p50, "p95": p95, "sd": sd}


def _run_sobol_national(
    agb_flat: np.ndarray,
    rsr_flat: np.ndarray,
    soc_ln_mu: np.ndarray | None,
    soc_ln_sigma: np.ndarray | None,
    n_samples: int,
    chunk_size: int,
    rng: np.random.Generator,
) -> list[SobolRow]:
    """Saltelli (2010) global sensitivity indices for national-mean carbon stock.

    Factors: AGB (0), RSR (1), CF (2), SOC (3).
    Returns a list of dicts with keys 'factor', 'S1', 'ST'.
    """
    k = 4
    has_soc = soc_ln_mu is not None and soc_ln_sigma is not None
    n_total = len(agb_flat)
    valid_flat = np.isfinite(agb_flat) & (agb_flat > 0.0)
    n_valid = int(valid_flat.sum())
    if n_valid == 0:
        return [{"factor": name, "S1": 0.0, "ST": 0.0} for name in ("AGB", "RSR", "CF", "SOC")]

    # CF is scalar across pixels — draw once for all samples
    cf_A = rng.uniform(_CF_LO, _CF_HI, size=n_samples)  # (n_samples,)
    cf_B = rng.uniform(_CF_LO, _CF_HI, size=n_samples)

    # Accumulators for national sums (shape: n_samples)
    sum_A = np.zeros(n_samples, dtype="float64")
    sum_B = np.zeros(n_samples, dtype="float64")
    sum_Ci = np.zeros((k, n_samples), dtype="float64")  # k C-matrices

    for chunk_start in range(0, n_total, chunk_size):
        chunk_end = min(chunk_start + chunk_size, n_total)
        idx = slice(chunk_start, chunk_end)
        cs = chunk_end - chunk_start

        agb_c = agb_flat[idx].astype("float64")
        rsr_c = rsr_flat[idx].astype("float64")
        valid_c = valid_flat[idx]
        if not valid_c.any():
            continue

        agb_sd = np.maximum(agb_c * _AGB_CV, 1e-9)
        rsr_sd = np.maximum(rsr_c * _RSR_CV, 1e-9)

        # Draw A and B matrices: shape (n_samples, cs)
        agb_A = np.maximum(0.0, rng.normal(agb_c, agb_sd, size=(n_samples, cs)))
        agb_B = np.maximum(0.0, rng.normal(agb_c, agb_sd, size=(n_samples, cs)))
        rsr_A = np.maximum(0.0, rng.normal(rsr_c, rsr_sd, size=(n_samples, cs)))
        rsr_B = np.maximum(0.0, rng.normal(rsr_c, rsr_sd, size=(n_samples, cs)))

        if has_soc:
            assert soc_ln_mu is not None and soc_ln_sigma is not None
            mu_c = soc_ln_mu[idx].astype("float64")
            sigma_c = soc_ln_sigma[idx].astype("float64")
            soc_A = np.maximum(0.0, np.exp(rng.normal(mu_c, sigma_c, size=(n_samples, cs))))
            soc_B = np.maximum(0.0, np.exp(rng.normal(mu_c, sigma_c, size=(n_samples, cs))))
        else:
            soc_A = np.zeros((n_samples, cs), dtype="float64")
            soc_B = np.zeros((n_samples, cs), dtype="float64")

        # Model: C = AGB * (1 + RSR) * CF + SOC
        cf_A_col = cf_A[:, np.newaxis]  # broadcast over pixels
        cf_B_col = cf_B[:, np.newaxis]

        c_A = agb_A * (1.0 + rsr_A) * cf_A_col + soc_A
        c_B = agb_B * (1.0 + rsr_B) * cf_B_col + soc_B

        c_A[:, ~valid_c] = 0.0
        c_B[:, ~valid_c] = 0.0
        sum_A += c_A.sum(axis=1)
        sum_B += c_B.sum(axis=1)

        # C_i matrices: factor i comes from A, rest from B
        # C0 — AGB from A
        c_C0 = agb_A * (1.0 + rsr_B) * cf_B_col + soc_B
        c_C0[:, ~valid_c] = 0.0
        sum_Ci[0] += c_C0.sum(axis=1)

        # C1 — RSR from A
        c_C1 = agb_B * (1.0 + rsr_A) * cf_B_col + soc_B
        c_C1[:, ~valid_c] = 0.0
        sum_Ci[1] += c_C1.sum(axis=1)

        # C2 — CF from A
        c_C2 = agb_B * (1.0 + rsr_B) * cf_A_col + soc_B
        c_C2[:, ~valid_c] = 0.0
        sum_Ci[2] += c_C2.sum(axis=1)

        # C3 — SOC from A
        c_C3 = agb_B * (1.0 + rsr_B) * cf_B_col + soc_A
        c_C3[:, ~valid_c] = 0.0
        sum_Ci[3] += c_C3.sum(axis=1)

    f_A = sum_A / n_valid  # national-mean sequences (n_samples,)
    f_B = sum_B / n_valid
    f_Ci = sum_Ci / n_valid  # (k, n_samples)

    # Saltelli (2010) estimators — variance estimated from combined f_A + f_B
    var_total = float(np.var(np.concatenate([f_A, f_B]), ddof=1))
    if var_total < 1e-12:
        return [{"factor": name, "S1": 0.0, "ST": 0.0} for name in ("AGB", "RSR", "CF", "SOC")]

    factor_names = ["AGB", "RSR", "CF", "SOC"]
    rows: list[SobolRow] = []
    for i, name in enumerate(factor_names):
        f_ci = f_Ci[i]
        # Cross-samples are constructed as B_A^i (factor i from A, others from B),
        # so use the corresponding Saltelli/Jansen estimators for that orientation.
        s1 = float(np.clip(np.mean(f_A * (f_ci - f_B)) / var_total, 0.0, 1.0))
        st = float(np.clip(np.mean((f_B - f_ci) ** 2) / (2.0 * var_total), 0.0, 1.0))
        rows.append({"factor": name, "S1": round(s1, 4), "ST": round(st, 4)})
    return rows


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

    n_iter = config.soil.mc_iterations
    chunk_size = config.soil.mc_chunk_size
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
        LOGGER.info("SOC loaded: mean=%.2f tC/ha", _safe_nanmean(soc_030))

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
    agb_flat = agb_2020.ravel()
    rsr_flat = rsr_arr.ravel()

    # Pre-compute lognormal params for SOC (vectorized, avoids pixel-loop inside MC)
    soc_ln_mu_flat: np.ndarray | None = None
    soc_ln_sigma_flat: np.ndarray | None = None
    if soc_030 is not None:
        soc_mean_f = np.where(
            np.isfinite(soc_030.ravel()) & (soc_030.ravel() > 0.0), soc_030.ravel(), 1e-6
        )
        q05_f = soc_q05_arr.ravel() if soc_q05_arr is not None else None
        q95_f = soc_q95_arr.ravel() if soc_q95_arr is not None else None
        soc_ln_mu_flat, soc_ln_sigma_flat = _soc_lognormal_params_vectorized(
            soc_mean_f, q05_f, q95_f
        )

    n_total = H * W
    p05_flat = np.full(n_total, np.nan, dtype="float32")
    p50_flat = np.full(n_total, np.nan, dtype="float32")
    p95_flat = np.full(n_total, np.nan, dtype="float32")
    sd_flat = np.full(n_total, np.nan, dtype="float32")

    n_chunks_done = 0

    LOGGER.info(
        "Monte Carlo: N=%d iterations, chunk_size=%d, n_pixels=%d, SOC=%s",
        n_iter,
        chunk_size,
        n_total,
        "included" if soc_030 is not None else "excluded",
    )

    for chunk_start in range(0, n_total, chunk_size):
        chunk_end = min(chunk_start + chunk_size, n_total)
        idx = slice(chunk_start, chunk_end)

        agb_c = agb_flat[idx]
        rsr_c = rsr_flat[idx]
        mu_c = soc_ln_mu_flat[idx] if soc_ln_mu_flat is not None else None
        sigma_c = soc_ln_sigma_flat[idx] if soc_ln_sigma_flat is not None else None

        if not np.any(np.isfinite(agb_c)):
            continue

        results = _run_mc_chunk(agb_c, rsr_c, mu_c, sigma_c, n_iter, rng)

        p05_flat[chunk_start:chunk_end] = results["p05"]
        p50_flat[chunk_start:chunk_end] = results["p50"]
        p95_flat[chunk_start:chunk_end] = results["p95"]
        sd_flat[chunk_start:chunk_end] = results["sd"]
        n_chunks_done += 1

    LOGGER.info("Monte Carlo complete (%d chunks processed)", n_chunks_done)

    # ------------------------------------------------------------------
    # Sobol global sensitivity analysis (national-mean carbon stock)
    # ------------------------------------------------------------------
    LOGGER.info("Computing Sobol indices (N_base=%d, total evals=%d)...", _N_SOBOL, _N_SOBOL * 6)
    sobol_rng = np.random.default_rng(config.modeling.random_seed + 1)
    sobol_rows = _run_sobol_national(
        agb_flat,
        rsr_flat,
        soc_ln_mu_flat,
        soc_ln_sigma_flat,
        n_samples=_N_SOBOL,
        chunk_size=chunk_size,
        rng=sobol_rng,
    )
    LOGGER.info(
        "Sobol S1: AGB=%.3f RSR=%.3f CF=%.3f SOC=%.3f",
        *[r["S1"] for r in sobol_rows],
    )

    # Reshape outputs
    p05_arr = p05_flat.reshape(H, W)
    p50_arr = p50_flat.reshape(H, W)
    p95_arr = p95_flat.reshape(H, W)
    sd_flat.reshape(H, W)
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
    # Write Sobol decomposition CSV
    # ------------------------------------------------------------------
    decomp_path = context.tables_dir / "uncertainty_decomposition.csv"
    pd.DataFrame(sobol_rows).to_csv(decomp_path, index=False)

    # ------------------------------------------------------------------
    # Summary CSV (national means)
    # ------------------------------------------------------------------
    summary_rows = [
        {
            "metric": "P05",
            "mean_tCha": _safe_nanmean(p05_arr),
        },
        {
            "metric": "P50",
            "mean_tCha": _safe_nanmean(p50_arr),
        },
        {
            "metric": "P95",
            "mean_tCha": _safe_nanmean(p95_arr),
        },
        {
            "metric": "CI_width",
            "mean_tCha": _safe_nanmean(ci_width),
        },
    ]
    summary_path = context.tables_dir / "uncertainty_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)

    LOGGER.info(
        "Carbon uncertainty: P05=%.1f  P50=%.1f  P95=%.1f  CI_width=%.1f (tC/ha, national mean)",
        _safe_nanmean(p05_arr),
        _safe_nanmean(p50_arr),
        _safe_nanmean(p95_arr),
        _safe_nanmean(ci_width),
    )

    # Maps
    map_p50_path = save_raster_map(
        p50_arr,
        agb_ref.profile,
        context.maps_dir / "Carbon_Total_P50_Map.png",
        title="Total Carbon Stock P50 (Bhutan)",
        cmap="YlGn",
        colorbar_label="Carbon (tC/ha)",
    )
    map_ci_path = save_raster_map(
        ci_width,
        agb_ref.profile,
        context.maps_dir / "Carbon_CI_Width_Map.png",
        title="Carbon Stock CI Width (P95-P05) — Bhutan",
        cmap="OrRd",
        colorbar_label="CI Width (tC/ha)",
    )

    # Register artifacts
    for name, path, desc in [
        ("carbon_p05", p05_path, "5th-percentile total carbon stock"),
        ("carbon_p50", p50_path, "Median total carbon stock"),
        ("carbon_p95", p95_path, "95th-percentile total carbon stock"),
        ("carbon_ci_width", ci_path, "Confidence interval width (P95-P05)"),
    ]:
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type="raster",
            units="tC/ha",
            description=desc,
        )
    context.register_artifact(
        name="uncertainty_decomp",
        path=decomp_path,
        stage=stage,
        artifact_type="table",
        description="Sobol global sensitivity indices (S1, ST) by input factor.",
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

    state.update(
        {
            "carbon_p50": p50_path,
            "carbon_p05": p05_path,
            "carbon_p95": p95_path,
            "uncertainty_decomp": decomp_path,
        }
    )
    return {
        "carbon_p50": p50_path,
        "carbon_p05": p05_path,
        "carbon_p95": p95_path,
        "uncertainty_decomp": decomp_path,
    }
