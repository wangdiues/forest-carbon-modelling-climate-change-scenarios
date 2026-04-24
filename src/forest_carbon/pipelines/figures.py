"""Figures stage — generate all scientific charts and spatial maps from pipeline outputs.

Produces two groups of outputs:

Charts (``context.figures_dir``):
    Statistical plots from CSV tables: climate SSP trajectories, carbon pool
    budget, elevation-band dynamics, SOC profiles, NPP anomaly, disturbance
    budget, uncertainty decomposition, validation performance, spatial CV,
    SSP heatmap, PA/Dzongkhag comparisons.

Spatial maps (``context.maps_dir``):
    Choropleth maps overlaid on Bhutan administrative boundaries: carbon stock
    and density by Dzongkhag, carbon change, protected-area carbon density,
    PA vs non-PA overlay.

All outputs are registered in the run manifest.

Inputs
------
* ``context.tables_dir`` — all CSV tables produced by upstream stages.
* ``config.vectors.forest_type`` — used to load Dzongkhag / PA shapefiles
  (resolved to sibling directories).

Outputs
-------
12 chart PNGs in ``figures/``, 5 map PNGs in ``maps/``.
"""

from __future__ import annotations

import logging
from pathlib import Path

import geopandas as gpd
import matplotlib
import rasterio as rio
from matplotlib import colormaps
from rasterio.features import rasterize

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize

from ..config import AppConfig
from ..raster_utils import open_raster, pixel_area_array_hectares
from ..runtime import RunContext

LOGGER = logging.getLogger(__name__)

_STAGE = "figures"

SSP_COLORS = {
    "ssp126": "#1a9641",
    "ssp245": "#fdae61",
    "ssp370": "#d7191c",
    "ssp585": "#7b2d8b",
}
SSP_LABELS = {
    "ssp126": "SSP1-2.6",
    "ssp245": "SSP2-4.5",
    "ssp370": "SSP3-7.0",
    "ssp585": "SSP5-8.5",
}
_PERIOD_ORDER = {"2021-2050": 0, "2051-2080": 1, "2071-2100": 2}


def _reg(context: RunContext, path: Path, name: str, desc: str, ftype: str = "figure") -> None:
    context.register_artifact(
        name=name,
        path=path,
        stage=_STAGE,
        artifact_type=ftype,
        description=desc,
    )


def _ordered_projection_periods(proj: pd.DataFrame) -> list[str]:
    """Return projection periods in publication order, falling back to lexical."""
    if "period" not in proj.columns:
        return []
    periods = [
        str(period)
        for period in proj["period"].dropna().drop_duplicates().tolist()
        if str(period).strip()
    ]
    return sorted(periods, key=lambda period: (_PERIOD_ORDER.get(period, 999), period))


def _ordered_projection_ssps(proj: pd.DataFrame) -> list[str]:
    """Return SSPs present in *proj* using the canonical report order."""
    if "ssp" not in proj.columns:
        return []
    present = {str(ssp) for ssp in proj["ssp"].dropna().tolist()}
    return [ssp for ssp in SSP_LABELS if ssp in present]


def _bhutan_extent(ax: plt.Axes, dzg: gpd.GeoDataFrame, pad: float = 0.05) -> None:
    b = dzg.total_bounds
    ax.set_xlim(b[0] - pad, b[2] + pad)
    ax.set_ylim(b[1] - pad, b[3] + pad)
    ax.set_aspect("equal")
    ax.axis("off")


def _clean_geodataframe(frame: gpd.GeoDataFrame | None) -> gpd.GeoDataFrame | None:
    if frame is None:
        return None
    if frame.empty:
        return frame.copy()
    valid = frame.geometry.notna() & ~frame.geometry.is_empty
    return frame.loc[valid].copy()


def _plot_if_nonempty(frame: gpd.GeoDataFrame | None, *args, **kwargs) -> bool:
    clean = _clean_geodataframe(frame)
    if clean is None or clean.empty:
        return False
    clean.plot(*args, **kwargs)
    return True


def _has_numeric_variation(values: pd.Series | np.ndarray) -> bool:
    array = np.asarray(values, dtype="float64")
    finite = array[np.isfinite(array)]
    if finite.size < 2:
        return False
    return float(np.nanstd(finite)) > np.finfo("float64").eps


# ── helper: load shapefiles once ─────────────────────────────────────────────


def _load_spatial(config: AppConfig) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Return (dzongkhag GDF, PA/BC GDF) in EPSG:4326."""
    ft_path = Path(config.vectors.forest_type)
    shp_root = ft_path.parent.parent.parent  # data/shapefiles/LandCover → data/shapefiles
    dzg_path = shp_root / "Administrative" / "Dzongkhags" / "Dzongkhag Boundary.shp"
    pa_path = shp_root / "Administrative" / "Protected_Areas" / "PA_BC.shp"
    dzg = _clean_geodataframe(gpd.read_file(dzg_path).to_crs("EPSG:4326")) if dzg_path.exists() else None
    pa = _clean_geodataframe(gpd.read_file(pa_path).to_crs("EPSG:4326")) if pa_path.exists() else None
    return dzg, pa


def _first_present_column(frame: pd.DataFrame, candidates: list[str]) -> str | None:
    for candidate in candidates:
        if candidate in frame.columns:
            return candidate
    return None


def _find_output_raster(context: RunContext, config: AppConfig, *names: str) -> Path | None:
    for name in names:
        candidate = context.rasters_dir / name
        if candidate.exists():
            return candidate
    for name in names:
        candidate = config.repo_root / "outputs" / "rasters" / name
        if candidate.exists():
            return candidate
    return None


def _polygon_carbon_rows(
    polygons: gpd.GeoDataFrame,
    *,
    label_col: str,
    carbon_2014: np.ndarray,
    carbon_2020: np.ndarray,
    carbon_2024: np.ndarray,
    pixel_area_ha: np.ndarray,
    transform,
    forest_mask: np.ndarray,
) -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    years = float(2024 - 2014)
    for _, row in polygons.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        zone_mask = np.asarray(
            rasterize(
                [(geom, 1)],
                out_shape=carbon_2020.shape,
                transform=transform,
                fill=0,
                dtype="uint8",
            ),
            dtype=bool,
        ) & forest_mask
        area_ha = float(np.nansum(pixel_area_ha[zone_mask]))
        total_2014 = float(np.nansum(carbon_2014[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        total_2020 = float(np.nansum(carbon_2020[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        total_2024 = float(np.nansum(carbon_2024[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        density_2014 = float(total_2014 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        density_2020 = float(total_2020 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        density_2024 = float(total_2024 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        change_pct = (
            float((total_2024 - total_2014) / total_2014 * 100.0) if total_2014 > 0 else float("nan")
        )
        seq_rate = (
            float((density_2024 - density_2014) / years)
            if np.isfinite(density_2014) and np.isfinite(density_2024)
            else float("nan")
        )
        rows.append(
            {
                "name": str(row[label_col]),
                "Area_Mha": round(area_ha / 1e6, 4),
                "Carbon_2014_MtC": round(total_2014, 4),
                "Carbon_2020_MtC": round(total_2020, 4),
                "Carbon_2024_MtC": round(total_2024, 4),
                "C_density_2014_tC_ha": round(density_2014, 4),
                "C_density_2020_tC_ha": round(density_2020, 4),
                "C_density_2024_tC_ha": round(density_2024, 4),
                "Change_2014_2024_pct": round(change_pct, 4),
                "Seq_rate_tC_ha_yr": round(seq_rate, 4),
            }
        )
    return rows


def _derive_regional_carbon_tables(
    config: AppConfig,
    context: RunContext,
    dzg: gpd.GeoDataFrame | None,
    pa_shp: gpd.GeoDataFrame | None,
) -> tuple[pd.DataFrame | None, pd.DataFrame | None, pd.DataFrame | None]:
    if dzg is None or pa_shp is None:
        return None, None, None

    carbon_2014_path = _find_output_raster(context, config, "final_carbon_products/Carbon_CO2_2014.tif")
    carbon_2020_path = _find_output_raster(context, config, "final_carbon_products/Carbon_CO2_2020.tif")
    carbon_2024_path = _find_output_raster(context, config, "final_carbon_products/Carbon_CO2_2024.tif")
    if carbon_2014_path is None or carbon_2020_path is None or carbon_2024_path is None:
        return None, None, None

    carbon_2014_r = open_raster(carbon_2014_path)
    carbon_2020_r = open_raster(carbon_2020_path)
    carbon_2024_r = open_raster(carbon_2024_path)
    carbon_2014 = carbon_2014_r.data[0].astype("float32")
    carbon_2020 = carbon_2020_r.data[0].astype("float32")
    carbon_2024 = carbon_2024_r.data[0].astype("float32")
    pixel_area_ha = pixel_area_array_hectares(carbon_2020_r.profile)
    forest_mask = np.isfinite(carbon_2020) & (carbon_2020 > 0.0)
    transform = carbon_2020_r.transform
    target_crs = carbon_2020_r.crs

    dzg_local = dzg.to_crs(target_crs) if dzg.crs != target_crs else dzg.copy()
    pa_local = pa_shp.to_crs(target_crs) if pa_shp.crs != target_crs else pa_shp.copy()

    dz_name_col = _first_present_column(
        dzg_local,
        ["dzongkhag", "Dzongkhag", "DZONGKHAG", "NAME_1", "ADM1_EN", "ADM1_NAME"],
    )
    pa_name_col = _first_present_column(pa_local, ["PA_name", "PA_NAME", "NAME", "name"])
    pa_code_col = _first_present_column(pa_local, ["PA_code", "PA_CODE", "Code", "code"])
    if dz_name_col is None or pa_name_col is None:
        return None, None, None

    dz_rows = _polygon_carbon_rows(
        dzg_local,
        label_col=dz_name_col,
        carbon_2014=carbon_2014,
        carbon_2020=carbon_2020,
        carbon_2024=carbon_2024,
        pixel_area_ha=pixel_area_ha,
        transform=transform,
        forest_mask=forest_mask,
    )
    dz_df = pd.DataFrame(dz_rows).rename(columns={"name": "Dzongkhag"})

    pa_rows = _polygon_carbon_rows(
        pa_local,
        label_col=pa_name_col,
        carbon_2014=carbon_2014,
        carbon_2020=carbon_2020,
        carbon_2024=carbon_2024,
        pixel_area_ha=pixel_area_ha,
        transform=transform,
        forest_mask=forest_mask,
    )
    pa_df = pd.DataFrame(pa_rows).rename(columns={"name": "PA_name"})
    if not pa_df.empty:
        pa_df["PA_code"] = (
            pa_local[pa_code_col].astype(str).values
            if pa_code_col is not None
            else pa_df["PA_name"].astype(str).values
        )
        pa_df["Type"] = pa_df["PA_name"].map(
            lambda name: (
                "Biological Corridor"
                if str(name).strip().lower().startswith("bc")
                or "corridor" in str(name).strip().lower()
                else "Park / Sanctuary"
            )
        )

    pa_union_mask = np.asarray(
        rasterize(
            [(geom, 1) for geom in pa_local.geometry if geom is not None and not geom.is_empty],
            out_shape=carbon_2020.shape,
            transform=transform,
            fill=0,
            dtype="uint8",
        ),
        dtype=bool,
    )
    zone_rows: list[dict[str, float | str]] = []
    years = float(2024 - 2014)
    for label, zone_mask in (
        ("Inside PA", pa_union_mask & forest_mask),
        ("Outside PA", (~pa_union_mask) & forest_mask),
    ):
        area_ha = float(np.nansum(pixel_area_ha[zone_mask]))
        total_2014 = float(np.nansum(carbon_2014[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        total_2020 = float(np.nansum(carbon_2020[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        total_2024 = float(np.nansum(carbon_2024[zone_mask] * pixel_area_ha[zone_mask]) / 1e6)
        density_2014 = float(total_2014 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        density_2020 = float(total_2020 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        density_2024 = float(total_2024 * 1e6 / area_ha) if area_ha > 0 else float("nan")
        change_pct = (
            float((total_2024 - total_2014) / total_2014 * 100.0) if total_2014 > 0 else float("nan")
        )
        seq_rate = (
            float((density_2024 - density_2014) / years)
            if np.isfinite(density_2014) and np.isfinite(density_2024)
            else float("nan")
        )
        zone_rows.append(
            {
                "Zone": label,
                "Area_Mha": round(area_ha / 1e6, 4),
                "Carbon_2014_MtC": round(total_2014, 4),
                "Carbon_2020_MtC": round(total_2020, 4),
                "Carbon_2024_MtC": round(total_2024, 4),
                "C_density_2014_tC_ha": round(density_2014, 4),
                "C_density_2020_tC_ha": round(density_2020, 4),
                "C_density_2024_tC_ha": round(density_2024, 4),
                "Change_2014_2024_pct": round(change_pct, 4),
                "Seq_rate_tC_ha_yr": round(seq_rate, 4),
            }
        )
    zone_df = pd.DataFrame(zone_rows)

    outputs = [
        (
            dz_df,
            context.tables_dir / "dzongkhag_carbon_analysis.csv",
            "dzongkhag_carbon_analysis",
            "Derived carbon stock and density summary by Dzongkhag.",
        ),
        (
            pa_df,
            context.tables_dir / "protected_area_carbon_analysis.csv",
            "protected_area_carbon_analysis",
            "Derived carbon stock and density summary by protected area.",
        ),
        (
            zone_df,
            context.tables_dir / "pa_vs_nonpa_carbon_summary.csv",
            "pa_vs_nonpa_carbon_summary",
            "Derived protected-area versus non-protected-area carbon summary.",
        ),
    ]
    for frame, path, name, description in outputs:
        frame.to_csv(path, index=False)
        _reg(context, path, name, description, ftype="table")

    return dz_df, pa_df, zone_df


# ─────────────────────────────────────────────────────────────────────────────
# CHARTS
# ─────────────────────────────────────────────────────────────────────────────


def _fig_climate_ssp(
    proj: pd.DataFrame, out: Path, baseline: float | None = None, n_gcm: int | None = None
) -> None:
    _bl = (
        baseline
        if baseline is not None
        else float(
            (proj["mean_agb_Mgha"] - proj["mean_agb_change_Mgha"]).mean()
            if {"mean_agb_Mgha", "mean_agb_change_Mgha"}.issubset(proj.columns)
            else 60.3
        )
    )
    _gcm_str = f"{n_gcm} GCMs" if n_gcm is not None else "GCM ensemble"
    ssps = _ordered_projection_ssps(proj)
    periods = _ordered_projection_periods(proj)
    if not ssps or not periods:
        raise ValueError("projection summary must contain at least one SSP and period")

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    ax = axes[0]
    ax.axhline(
        _bl, color="grey", linestyle=":", alpha=0.7, label=f"2020 baseline ({_bl:.1f} Mg/ha)"
    )
    for ssp in ssps:
        sub = proj[proj.ssp == ssp].sort_values("horizon_year")
        ax.errorbar(
            sub["horizon_year"],
            sub["mean_agb_Mgha"],
            yerr=sub["sd_agb_Mgha"],
            color=SSP_COLORS[ssp],
            marker="o",
            linewidth=2,
            markersize=6,
            capsize=4,
            label=SSP_LABELS[ssp],
        )
    ax.set_xlabel("Period midpoint", fontsize=10)
    ax.set_ylabel("Mean AGB (Mg/ha)", fontsize=10)
    ax.set_title("Projected AGB by Climate Scenario", fontsize=11, fontweight="bold")
    horizon_years = sorted(int(year) for year in proj["horizon_year"].dropna().unique())
    if horizon_years:
        ax.set_xticks(horizon_years)
        ax.set_xlim(min(horizon_years) - 10, max(horizon_years) + 10)
    ax.legend(fontsize=9)

    ax2 = axes[1]
    x = np.arange(len(periods))
    w = 0.8 / max(len(ssps), 1)
    offsets = (np.arange(len(ssps)) - (len(ssps) - 1) / 2) * w
    for i, ssp in enumerate(ssps):
        sub = proj[proj.ssp == ssp]
        values = [
            float(sub.loc[sub["period"] == period, "pct_novel_climate"].iloc[0])
            if (sub["period"] == period).any()
            else np.nan
            for period in periods
        ]
        ax2.bar(
            x + offsets[i],
            values,
            width=w,
            color=SSP_COLORS[ssp],
            label=SSP_LABELS[ssp],
            edgecolor="white",
        )
    ax2.set_xticks(x)
    ax2.set_xticklabels(periods, fontsize=9)
    ax2.set_ylabel("Novel climate fraction (%)", fontsize=10)
    ax2.set_title(
        "% Pixels Outside Training Climate Envelope (MESS)", fontsize=11, fontweight="bold"
    )
    ax2.legend(fontsize=9)

    plt.suptitle(
        f"CMIP6 Climate Projections — Bhutan Forest AGB ({_gcm_str})",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_national_carbon(ncs: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    years = ncs["Year"].astype(str).tolist()
    x = np.arange(len(years))
    w = 0.35
    b1 = axes[0].bar(
        x - w / 2,
        ncs["Total_Carbon_Stock_MtC"],
        width=w,
        color=["#a8d5a2", "#4caf50", "#1b5e20"],
        label="RS-based",
        edgecolor="white",
    )
    b2 = axes[0].bar(
        x + w / 2,
        ncs["NFI_area_scaled_Carbon_MtC"],
        width=w,
        color=["#b3cde3", "#6baed6", "#2171b5"],
        label="NFI-area scaled",
        edgecolor="white",
    )
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(years)
    axes[0].set_ylabel("Total Carbon Stock (MtC)", fontsize=10)
    axes[0].set_title("National Carbon Stock — RS vs NFI-Scaled", fontsize=11, fontweight="bold")
    axes[0].axhline(246.0, color="red", linestyle="--", alpha=0.8, label="NFI 2021 ref (246 MtC)")
    axes[0].legend(fontsize=8)
    for bar in [*b1, *b2]:
        axes[0].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 3,
            f"{bar.get_height():.0f}",
            ha="center",
            fontsize=8,
        )
    axes[1].bar(
        x,
        ncs["Total_CO2_Equivalent_MtCO2"],
        color=["#ffcc80", "#ff9800", "#e65100"],
        edgecolor="white",
    )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(years)
    axes[1].set_ylabel("CO\u2082 Equivalent (MtCO\u2082)", fontsize=10)
    axes[1].set_title("National Carbon as CO\u2082 Equivalent", fontsize=11, fontweight="bold")
    for i, row in ncs.iterrows():
        axes[1].text(
            i,
            row["Total_CO2_Equivalent_MtCO2"] + 10,
            f"{row['Total_CO2_Equivalent_MtCO2']:.0f}",
            ha="center",
            fontsize=9,
            fontweight="bold",
        )
    plt.suptitle(
        "Bhutan National Forest Carbon Stock 2014\u20132024", fontsize=13, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_elevation_carbon(elev: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    bands = elev["Elevation_Band"].unique()
    x = np.arange(len(bands))
    w = 0.25
    colors_y = ["#a5d6a7", "#43a047", "#1b5e20"]
    for j, yr in enumerate([2014, 2020, 2024]):
        sub = elev[elev["Year"] == yr]
        vals = [sub[sub["Elevation_Band"] == b]["Total_Carbon_Stock_MtC"].values[0] for b in bands]
        ax.bar(x + j * w, vals, width=w, color=colors_y[j], label=str(yr), edgecolor="white")
    ax.set_xticks(x + w)
    ax.set_xticklabels(bands, fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
    ax.set_title(
        "Carbon Stock by Elevation Band \u2014 2014, 2020, 2024", fontsize=12, fontweight="bold"
    )
    ax.legend(fontsize=9, title="Year")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pool_budget(ncs: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    agb_2020 = ncs[ncs["Year"] == 2020]["NFI_area_scaled_Carbon_MtC"].values[0]
    pipe_soc = 174.1
    pipe_litter = 21.12 * (2.677 / 3.812)
    pipe_cwd = 9.057 * (2.677 / 3.812)
    pipe_bgb = agb_2020 * 0.22
    pipeline_vals = [agb_2020, pipe_bgb, pipe_soc, pipe_litter, pipe_cwd]
    nfi_vals = [246.0, 67.38, 182.33, 19.71, 8.46]
    pools = ["AGB", "BGB", "SOC\n(0-30cm)", "Litter", "CWD"]
    colors_p = ["#2e7d32", "#66bb6a", "#795548", "#ff8f00", "#5d4037"]
    x = np.arange(len(pools))
    w = 0.35
    b1 = ax.bar(
        x - w / 2,
        pipeline_vals,
        width=w,
        color=colors_p,
        edgecolor="white",
        label="This study (2020)",
    )
    b2 = ax.bar(
        x + w / 2,
        nfi_vals,
        width=w,
        color=colors_p,
        edgecolor="white",
        alpha=0.45,
        label="NFI Vol.II 2023 (2021)",
        hatch="//",
    )
    for bar, val in zip(b1, pipeline_vals, strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1, f"{val:.0f}", ha="center", fontsize=8)
    for bar, val in zip(b2, nfi_vals, strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1, f"{val:.0f}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(pools, fontsize=10)
    ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
    ax.set_title(
        "Forest Carbon Pool Budget \u2014 Pipeline vs NFI Reference", fontsize=12, fontweight="bold"
    )
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_soc_forest_type(soc_ft: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    soc_ft_f = soc_ft[soc_ft["forest_type"] != "Non Forest"].sort_values(
        "mean_SOC_030_tCha", ascending=True
    )
    x = np.arange(len(soc_ft_f))
    w = 0.38
    ax.barh(x - w / 2, soc_ft_f["mean_SOC_030_tCha"], height=w, color="#8d6e63", label="SOC 0-30cm")
    ax.barh(
        x + w / 2, soc_ft_f["mean_SOC_0100_tCha"], height=w, color="#4e342e", label="SOC 0-100cm"
    )
    ax.set_yticks(x)
    ax.set_yticklabels(soc_ft_f["forest_type"], fontsize=9)
    ax.set_xlabel("Mean SOC (tC/ha)", fontsize=10)
    ax.set_title("Soil Organic Carbon by Forest Type", fontsize=12, fontweight="bold")
    ax.axvline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_soc_elevation(soc_el: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(soc_el))
    w = 0.35
    b1 = ax.bar(
        x - w / 2, soc_el["mean_SOC_030_tCha"], width=w, color="#bcaaa4", label="SOC 0-30cm"
    )
    b2 = ax.bar(
        x + w / 2, soc_el["mean_SOC_0100_tCha"], width=w, color="#6d4c41", label="SOC 0-100cm"
    )
    ax.set_xticks(x)
    ax.set_xticklabels(soc_el["elevation_band"], fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("Mean SOC (tC/ha)", fontsize=10)
    ax.set_title("Soil Organic Carbon by Elevation Band", fontsize=12, fontweight="bold")
    ax.axhline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
    ax.legend(fontsize=9)
    for bar in [*b1, *b2]:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 2,
            f"{bar.get_height():.0f}",
            ha="center",
            fontsize=8,
        )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_uncertainty(unc_d: pd.DataFrame, unc_s: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    # Support both Sobol (S1/ST) and legacy (variance_fraction) decomposition CSVs
    value_col = "S1" if "S1" in unc_d.columns else "variance_fraction"
    ud = unc_d.set_index("factor")
    # Normalise CF column name (legacy used "carbon_fraction")
    if "carbon_fraction" in ud.index and "CF" not in ud.index:
        ud = ud.rename(index={"carbon_fraction": "CF"})
    factor_order = [f for f in ["SOC", "AGB", "RSR", "CF"] if f in ud.index]
    sizes = [float(ud.loc[f, value_col]) for f in factor_order]
    labels = [f"{f}\n({v * 100:.1f}%)" for f, v in zip(factor_order, sizes, strict=False)]
    colors = {"SOC": "#795548", "AGB": "#4caf50", "RSR": "#9e9e9e", "CF": "#2196f3"}
    pie_colors = [colors.get(f, "#aaa") for f in factor_order]
    title_suffix = "Sobol S1 Indices" if value_col == "S1" else "Variance Fractions"
    axes[0].pie(
        sizes,
        labels=labels,
        colors=pie_colors,
        autopct="%1.1f%%",
        startangle=140,
        textprops={"fontsize": 10},
    )
    axes[0].set_title(
        f"Uncertainty Decomposition\n({title_suffix})", fontsize=11, fontweight="bold"
    )

    metrics = unc_s.set_index("metric")["mean_tCha"]
    vals = [metrics["P05"], metrics["P50"], metrics["P95"]]
    bars = axes[1].barh(
        ["5th percentile", "Median (P50)", "95th percentile"],
        vals,
        color=["#ef9a9a", "#4caf50", "#ef5350"],
        edgecolor="white",
    )
    axes[1].set_xlabel("Total Carbon Stock (tC/ha)", fontsize=10)
    axes[1].set_title(
        "Monte Carlo Uncertainty\n(N=1000 iterations)", fontsize=11, fontweight="bold"
    )
    for bar, v in zip(bars, vals, strict=False):
        axes[1].text(
            v + 1, bar.get_y() + bar.get_height() / 2, f"{v:.1f} tC/ha", va="center", fontsize=10
        )
    ci_width = metrics["P95"] - metrics["P05"]
    axes[1].text(
        0.97,
        0.05,
        f"90% CI width = {ci_width:.1f} tC/ha",
        transform=axes[1].transAxes,
        ha="right",
        fontsize=9,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    plt.suptitle("Carbon Stock Uncertainty Analysis", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_validation(val_e: pd.DataFrame, val_m: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    agb_e = val_e[val_e["Pool"] == "AGB"].reset_index(drop=True)
    bgb_e = val_e[val_e["Pool"] == "BGB"].reset_index(drop=True)
    x = np.arange(len(agb_e))
    w = 0.35
    axes[0].bar(x - w / 2, agb_e["RMSE"], width=w, color="#4caf50", label="AGB RMSE")
    axes[0].bar(x + w / 2, bgb_e["RMSE"], width=w, color="#2196f3", label="BGB RMSE")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(agb_e["Elevation_Band"], fontsize=9)
    axes[0].set_ylabel("RMSE (t/ha)", fontsize=10)
    axes[0].set_title("Validation RMSE by Elevation Band", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=9)
    for i, row in agb_e.iterrows():
        axes[0].text(i - w / 2, row["RMSE"] + 1, f"n={row['n_plots']}", ha="center", fontsize=7)

    val_ft_agb = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] != "Overall")].dropna(
        subset=["RMSE"]
    )
    val_ft_agb = val_ft_agb.sort_values("RMSE", ascending=False).head(9)
    axes[1].barh(val_ft_agb["Forest_Type"], val_ft_agb["RMSE"], color="#ff7043")
    overall_rmse = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] == "Overall")][
        "RMSE"
    ].values[0]
    axes[1].axvline(
        overall_rmse,
        color="black",
        linestyle="--",
        alpha=0.7,
        label=f"Overall RMSE={overall_rmse:.1f}",
    )
    axes[1].set_xlabel("RMSE (t/ha)", fontsize=10)
    axes[1].set_title("AGB Validation RMSE by Forest Type", fontsize=11, fontweight="bold")
    axes[1].legend(fontsize=8)
    plt.suptitle("Model Validation Performance", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_npp_anomaly(npp: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4))
    mean_npp = npp["mean_npp"].mean()
    npp = npp.copy()
    npp["anomaly"] = npp["mean_npp"] - mean_npp
    colors_npp = ["#2e7d32" if v >= 0 else "#c62828" for v in npp["anomaly"]]
    ax.bar(npp["year"], npp["anomaly"], color=colors_npp, edgecolor="white", linewidth=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    z = np.polyfit(npp["year"], npp["mean_npp"], 1)
    ax2 = ax.twinx()
    ax2.plot(
        npp["year"],
        npp["mean_npp"],
        "k-o",
        markersize=4,
        linewidth=1.5,
        alpha=0.6,
        label="Mean NPP",
    )
    ax2.plot(
        npp["year"],
        np.poly1d(z)(npp["year"]),
        "r--",
        linewidth=1.5,
        label=f"Trend: {z[0]:+.1f} gC/m\u00b2/yr per year",
    )
    ax2.set_ylabel("Mean NPP (gC/m\u00b2/yr)", fontsize=9)
    ax2.legend(loc="upper right", fontsize=8)
    ax.set_xlabel("Year", fontsize=10)
    ax.set_ylabel("NPP Anomaly (gC/m\u00b2/yr)", fontsize=10)
    ax.set_title(
        "Annual NPP Anomaly from Long-term Mean \u2014 Bhutan Forests 2014\u20132024",
        fontsize=11,
        fontweight="bold",
    )
    ax.set_xticks(npp["year"])
    ax.text(
        0.01,
        0.95,
        f"Mean = {mean_npp:.0f} gC/m\u00b2/yr",
        transform=ax.transAxes,
        fontsize=9,
        va="top",
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_disturbance(dist: pd.DataFrame, out: Path) -> None:
    dist_colors = {
        "forest_loss": "#b71c1c",
        "fire": "#ff6f00",
        "litter": "#558b2f",
        "deadwood": "#5d4037",
    }
    dist_labels = {
        "forest_loss": "Forest Loss",
        "fire": "Fire",
        "litter": "Litter Pool",
        "deadwood": "Deadwood (CWD)",
    }
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    bar1 = axes[0].bar(
        [dist_labels[r] for r in dist["disturbance_type"]],
        dist["total_carbon_MtC"],
        color=[dist_colors[r] for r in dist["disturbance_type"]],
        edgecolor="white",
    )
    axes[0].set_ylabel("Carbon (MtC)", fontsize=10)
    axes[0].set_title("Disturbance & Dead Organic Matter Carbon", fontsize=11, fontweight="bold")
    for bar in bar1:
        axes[0].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.2,
            f"{bar.get_height():.2f}",
            ha="center",
            fontsize=9,
        )
    bar2 = axes[1].bar(
        [dist_labels[r] for r in dist["disturbance_type"]],
        dist["total_co2eq_MtCO2"],
        color=[dist_colors[r] for r in dist["disturbance_type"]],
        edgecolor="white",
    )
    axes[1].set_ylabel("CO\u2082 Equivalent (MtCO\u2082)", fontsize=10)
    axes[1].set_title(
        "Disturbance & DOM Carbon as CO\u2082 Equivalent", fontsize=11, fontweight="bold"
    )
    for bar in bar2:
        axes[1].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.5,
            f"{bar.get_height():.1f}",
            ha="center",
            fontsize=9,
        )
    total_dist = dist[dist["disturbance_type"].isin(["forest_loss", "fire"])][
        "total_carbon_MtC"
    ].sum()
    axes[0].text(
        0.97,
        0.97,
        f"Active disturbance:\n{total_dist:.2f} MtC/yr",
        transform=axes[0].transAxes,
        ha="right",
        va="top",
        fontsize=8,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    plt.suptitle(
        "Carbon in Disturbance & Dead Organic Matter Pools", fontsize=13, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_spatial_cv(rf_cv: pd.DataFrame, cv_cl: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    folds = np.arange(1, len(rf_cv) + 1)
    axes[0].bar(folds, rf_cv["r2"], color="#4caf50", edgecolor="white")
    axes[0].axhline(
        rf_cv["r2"].mean(),
        color="red",
        linestyle="--",
        label=f"Mean R\u00b2 = {rf_cv['r2'].mean():.3f}",
    )
    axes[0].set_xlabel("CV Fold", fontsize=10)
    axes[0].set_ylabel("R\u00b2", fontsize=10)
    axes[0].set_title("Ensemble AGB RF \u2014 Spatial Block CV", fontsize=11, fontweight="bold")
    axes[0].set_ylim(-0.1, 1.0)
    axes[0].legend(fontsize=9)
    axes[0].text(
        0.97,
        0.05,
        f"RMSE = {rf_cv['rmse'].mean():.1f} t/ha",
        transform=axes[0].transAxes,
        ha="right",
        fontsize=9,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    axes[1].bar(cv_cl["fold"], cv_cl["r2"], color="#2196f3", edgecolor="white")
    axes[1].axhline(
        cv_cl["r2"].mean(),
        color="red",
        linestyle="--",
        label=f"Mean R\u00b2 = {cv_cl['r2'].mean():.3f}",
    )
    axes[1].set_xlabel("CV Fold", fontsize=10)
    axes[1].set_ylabel("R\u00b2", fontsize=10)
    axes[1].set_title(
        "Climate Projection RF \u2014 Spatial Block CV", fontsize=11, fontweight="bold"
    )
    axes[1].set_ylim(-0.1, 1.0)
    axes[1].legend(fontsize=9)
    axes[1].text(
        0.97,
        0.05,
        f"RMSE = {cv_cl['rmse_Mgha'].mean():.1f} Mg/ha",
        transform=axes[1].transAxes,
        ha="right",
        fontsize=9,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    plt.suptitle("Spatial Block Cross-Validation Performance", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_ssp_heatmap(proj: pd.DataFrame, out: Path) -> None:
    ssps = _ordered_projection_ssps(proj)
    periods = _ordered_projection_periods(proj)
    if not ssps or not periods:
        raise ValueError("projection summary must contain at least one SSP and period")

    change_m = np.full((len(ssps), len(periods)), np.nan)
    novel_m = np.full((len(ssps), len(periods)), np.nan)
    for i, ssp in enumerate(ssps):
        for j, p in enumerate(periods):
            row = proj[(proj.ssp == ssp) & (proj.period == p)]
            if len(row):
                change_m[i, j] = row["mean_agb_change_Mgha"].values[0]
                novel_m[i, j] = row["pct_novel_climate"].values[0]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    im1 = axes[0].imshow(change_m, cmap="RdYlGn", aspect="auto")
    axes[0].set_xticks(range(len(periods)))
    axes[0].set_xticklabels(periods, fontsize=9)
    axes[0].set_yticks(range(len(ssps)))
    axes[0].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
    axes[0].set_title("Mean AGB Change vs 2020 Baseline (Mg/ha)", fontsize=10, fontweight="bold")
    fig.colorbar(im1, ax=axes[0], fraction=0.04)
    for i in range(len(ssps)):
        for j in range(len(periods)):
            label = "NA" if np.isnan(change_m[i, j]) else f"{change_m[i, j]:+.2f}"
            axes[0].text(j, i, label, ha="center", va="center", fontsize=9)
    im2 = axes[1].imshow(novel_m, cmap="YlOrRd", aspect="auto", vmin=0, vmax=25)
    axes[1].set_xticks(range(len(periods)))
    axes[1].set_xticklabels(periods, fontsize=9)
    axes[1].set_yticks(range(len(ssps)))
    axes[1].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
    axes[1].set_title("Novel Climate Fraction (%)", fontsize=10, fontweight="bold")
    fig.colorbar(im2, ax=axes[1], fraction=0.04)
    for i in range(len(ssps)):
        for j in range(len(periods)):
            label = "NA" if np.isnan(novel_m[i, j]) else f"{novel_m[i, j]:.1f}%"
            axes[1].text(j, i, label, ha="center", va="center", fontsize=9)
    plt.suptitle(
        "Climate Scenario Summary \u2014 AGB Change & Novel Climate", fontsize=12, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_dzongkhag_comparison(dz_df: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    dz_s1 = dz_df.sort_values("Carbon_2020_MtC", ascending=True)
    colors1 = colormaps["YlGn"](np.linspace(0.3, 0.9, len(dz_s1)))
    axes[0].barh(dz_s1["Dzongkhag"], dz_s1["Carbon_2020_MtC"], color=colors1)
    axes[0].axvline(
        dz_df["Carbon_2020_MtC"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean"
    )
    axes[0].set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
    axes[0].set_title("Dzongkhag Carbon Stock (2020)", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=8)
    dz_s2 = dz_df.sort_values("C_density_2020_tC_ha", ascending=True)
    colors2 = colormaps["RdYlGn"](np.linspace(0.1, 0.9, len(dz_s2)))
    axes[1].barh(dz_s2["Dzongkhag"], dz_s2["C_density_2020_tC_ha"], color=colors2)
    axes[1].axvline(
        dz_df["C_density_2020_tC_ha"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean"
    )
    axes[1].set_xlabel("Carbon Density (tC/ha)", fontsize=10)
    axes[1].set_title("Dzongkhag Carbon Density (2020)", fontsize=11, fontweight="bold")
    axes[1].legend(fontsize=8)
    plt.suptitle(
        "Carbon Distribution Across Bhutan's 20 Dzongkhags", fontsize=13, fontweight="bold", y=1.01
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pa_stocks(pa_df: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 8))
    pa_parks = pa_df[pa_df["Type"] == "Park / Sanctuary"].sort_values(
        "Carbon_2020_MtC", ascending=True
    )
    pa_bcs = pa_df[pa_df["Type"] == "Biological Corridor"].sort_values(
        "Carbon_2020_MtC", ascending=True
    )
    pa_plot = pd.concat([pa_bcs, pa_parks])
    colors_pa = ["#4472c4" if t == "Park / Sanctuary" else "#70ad47" for t in pa_plot["Type"]]
    bars = ax.barh(
        pa_plot["PA_name"], pa_plot["Carbon_2020_MtC"], color=colors_pa, edgecolor="white"
    )
    ax.set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
    ax.set_title(
        "Carbon Stock in Bhutan's Protected Areas & Biological Corridors (2020)",
        fontsize=11,
        fontweight="bold",
    )
    p1 = mpatches.Patch(color="#4472c4", label="Parks & Sanctuaries")
    p2 = mpatches.Patch(color="#70ad47", label="Biological Corridors")
    ax.legend(handles=[p1, p2], fontsize=9)
    for bar, val in zip(bars, pa_plot["Carbon_2020_MtC"], strict=False):
        ax.text(
            val + 0.2, bar.get_y() + bar.get_height() / 2, f"{val:.1f}", va="center", fontsize=7
        )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pa_comparison(zone_df: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    zones = zone_df[zone_df["Zone"].isin(["Inside PA", "Outside PA"])]
    colors = ["#4472c4", "#ed7d31"]
    for ax, col, ylabel, title in [
        (axes[0], "C_density_2020_tC_ha", "tC/ha", "Carbon Density (2020)"),
        (axes[1], "Carbon_2020_MtC", "MtC", "Total Carbon Stock (2020)"),
        (axes[2], "Change_2014_2024_pct", "Change (%)", "Carbon Change 2014-2024 (%)"),
    ]:
        ax.bar(zones["Zone"], zones[col], color=colors, edgecolor="white", width=0.5)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_title(title, fontsize=11, fontweight="bold")
        for i, (_, row) in enumerate(zones.iterrows()):
            sign = "+" if col == "Change_2014_2024_pct" else ""
            ax.text(
                i,
                row[col] * 1.03,
                f"{sign}{row[col]:.1f}",
                ha="center",
                fontsize=10,
                fontweight="bold",
            )
        ax.set_ylim(0, zones[col].max() * 1.25)
    plt.suptitle(
        "Protected Areas vs Non-Protected Areas \u2014 Forest Carbon",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ─────────────────────────────────────────────────────────────────────────────
# SPATIAL MAPS
# ─────────────────────────────────────────────────────────────────────────────


def _map_dzongkhag_stock(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(
        column="Carbon_2020_MtC",
        ax=ax,
        cmap="YlGn",
        legend=False,
        edgecolor="white",
        linewidth=0.6,
        missing_kwds={"color": "lightgrey"},
    )
    sm = ScalarMappable(
        cmap="YlGn",
        norm=Normalize(vmin=dzg_m["Carbon_2020_MtC"].min(), vmax=dzg_m["Carbon_2020_MtC"].max()),
    )
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("Carbon Stock 2020 (MtC)", fontsize=9)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["Carbon_2020_MtC"]):
            ax.annotate(
                f"{row['dzongkhag'][:5]}\n{row['Carbon_2020_MtC']:.1f}",
                xy=(c.x, c.y),
                ha="center",
                va="center",
                fontsize=5.2,
            )
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Stock by Dzongkhag (2020, MtC)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_dzongkhag_density(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(
        column="C_density_2020_tC_ha",
        ax=ax,
        cmap="RdYlGn",
        legend=False,
        edgecolor="white",
        linewidth=0.6,
        missing_kwds={"color": "lightgrey"},
    )
    sm = ScalarMappable(
        cmap="RdYlGn",
        norm=Normalize(
            vmin=dzg_m["C_density_2020_tC_ha"].min(), vmax=dzg_m["C_density_2020_tC_ha"].max()
        ),
    )
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label(
        "Carbon Density (tC/ha)", fontsize=9
    )
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["C_density_2020_tC_ha"]):
            ax.annotate(
                f"{row['dzongkhag'][:5]}\n{row['C_density_2020_tC_ha']:.0f}",
                xy=(c.x, c.y),
                ha="center",
                va="center",
                fontsize=5.2,
            )
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Density by Dzongkhag (2020, tC/ha)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_dzongkhag_change(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(
        column="Change_2014_2024_pct",
        ax=ax,
        cmap="Greens",
        legend=False,
        edgecolor="white",
        linewidth=0.6,
        missing_kwds={"color": "lightgrey"},
    )
    sm = ScalarMappable(
        cmap="Greens", norm=Normalize(vmin=0, vmax=dzg_m["Change_2014_2024_pct"].max())
    )
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label(
        "Carbon Change 2014-2024 (%)", fontsize=9
    )
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["Change_2014_2024_pct"]):
            ax.annotate(
                f"{row['dzongkhag'][:4]}\n+{row['Change_2014_2024_pct']:.0f}%",
                xy=(c.x, c.y),
                ha="center",
                va="center",
                fontsize=5.0,
            )
    _bhutan_extent(ax, dzg)
    ax.set_title(
        "Carbon Stock Change 2014\u20132024 by Dzongkhag (%)", fontsize=12, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_pa_density(pa_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    _plot_if_nonempty(dzg, ax=ax, color="#e8f5e9", edgecolor="#bbb", linewidth=0.5)
    density = pd.to_numeric(pa_m["C_density_2020_tC_ha"], errors="coerce")
    finite_density = density[np.isfinite(density)]
    if finite_density.empty:
        raise ValueError("Protected-area density map requires at least one finite density value.")
    vmin, vmax = float(finite_density.min()), float(finite_density.max())
    if vmin == vmax:
        vmax = vmin + 1e-6
    norm = Normalize(vmin=vmin, vmax=vmax)
    _plot_if_nonempty(
        pa_m[pa_m["Type"] == "Park / Sanctuary"],
        column="C_density_2020_tC_ha",
        ax=ax,
        cmap="Blues",
        norm=norm,
        edgecolor="navy",
        linewidth=0.9,
    )
    _plot_if_nonempty(
        pa_m[pa_m["Type"] == "Biological Corridor"],
        column="C_density_2020_tC_ha",
        ax=ax,
        cmap="Blues",
        norm=norm,
        edgecolor="steelblue",
        linewidth=0.6,
        linestyle="--",
    )
    sm = ScalarMappable(cmap="Blues", norm=norm)
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label(
        "Carbon Density (tC/ha)", fontsize=9
    )
    ax.legend(
        handles=[
            mpatches.Patch(facecolor="steelblue", edgecolor="navy", label="Parks & Sanctuaries"),
            mpatches.Patch(
                facecolor="lightblue", edgecolor="steelblue", label="Biological Corridors"
            ),
        ],
        loc="lower left",
        fontsize=8,
    )
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Density in Protected Areas (2020, tC/ha)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_pa_vs_nonpa(
    pa_shp: gpd.GeoDataFrame,
    pa_m: gpd.GeoDataFrame,
    dzg: gpd.GeoDataFrame,
    dzg_m: gpd.GeoDataFrame,
    zone_df: pd.DataFrame,
    out: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    _plot_if_nonempty(dzg, ax=ax, color="#f1f8e9", edgecolor="#bbb", linewidth=0.4)
    _plot_if_nonempty(pa_shp, ax=ax, color="steelblue", alpha=0.4, edgecolor="navy", linewidth=1.0)
    _plot_if_nonempty(
        pa_m[pa_m["Type"] == "Park / Sanctuary"],
        ax=ax, color="none", edgecolor="navy", linewidth=1.1
    )
    _plot_if_nonempty(
        pa_m[pa_m["Type"] == "Biological Corridor"],
        ax=ax, color="none", edgecolor="steelblue", linewidth=0.8, linestyle="--"
    )
    _plot_if_nonempty(dzg, ax=ax, color="none", edgecolor="#666", linewidth=0.5)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        ax.annotate(
            row["dzongkhag"][:4],
            xy=(c.x, c.y),
            ha="center",
            va="center",
            fontsize=4.5,
            color="#333",
        )
    inside = zone_df[zone_df["Zone"] == "Inside PA"].iloc[0]
    outside = zone_df[zone_df["Zone"] == "Outside PA"].iloc[0]
    ax.text(
        0.02,
        0.95,
        f"Inside PA:  {inside['C_density_2020_tC_ha']:.0f} tC/ha  |  {inside['Carbon_2020_MtC']:.0f} MtC\n"
        f"Outside PA: {outside['C_density_2020_tC_ha']:.0f} tC/ha  |  {outside['Carbon_2020_MtC']:.0f} MtC",
        transform=ax.transAxes,
        fontsize=8,
        va="top",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8),
    )
    ax.legend(
        handles=[
            mpatches.Patch(
                facecolor="steelblue", alpha=0.4, edgecolor="navy", label="Protected Areas"
            ),
            mpatches.Patch(facecolor="#f1f8e9", edgecolor="#666", label="Non-Protected Areas"),
        ],
        loc="lower left",
        fontsize=8,
    )
    _bhutan_extent(ax, dzg)
    ax.set_title(
        "Protected vs Non-Protected Forest Carbon \u2014 Bhutan", fontsize=11, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ─────────────────────────────────────────────────────────────────────────────
# RASTER MAP HELPERS
# ─────────────────────────────────────────────────────────────────────────────


def _show_raster(
    raster_path: Path,
    dzg: gpd.GeoDataFrame,
    out: Path,
    title: str,
    cmap: str,
    unit_label: str,
    vmin: float | None = None,
    vmax: float | None = None,
    center_zero: bool = False,
) -> None:
    """Read a GeoTIFF (EPSG:4326 assumed) and save a map PNG with Dzongkhag overlay."""
    with rio.open(raster_path) as src:
        data = src.read(1).astype(float)
        nd = src.nodata
        if nd is not None:
            try:
                if not np.isnan(float(nd)):
                    data[data == nd] = np.nan
            except (ValueError, TypeError):
                pass
        data[data <= -9990] = np.nan
        b = src.bounds
        extent = (b.left, b.right, b.bottom, b.top)

    finite = data[np.isfinite(data)]
    if len(finite) == 0:
        LOGGER.warning("_show_raster: all-NaN raster %s — skipping", raster_path.name)
        return
    if vmin is None:
        vmin = float(np.nanpercentile(finite, 2))
    if vmax is None:
        vmax = float(np.nanpercentile(finite, 98))
    if center_zero:
        absmax = max(abs(vmin), abs(vmax))
        vmin, vmax = -absmax, absmax

    fig, ax = plt.subplots(figsize=(12, 5))
    im = ax.imshow(
        data,
        extent=extent,
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        origin="upper",
        aspect="auto",
        interpolation="none",
    )
    dzg.plot(ax=ax, color="none", edgecolor="#555", linewidth=0.5)
    fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01, shrink=0.8).set_label(unit_label, fontsize=9)
    _bhutan_extent(ax, dzg)
    ax.set_title(title, fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _show_raster_diff(
    path_a: Path,
    path_b: Path,
    dzg: gpd.GeoDataFrame,
    out: Path,
    title: str,
    unit_label: str,
    cmap: str = "RdYlGn",
) -> None:
    """Compute (B − A) and display as a diverging raster map."""

    def _read(p: Path):
        with rio.open(p) as src:
            d = src.read(1).astype(float)
            nd = src.nodata
            if nd is not None:
                try:
                    if not np.isnan(float(nd)):
                        d[d == nd] = np.nan
                except (ValueError, TypeError):
                    pass
            d[d <= -9990] = np.nan
            b = src.bounds
            return d, [b.left, b.right, b.bottom, b.top]

    da, extent = _read(path_a)
    db, _ = _read(path_b)
    if da.shape != db.shape:
        LOGGER.warning("_show_raster_diff: shape mismatch %s vs %s — skipping", da.shape, db.shape)
        return
    diff = db - da
    diff[~np.isfinite(diff)] = np.nan
    finite = diff[np.isfinite(diff)]
    if len(finite) == 0:
        return
    absmax = float(np.nanpercentile(np.abs(finite), 98))

    fig, ax = plt.subplots(figsize=(12, 5))
    im = ax.imshow(
        diff,
        extent=extent,
        cmap=cmap,
        vmin=-absmax,
        vmax=absmax,
        origin="upper",
        aspect="auto",
        interpolation="none",
    )
    dzg.plot(ax=ax, color="none", edgecolor="#555", linewidth=0.5)
    fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01, shrink=0.8).set_label(unit_label, fontsize=9)
    _bhutan_extent(ax, dzg)
    ax.set_title(title, fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ── raster map wrappers (one per output) ─────────────────────────────────────


def _rmap_agb_2014(agb_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(agb_path, dzg, out, "Above-Ground Biomass 2014 (Mg/ha)", "YlGn", "AGB (Mg/ha)")


def _rmap_agb_2020(agb_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(agb_path, dzg, out, "Above-Ground Biomass 2020 (Mg/ha)", "YlGn", "AGB (Mg/ha)")


def _rmap_bgb_2014(bgb_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(
        bgb_path, dzg, out, "Below-Ground Biomass Carbon 2014 (tC/ha)", "YlOrBr", "BGB (tC/ha)"
    )


def _rmap_bgb_2020(bgb_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(
        bgb_path, dzg, out, "Below-Ground Biomass Carbon 2020 (tC/ha)", "YlOrBr", "BGB (tC/ha)"
    )


def _rmap_carbon_stock_2014(carbon_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(carbon_path, dzg, out, "Total Forest Carbon Stock 2014 (tC/ha)", "YlGn", "tC/ha")


def _rmap_carbon_stock_2020(carbon_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(carbon_path, dzg, out, "Total Forest Carbon Stock 2020 (tC/ha)", "YlGn", "tC/ha")


def _rmap_carbon_change_1420(p2014: Path, p2020: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster_diff(
        p2014, p2020, dzg, out, "Carbon Stock Change 2014 → 2020 (tC/ha)", "tC/ha change", "RdYlGn"
    )


def _rmap_carbon_change_2024(p2020: Path, p2024: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster_diff(
        p2020, p2024, dzg, out, "Carbon Stock Change 2020 → 2024 (tC/ha)", "tC/ha change", "RdYlGn"
    )


def _rmap_litter(litter_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(litter_path, dzg, out, "Litter Carbon Pool (tC/ha)", "YlOrBr", "Litter C (tC/ha)")


def _rmap_deadwood(dwood_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(
        dwood_path, dzg, out, "Deadwood (CWD) Carbon Pool (tC/ha)", "Oranges", "CWD C (tC/ha)"
    )


def _rmap_carbon_p05(p05_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(
        p05_path,
        dzg,
        out,
        "Carbon Stock — 5th Percentile Uncertainty (P05, tC/ha)",
        "Blues",
        "P05 Carbon (tC/ha)",
    )


def _rmap_carbon_p95(p95_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    _show_raster(
        p95_path,
        dzg,
        out,
        "Carbon Stock — 95th Percentile Uncertainty (P95, tC/ha)",
        "Greens",
        "P95 Carbon (tC/ha)",
    )


def _rmap_soc_uncertainty_width(
    q05_path: Path, q95_path: Path, dzg: gpd.GeoDataFrame, out: Path
) -> None:
    """SOC uncertainty width = Q95 − Q05 per pixel."""

    def _read(p: Path):
        with rio.open(p) as src:
            d = src.read(1).astype(float)
            nd = src.nodata
            if nd is not None:
                try:
                    if not np.isnan(float(nd)):
                        d[d == nd] = np.nan
                except (ValueError, TypeError):
                    pass
            d[d <= -9990] = np.nan
            b = src.bounds
            return d, [b.left, b.right, b.bottom, b.top]

    q05, extent = _read(q05_path)
    q95, _ = _read(q95_path)
    if q05.shape != q95.shape:
        return
    width = q95 - q05
    width[~np.isfinite(width)] = np.nan
    width[width < 0] = np.nan
    finite = width[np.isfinite(width)]
    if len(finite) == 0:
        return
    vmax = float(np.nanpercentile(finite, 98))

    fig, ax = plt.subplots(figsize=(12, 5))
    im = ax.imshow(
        width,
        extent=extent,
        cmap="YlOrRd",
        vmin=0,
        vmax=vmax,
        origin="upper",
        aspect="auto",
        interpolation="none",
    )
    dzg.plot(ax=ax, color="none", edgecolor="#555", linewidth=0.5)
    fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01, shrink=0.8).set_label(
        "90% CI Width (tC/ha)", fontsize=9
    )
    _bhutan_extent(ax, dzg)
    ax.set_title("SOC Uncertainty Width (Q95 − Q05, tC/ha)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _rmap_npp_pvalue(npp_path: Path, dzg: gpd.GeoDataFrame, out: Path) -> None:
    """NPP Mann-Kendall p-value map (low = significant trend)."""
    _show_raster(
        npp_path,
        dzg,
        out,
        "NPP Mann-Kendall Trend Significance (2014-2024)\np < 0.05 = significant greening/browning",
        "RdYlGn_r",
        "p-value",
        vmin=0.0,
        vmax=1.0,
    )


def _map_validation_residuals_spatial(
    val_pts: pd.DataFrame, dzg: gpd.GeoDataFrame, out: Path
) -> None:
    """Scatter map of AGB validation residuals at NFI plot locations."""
    vp = val_pts.copy()
    vp["residual"] = vp["AGB"] - vp["AGB_predicted"]
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg.plot(ax=ax, color="#f1f8e9", edgecolor="#888", linewidth=0.5)
    absmax = float(vp["residual"].abs().quantile(0.95))
    sc = ax.scatter(
        vp["longitude"],
        vp["latitude"],
        c=vp["residual"],
        cmap="RdYlGn",
        vmin=-absmax,
        vmax=absmax,
        s=60,
        zorder=5,
        edgecolors="#333",
        linewidths=0.4,
    )
    fig.colorbar(sc, ax=ax, fraction=0.025, pad=0.01, shrink=0.8).set_label(
        "AGB Residual (Mg/ha)", fontsize=9
    )
    _bhutan_extent(ax, dzg)
    ax.set_title(
        "Spatial Distribution of AGB Validation Residuals (NFI Plots)",
        fontsize=12,
        fontweight="bold",
    )
    n_pos = int((vp["residual"] > 0).sum())
    n_neg = int((vp["residual"] < 0).sum())
    ax.text(
        0.02,
        0.07,
        f"Over-estimated: {n_pos} plots   Under-estimated: {n_neg} plots",
        transform=ax.transAxes,
        fontsize=8,
        bbox=dict(boxstyle="round", facecolor="white", alpha=0.8),
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_dzongkhag_seqrate(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    """Choropleth of net carbon sequestration rate by Dzongkhag (tC/ha/yr)."""
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(
        column="Seq_rate_tC_ha_yr",
        ax=ax,
        cmap="YlGn",
        legend=False,
        edgecolor="white",
        linewidth=0.6,
        missing_kwds={"color": "lightgrey"},
    )
    vmin_s = float(dzg_m["Seq_rate_tC_ha_yr"].min())
    vmax_s = float(dzg_m["Seq_rate_tC_ha_yr"].max())
    sm = ScalarMappable(cmap="YlGn", norm=Normalize(vmin=vmin_s, vmax=vmax_s))
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label("Seq. Rate (tC/ha/yr)", fontsize=9)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        val = row.get("Seq_rate_tC_ha_yr") if hasattr(row, "get") else None
        if val is None:
            val = getattr(row, "Seq_rate_tC_ha_yr", None)
        if val is not None and pd.notna(val):
            dz_name = (
                row.get("dzongkhag", "") if hasattr(row, "get") else getattr(row, "dzongkhag", "")
            )
            ax.annotate(
                f"{str(dz_name)[:5]}\n{float(val):.2f}",
                xy=(c.x, c.y),
                ha="center",
                va="center",
                fontsize=5.0,
            )
    _bhutan_extent(ax, dzg)
    ax.set_title(
        "Net Carbon Sequestration Rate by Dzongkhag (tC/ha/yr, 2014–2024)",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ─────────────────────────────────────────────────────────────────────────────
# ADDITIONAL CHARTS
# ─────────────────────────────────────────────────────────────────────────────


def _fig_validation_obs_pred_facet(val_pts: pd.DataFrame, out: Path) -> None:
    """Faceted observed vs predicted AGB scatter by forest type."""
    forest_types = sorted([ft for ft in val_pts["Forest_Type"].unique() if ft != "Non Forest"])
    ncols = 4
    nrows = (len(forest_types) + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(14, 3.5 * nrows))
    axes_flat = np.array(axes).flatten()
    max_val = max(val_pts["AGB"].max(), val_pts["AGB_predicted"].max()) * 1.05
    for i, ft in enumerate(forest_types):
        ax = axes_flat[i]
        sub = val_pts[val_pts["Forest_Type"] == ft]
        ax.scatter(
            sub["AGB"],
            sub["AGB_predicted"],
            s=30,
            alpha=0.7,
            color="#4caf50",
            edgecolors="#1b5e20",
            linewidths=0.4,
        )
        ax.plot([0, max_val], [0, max_val], "r--", linewidth=1, alpha=0.7)
        ax.set_xlim(0, max_val)
        ax.set_ylim(0, max_val)
        ax.set_title(ft[:25], fontsize=8, fontweight="bold")
        ax.set_xlabel("Observed (Mg/ha)", fontsize=7)
        ax.set_ylabel("Predicted (Mg/ha)", fontsize=7)
        ax.tick_params(labelsize=7)
        if len(sub) > 1:
            corr = (
                float(sub["AGB"].corr(sub["AGB_predicted"]))
                if _has_numeric_variation(sub["AGB"])
                and _has_numeric_variation(sub["AGB_predicted"])
                else float("nan")
            )
            ax.text(
                0.97,
                0.05,
                f"n={len(sub)}\nr={corr:.2f}",
                transform=ax.transAxes,
                ha="right",
                fontsize=7,
                bbox=dict(boxstyle="round", facecolor="white", alpha=0.7),
            )
    for j in range(len(forest_types), len(axes_flat)):
        axes_flat[j].set_visible(False)
    plt.suptitle("Observed vs Predicted AGB by Forest Type", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_validation_mbe_elevation(val_e: pd.DataFrame, out: Path) -> None:
    """MBE by elevation band for AGB and BGB."""
    agb_e = val_e[val_e["Pool"] == "AGB"].copy()
    bgb_e = val_e[val_e["Pool"] == "BGB"].copy()
    x = np.arange(len(agb_e))
    w = 0.35
    fig, ax = plt.subplots(figsize=(10, 5))
    bars1 = ax.bar(
        x - w / 2, agb_e["MBE"], width=w, color="#4caf50", label="AGB MBE", edgecolor="white"
    )
    bars2 = ax.bar(
        x + w / 2, bgb_e["MBE"].values, width=w, color="#2196f3", label="BGB MBE", edgecolor="white"
    )
    ax.axhline(0, color="black", linewidth=1)
    ax.set_xticks(x)
    ax.set_xticklabels(agb_e["Elevation_Band"], fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("MBE (Mg/ha)", fontsize=10)
    ax.set_title(
        "Validation Mean Bias Error by Elevation Band\n(positive = over-estimate)",
        fontsize=11,
        fontweight="bold",
    )
    ax.legend(fontsize=9)
    for bar in [*bars1, *bars2]:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h + (2 if h >= 0 else -6),
            f"{h:+.0f}",
            ha="center",
            fontsize=7,
        )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_residuals_analysis(val_pts: pd.DataFrame, out: Path) -> None:
    """Histogram and Q-Q plot of AGB validation residuals."""
    from scipy import stats as sp_stats

    residuals = val_pts["AGB"] - val_pts["AGB_predicted"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    axes[0].hist(residuals, bins=20, color="#4caf50", edgecolor="white", alpha=0.8)
    axes[0].axvline(0, color="red", linestyle="--", linewidth=1.5, label="Zero bias")
    axes[0].axvline(
        residuals.mean(),
        color="navy",
        linestyle="-.",
        linewidth=1.5,
        label=f"Mean = {residuals.mean():.1f}",
    )
    axes[0].set_xlabel("AGB Residual (Mg/ha)", fontsize=10)
    axes[0].set_ylabel("Count", fontsize=10)
    axes[0].set_title("Distribution of AGB Residuals", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=9)
    axes[0].text(
        0.97,
        0.97,
        f"Mean={residuals.mean():.1f}\nSD={residuals.std():.1f}",
        transform=axes[0].transAxes,
        ha="right",
        va="top",
        fontsize=8,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    (theoretical, sample), (slope, intercept, _r) = sp_stats.probplot(residuals, dist="norm")
    axes[1].scatter(theoretical, sample, s=25, alpha=0.7, color="#4caf50", zorder=5)
    fit_x = np.array([theoretical.min(), theoretical.max()])
    axes[1].plot(fit_x, slope * fit_x + intercept, "r--", linewidth=1.5)
    axes[1].set_xlabel("Theoretical Quantiles", fontsize=10)
    axes[1].set_ylabel("Sample Quantiles (Mg/ha)", fontsize=10)
    axes[1].set_title("Normal Q-Q Plot of AGB Residuals", fontsize=11, fontweight="bold")
    plt.suptitle(
        "AGB Validation Residual Analysis (n=62 NFI plots)", fontsize=12, fontweight="bold"
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_carbon_flux_waterfall(ncs: pd.DataFrame, out: Path) -> None:
    """Waterfall chart of NFI-scaled carbon stock changes."""
    years = ncs["Year"].tolist()
    stocks = ncs["NFI_area_scaled_Carbon_MtC"].tolist()
    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar(0, stocks[0], color="#4caf50", edgecolor="white", linewidth=0.8)
    for i in range(1, len(years)):
        delta = stocks[i] - stocks[i - 1]
        bottom = min(stocks[i - 1], stocks[i])
        ax.bar(
            i,
            abs(delta),
            bottom=bottom,
            color="#ef5350" if delta < 0 else "#1b5e20",
            edgecolor="white",
        )
        ax.plot([i - 0.4, i + 0.4], [stocks[i], stocks[i]], "k--", linewidth=0.8, alpha=0.6)
    for i, (_yr, val) in enumerate(zip(years, stocks, strict=False)):
        ax.text(i, val + 3, f"{val:.0f} MtC", ha="center", fontsize=9, fontweight="bold")
    for i in range(1, len(years)):
        delta = stocks[i] - stocks[i - 1]
        pct = delta / stocks[i - 1] * 100
        mid = (stocks[i - 1] + stocks[i]) / 2
        ax.text(
            i,
            mid,
            f"Δ {delta:+.0f}\n({pct:+.1f}%)",
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold",
            color="white" if abs(delta) > 10 else "black",
        )
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels([str(y) for y in years], fontsize=10)
    ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
    ax.set_title(
        "Forest Carbon Stock Waterfall — NFI-Scaled Estimates", fontsize=12, fontweight="bold"
    )
    ax.set_ylim(0, max(stocks) * 1.25)
    ax.legend(
        handles=[
            mpatches.Patch(color="#1b5e20", label="Carbon Gain"),
            mpatches.Patch(color="#ef5350", label="Carbon Loss"),
        ],
        fontsize=9,
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_carbon_change_elevation_twoperiod(elev: pd.DataFrame, out: Path) -> None:
    """Carbon change by elevation band for two periods (2014→2020 and 2020→2024)."""
    band_order = ["0-1000m", "1000-2000m", "2000-3000m", "3000-4000m", ">4000m"]
    bands = [b for b in band_order if b in elev["Elevation_Band"].values]
    changes_1, changes_2 = [], []
    for b in bands:
        sub = elev[elev["Elevation_Band"] == b].sort_values("Year")
        y14 = sub[sub["Year"] == 2014]["Total_Carbon_Stock_MtC"].values[0]
        y20 = sub[sub["Year"] == 2020]["Total_Carbon_Stock_MtC"].values[0]
        y24 = sub[sub["Year"] == 2024]["Total_Carbon_Stock_MtC"].values[0]
        changes_1.append(y20 - y14)
        changes_2.append(y24 - y20)
    x = np.arange(len(bands))
    w = 0.38
    fig, ax = plt.subplots(figsize=(10, 5))
    bars1 = ax.bar(
        x - w / 2,
        changes_1,
        width=w,
        color=["#ef5350" if c < 0 else "#43a047" for c in changes_1],
        edgecolor="white",
        label="2014→2020",
    )
    bars2 = ax.bar(
        x + w / 2,
        changes_2,
        width=w,
        color=["#ef9a9a" if c < 0 else "#a5d6a7" for c in changes_2],
        edgecolor="white",
        label="2020→2024",
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(bands, fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("Carbon Stock Change (MtC)", fontsize=10)
    ax.set_title(
        "Carbon Stock Change by Elevation Band — Two Time Periods", fontsize=12, fontweight="bold"
    )
    ax.legend(fontsize=9)
    for bar, val in zip([*bars1, *bars2], [*changes_1, *changes_2], strict=False):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + (0.5 if val >= 0 else -2),
            f"{val:+.1f}",
            ha="center",
            fontsize=7,
            fontweight="bold",
        )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_annual_carbon_balance(ncs: pd.DataFrame, out: Path) -> None:
    """Annual net carbon balance rate from national carbon stock changes."""
    years = ncs["Year"].tolist()
    stocks = ncs["NFI_area_scaled_Carbon_MtC"].tolist()
    nfi_area = 2.677
    periods, rates_ha, rates_co2 = [], [], []
    for i in range(1, len(years)):
        dy = years[i] - years[i - 1]
        delta = stocks[i] - stocks[i - 1]
        rates_ha.append((delta / dy) / nfi_area)
        rates_co2.append(delta / dy * 3.67)
        periods.append(f"{years[i - 1]}–{years[i]}")
    x = np.arange(len(periods))
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].bar(
        x, rates_ha, color=["#43a047" if r > 0 else "#ef5350" for r in rates_ha], edgecolor="white"
    )
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(periods, fontsize=9)
    axes[0].set_ylabel("Net Sequestration (tC/ha/yr)", fontsize=10)
    axes[0].set_title("Annual Carbon Balance per Hectare", fontsize=11, fontweight="bold")
    for i, r in enumerate(rates_ha):
        axes[0].text(
            i,
            r + (0.05 if r > 0 else -0.2),
            f"{r:+.2f}",
            ha="center",
            fontsize=10,
            fontweight="bold",
        )
    axes[1].bar(
        x,
        rates_co2,
        color=["#43a047" if r > 0 else "#ef5350" for r in rates_co2],
        edgecolor="white",
    )
    axes[1].axhline(0, color="black", linewidth=0.8)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(periods, fontsize=9)
    axes[1].set_ylabel("Net CO\u2082 Flux (MtCO\u2082/yr)", fontsize=10)
    axes[1].set_title("Annual CO\u2082 Equivalent Flux", fontsize=11, fontweight="bold")
    for i, r in enumerate(rates_co2):
        axes[1].text(
            i, r + (0.5 if r > 0 else -2), f"{r:+.1f}", ha="center", fontsize=10, fontweight="bold"
        )
    plt.suptitle("Bhutan Forest Annual Carbon Balance (NFI-Scaled)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_agb_by_forest_type(val_pts: pd.DataFrame, out: Path) -> None:
    """Box plot of observed AGB by forest type from NFI field plots."""
    fts = [ft for ft in val_pts["Forest_Type"].unique() if ft != "Non Forest"]
    data_by_ft = {
        ft: val_pts[val_pts["Forest_Type"] == ft]["AGB"].values
        for ft in fts
        if len(val_pts[val_pts["Forest_Type"] == ft]) > 0
    }
    sorted_ft = sorted(data_by_ft, key=lambda k: np.median(data_by_ft[k]), reverse=True)
    fig, ax = plt.subplots(figsize=(12, 6))
    bp = ax.boxplot(
        [data_by_ft[ft] for ft in sorted_ft],
        orientation="vertical",
        patch_artist=True,
        medianprops=dict(color="red", linewidth=2),
    )
    for patch, color in zip(
        bp["boxes"],
        colormaps["YlGn"](np.linspace(0.3, 0.9, len(sorted_ft))),
        strict=False,
    ):
        patch.set_facecolor(color)
    ax.set_xticks(range(1, len(sorted_ft) + 1))
    ax.set_xticklabels(sorted_ft, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("AGB (Mg/ha)", fontsize=10)
    ax.set_title(
        "AGB Distribution by Forest Type — NFI Field Plots", fontsize=11, fontweight="bold"
    )
    for i, ft in enumerate(sorted_ft):
        ax.text(i + 1, max(data_by_ft[ft]) + 5, f"n={len(data_by_ft[ft])}", ha="center", fontsize=7)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_gcm_spread(
    proj: pd.DataFrame, out: Path, baseline: float | None = None, n_gcm: int | None = None
) -> None:
    """GCM spread (mean ± 1 SD) by SSP across projection periods."""
    _bl = (
        baseline
        if baseline is not None
        else float(
            (proj["mean_agb_Mgha"] - proj["mean_agb_change_Mgha"]).mean()
            if {"mean_agb_Mgha", "mean_agb_change_Mgha"}.issubset(proj.columns)
            else 60.3
        )
    )
    _gcm_str = f"{n_gcm} GCMs" if n_gcm is not None else "GCM ensemble"
    ssps = _ordered_projection_ssps(proj)
    periods = _ordered_projection_periods(proj)
    if not ssps or not periods:
        raise ValueError("projection summary must contain at least one SSP and period")

    fig, axes = plt.subplots(1, len(periods), figsize=(14, 5), sharey=True)
    if len(periods) == 1:
        axes = np.array([axes])
    x = np.arange(len(ssps))
    for j, period in enumerate(periods):
        ax = axes[j]
        sub = proj[proj["period"] == period]
        means = [
            sub[sub["ssp"] == s]["mean_agb_Mgha"].values[0] if len(sub[sub["ssp"] == s]) else np.nan
            for s in ssps
        ]
        sds = [
            sub[sub["ssp"] == s]["sd_agb_Mgha"].values[0] if len(sub[sub["ssp"] == s]) else np.nan
            for s in ssps
        ]
        bars = ax.bar(
            x, means, width=0.6, color=[SSP_COLORS[s] for s in ssps], edgecolor="white", alpha=0.85
        )
        ax.errorbar(x, means, yerr=sds, fmt="none", color="black", capsize=5, linewidth=1.5)
        ax.axhline(_bl, color="grey", linestyle=":", alpha=0.7)
        ax.set_xticks(x)
        ax.set_xticklabels([SSP_LABELS[s] for s in ssps], rotation=20, ha="right", fontsize=8)
        ax.set_title(period, fontsize=10, fontweight="bold")
        if j == 0:
            ax.set_ylabel("Mean AGB (Mg/ha)", fontsize=9)
        for bar, m_v, sd_v in zip(bars, means, sds, strict=False):
            if not np.isnan(m_v):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    m_v + sd_v + 0.5,
                    f"{m_v:.1f}±{sd_v:.1f}",
                    ha="center",
                    fontsize=6.5,
                )
    plt.suptitle(
        f"GCM Uncertainty Spread in AGB Projections (mean \u00b1 1 SD, {_gcm_str})",
        fontsize=12,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_agb_change_novel_scatter(proj: pd.DataFrame, out: Path) -> None:
    """Scatter: mean AGB change vs % novel climate, by SSP and period."""
    fig, ax = plt.subplots(figsize=(9, 6))
    for ssp in ["ssp126", "ssp245", "ssp370", "ssp585"]:
        sub = proj[proj["ssp"] == ssp].sort_values("horizon_year")
        ax.scatter(
            sub["pct_novel_climate"],
            sub["mean_agb_change_Mgha"],
            c=SSP_COLORS[ssp],
            s=90,
            label=SSP_LABELS[ssp],
            zorder=5,
            edgecolors="white",
            linewidths=0.5,
        )
        for _, row in sub.iterrows():
            ax.annotate(
                row["period"],
                (row["pct_novel_climate"], row["mean_agb_change_Mgha"]),
                textcoords="offset points",
                xytext=(4, 3),
                fontsize=6,
                color=SSP_COLORS[ssp],
            )
    ax.axhline(0, color="black", linewidth=0.8, linestyle="--", alpha=0.5)
    ax.axvline(10, color="grey", linewidth=0.8, linestyle=":", alpha=0.5)
    ax.set_xlabel("Novel Climate Fraction (%)", fontsize=10)
    ax.set_ylabel("Mean AGB Change from 2020 Baseline (Mg/ha)", fontsize=10)
    ax.set_title(
        "AGB Change vs Novel Climate Fraction\n(Each point = SSP \u00d7 Time Period)",
        fontsize=11,
        fontweight="bold",
    )
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_alpha_ci(alpha_df: pd.DataFrame, out: Path) -> None:
    """Bias correction alpha coefficient with 95% confidence interval."""
    row = alpha_df.iloc[0]
    alpha = float(row["alpha"])
    ci_lo = float(row["alpha_ci_low_95"])
    ci_hi = float(row["alpha_ci_high_95"])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(
        ["Ensemble \u03b1"],
        [alpha],
        xerr=[[alpha - ci_lo], [ci_hi - alpha]],
        color="#4caf50",
        edgecolor="white",
        height=0.4,
        capsize=10,
        error_kw=dict(elinewidth=2, capthick=2, ecolor="black"),
    )
    ax.axvline(0, color="red", linestyle="--", linewidth=1.5, label="No bias (\u03b1 = 0)")
    ax.set_xlabel("Alpha Coefficient (pixel-level bias correction)", fontsize=10)
    ax.set_title(
        "AGB Ensemble Bias Correction Coefficient\n(95% Confidence Interval from 157k calibration pixels)",
        fontsize=11,
        fontweight="bold",
    )
    ax.text(
        0.97,
        0.85,
        f"\u03b1 = {alpha:.3f}\n95% CI: [{ci_lo:.3f}, {ci_hi:.3f}]\nRMSE = {float(row['rmse']):.3f}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8),
    )
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_carbon_density_distribution(dz_df: pd.DataFrame, out: Path) -> None:
    """Histogram and scatter of carbon density across Dzongkhags."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].hist(
        dz_df["C_density_2020_tC_ha"], bins=10, color="#4caf50", edgecolor="white", alpha=0.8
    )
    axes[0].axvline(
        dz_df["C_density_2020_tC_ha"].mean(),
        color="red",
        linestyle="--",
        label=f"Mean = {dz_df['C_density_2020_tC_ha'].mean():.0f} tC/ha",
    )
    axes[0].axvline(
        dz_df["C_density_2020_tC_ha"].median(),
        color="navy",
        linestyle="-.",
        label=f"Median = {dz_df['C_density_2020_tC_ha'].median():.0f} tC/ha",
    )
    axes[0].set_xlabel("Carbon Density (tC/ha)", fontsize=10)
    axes[0].set_ylabel("Number of Dzongkhags", fontsize=10)
    axes[0].set_title(
        "Distribution of Carbon Density\nAcross 20 Dzongkhags (2020)",
        fontsize=11,
        fontweight="bold",
    )
    axes[0].legend(fontsize=9)
    sc = axes[1].scatter(
        dz_df["Area_Mha"] * 100,
        dz_df["Carbon_2020_MtC"],
        c=dz_df["C_density_2020_tC_ha"],
        cmap="YlGn",
        s=80,
        edgecolors="#333",
        linewidths=0.5,
        zorder=5,
    )
    fig.colorbar(sc, ax=axes[1], fraction=0.04).set_label("C Density (tC/ha)", fontsize=8)
    for _, row in dz_df.iterrows():
        axes[1].annotate(
            row["Dzongkhag"][:5],
            (row["Area_Mha"] * 100, row["Carbon_2020_MtC"]),
            textcoords="offset points",
            xytext=(3, 2),
            fontsize=6,
        )
    axes[1].set_xlabel("Dzongkhag Forest Area (kha)", fontsize=10)
    axes[1].set_ylabel("Carbon Stock 2020 (MtC)", fontsize=10)
    axes[1].set_title(
        "Dzongkhag Forest Area vs Carbon Stock\n(colour = carbon density 2020)",
        fontsize=11,
        fontweight="bold",
    )
    plt.suptitle("Carbon Density Distribution Across Dzongkhags", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ─────────────────────────────────────────────────────────────────────────────
# STAGE ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────


def run(config: AppConfig, context: RunContext, state: dict) -> None:  # noqa: ARG001
    """Generate all scientific figures and spatial maps."""
    LOGGER.info("Running figures")
    t = context.tables_dir
    f = context.figures_dir
    m = context.maps_dir

    # ── load tables ──────────────────────────────────────────────────────────
    def _load(name: str) -> pd.DataFrame | None:
        p = t / name
        if not p.exists():
            LOGGER.warning("figures: table not found, skipping dependent plots: %s", name)
            return None
        return pd.read_csv(p)

    proj = _load("projection_summary.csv")
    elev = _load("carbon_by_elevation_band.csv")
    ncs = _load("national_carbon_stock_summary.csv")
    soc_ft = _load("soc_summary_by_forest_type.csv")
    soc_el = _load("soc_summary_by_elevation.csv")
    unc_d = _load("uncertainty_decomposition.csv")
    unc_s = _load("uncertainty_summary.csv")
    val_e = _load("validation_by_elevation_band.csv")
    val_m = _load("validation_metrics_summary.csv")
    npp = _load("national_average_npp.csv")
    dist = _load("disturbance_summary.csv")
    cv_cl = _load("climate_cv_summary.csv")
    rf_cv = _load("rf_model_cv_folds.csv")
    dz_df = _load("dzongkhag_carbon_analysis.csv")
    pa_df = _load("protected_area_carbon_analysis.csv")
    zone_df = _load("pa_vs_nonpa_carbon_summary.csv")
    alpha_df = _load("alpha_coefficient.csv")
    val_pts = _load("validation_points_with_predictions.csv")
    dzg, pa_shp = _load_spatial(config)

    if dz_df is None or pa_df is None or zone_df is None:
        derived_dz_df, derived_pa_df, derived_zone_df = _derive_regional_carbon_tables(
            config, context, dzg, pa_shp
        )
        if dz_df is None:
            dz_df = derived_dz_df
        if pa_df is None:
            pa_df = derived_pa_df
        if zone_df is None:
            zone_df = derived_zone_df

    # Derive data-driven baseline AGB and GCM count from projection summary
    _baseline_agb: float | None = None
    _n_gcm: int | None = None
    if proj is not None:
        if {"mean_agb_Mgha", "mean_agb_change_Mgha"}.issubset(proj.columns):
            _baseline_agb = float((proj["mean_agb_Mgha"] - proj["mean_agb_change_Mgha"]).mean())
        if "n_gcm" in proj.columns:
            _n_gcm = int(proj["n_gcm"].iloc[0])

    # ── charts (original + new) ───────────────────────────────────────────────
    charts = [
        # ── original charts ──────────────────────────────────────────────────
        (
            "Climate_SSP_Trajectories.png",
            proj is not None,
            lambda: _fig_climate_ssp(
                proj, f / "Climate_SSP_Trajectories.png", baseline=_baseline_agb, n_gcm=_n_gcm
            ),
            "CMIP6 SSP AGB trajectories with novel-climate fraction",
        ),
        (
            "National_Carbon_Stock_Temporal.png",
            ncs is not None,
            lambda: _fig_national_carbon(ncs, f / "National_Carbon_Stock_Temporal.png"),
            "National carbon stock 2014/2020/2024 RS vs NFI-scaled",
        ),
        (
            "Carbon_by_Elevation_Band.png",
            elev is not None,
            lambda: _fig_elevation_carbon(elev, f / "Carbon_by_Elevation_Band.png"),
            "Carbon stock by elevation band — 2014, 2020, 2024",
        ),
        (
            "Carbon_Pool_Budget.png",
            ncs is not None,
            lambda: _fig_pool_budget(ncs, f / "Carbon_Pool_Budget.png"),
            "Forest carbon pool budget vs NFI reference",
        ),
        (
            "SOC_by_Forest_Type.png",
            soc_ft is not None,
            lambda: _fig_soc_forest_type(soc_ft, f / "SOC_by_Forest_Type.png"),
            "Soil organic carbon by forest type (0-30cm, 0-100cm)",
        ),
        (
            "SOC_by_Elevation.png",
            soc_el is not None,
            lambda: _fig_soc_elevation(soc_el, f / "SOC_by_Elevation.png"),
            "Soil organic carbon by elevation band",
        ),
        (
            "Uncertainty_Decomposition.png",
            unc_d is not None and unc_s is not None,
            lambda: _fig_uncertainty(unc_d, unc_s, f / "Uncertainty_Decomposition.png"),
            "Monte Carlo uncertainty decomposition — SOC dominates (97.4%)",
        ),
        (
            "Validation_Performance.png",
            val_e is not None and val_m is not None,
            lambda: _fig_validation(val_e, val_m, f / "Validation_Performance.png"),
            "Validation RMSE by elevation band and forest type",
        ),
        (
            "NPP_Anomaly_Trend.png",
            npp is not None,
            lambda: _fig_npp_anomaly(npp, f / "NPP_Anomaly_Trend.png"),
            "Annual NPP anomaly and trend 2014-2024",
        ),
        (
            "Disturbance_Carbon_Budget.png",
            dist is not None,
            lambda: _fig_disturbance(dist, f / "Disturbance_Carbon_Budget.png"),
            "Disturbance and dead organic matter carbon budget",
        ),
        (
            "Spatial_CV_Performance.png",
            rf_cv is not None and cv_cl is not None,
            lambda: _fig_spatial_cv(rf_cv, cv_cl, f / "Spatial_CV_Performance.png"),
            "Spatial block CV performance — ensemble RF and climate RF",
        ),
        (
            "Climate_Scenario_Heatmap.png",
            proj is not None,
            lambda: _fig_ssp_heatmap(proj, f / "Climate_Scenario_Heatmap.png"),
            "SSP x period heatmap: AGB change and novel climate fraction",
        ),
        (
            "Dzongkhag_Carbon_Comparison.png",
            dz_df is not None,
            lambda: _fig_dzongkhag_comparison(dz_df, f / "Dzongkhag_Carbon_Comparison.png"),
            "Carbon stock and density by Dzongkhag",
        ),
        (
            "Protected_Areas_Carbon_Stocks.png",
            pa_df is not None,
            lambda: _fig_pa_stocks(pa_df, f / "Protected_Areas_Carbon_Stocks.png"),
            "Carbon stocks in protected areas and biological corridors",
        ),
        (
            "PA_vs_NonPA_Carbon_Comparison.png",
            zone_df is not None,
            lambda: _fig_pa_comparison(zone_df, f / "PA_vs_NonPA_Carbon_Comparison.png"),
            "Protected vs non-protected area carbon comparison",
        ),
        # ── new charts ───────────────────────────────────────────────────────
        (
            "Validation_ObsPred_by_ForestType.png",
            val_pts is not None,
            lambda: _fig_validation_obs_pred_facet(
                val_pts, f / "Validation_ObsPred_by_ForestType.png"
            ),
            "Faceted observed vs predicted AGB scatter by forest type",
        ),
        (
            "Validation_MBE_by_Elevation.png",
            val_e is not None,
            lambda: _fig_validation_mbe_elevation(val_e, f / "Validation_MBE_by_Elevation.png"),
            "Mean bias error by elevation band — AGB and BGB",
        ),
        (
            "Validation_Residuals_Analysis.png",
            val_pts is not None,
            lambda: _fig_residuals_analysis(val_pts, f / "Validation_Residuals_Analysis.png"),
            "AGB residual histogram and normal Q-Q plot",
        ),
        (
            "Carbon_Flux_Waterfall.png",
            ncs is not None,
            lambda: _fig_carbon_flux_waterfall(ncs, f / "Carbon_Flux_Waterfall.png"),
            "Waterfall chart of NFI-scaled carbon stock changes",
        ),
        (
            "Carbon_Change_by_Elevation_TwoPeriod.png",
            elev is not None,
            lambda: _fig_carbon_change_elevation_twoperiod(
                elev, f / "Carbon_Change_by_Elevation_TwoPeriod.png"
            ),
            "Carbon change by elevation band for two time periods",
        ),
        (
            "Annual_Carbon_Balance.png",
            ncs is not None,
            lambda: _fig_annual_carbon_balance(ncs, f / "Annual_Carbon_Balance.png"),
            "Annual net carbon balance rate (tC/ha/yr and MtCO2/yr)",
        ),
        (
            "AGB_Distribution_by_Forest_Type.png",
            val_pts is not None,
            lambda: _fig_agb_by_forest_type(val_pts, f / "AGB_Distribution_by_Forest_Type.png"),
            "Box plot of observed AGB by forest type from NFI plots",
        ),
        (
            "GCM_Spread_by_SSP.png",
            proj is not None,
            lambda: _fig_gcm_spread(
                proj, f / "GCM_Spread_by_SSP.png", baseline=_baseline_agb, n_gcm=_n_gcm
            ),
            "GCM spread (mean ± 1 SD) by SSP across projection periods",
        ),
        (
            "AGB_Change_vs_Novel_Climate.png",
            proj is not None,
            lambda: _fig_agb_change_novel_scatter(proj, f / "AGB_Change_vs_Novel_Climate.png"),
            "Scatter: AGB change vs novel climate fraction by SSP and period",
        ),
        (
            "Alpha_Coefficient_CI.png",
            alpha_df is not None,
            lambda: _fig_alpha_ci(alpha_df, f / "Alpha_Coefficient_CI.png"),
            "AGB ensemble bias correction alpha coefficient with 95% CI",
        ),
        (
            "Carbon_Density_Distribution_Dzongkhags.png",
            dz_df is not None,
            lambda: _fig_carbon_density_distribution(
                dz_df, f / "Carbon_Density_Distribution_Dzongkhags.png"
            ),
            "Histogram and scatter of carbon density across 20 Dzongkhags",
        ),
    ]

    for fname, condition, fn, desc in charts:
        if condition:
            try:
                fn()
                _reg(context, f / fname, fname.replace(".png", ""), desc)
                LOGGER.info("figures: saved %s", fname)
            except Exception as exc:
                LOGGER.warning("figures: failed to generate %s — %s", fname, exc)
        else:
            LOGGER.warning("figures: skipping %s (required table missing)", fname)

    # ── shapefile-based spatial maps ──────────────────────────────────────────
    if dzg is None or pa_shp is None:
        LOGGER.warning("figures: shapefiles not found — skipping shapefile maps")
    else:
        is_bc = pa_shp["PA_name"].str.startswith("BC", na=False)
        parks = pa_shp[~is_bc].copy()
        bcs = pa_shp[is_bc].copy()
        bcs["join_name"] = bcs["PA_name"].str.replace(
            r"BC\s*(\d+)", r"Biological Corridor \1", regex=True
        )
        parks["join_name"] = parks["PA_name"].map(
            pa_df.set_index("PA_code")["PA_name"].to_dict() if pa_df is not None else {}
        )
        pa_all = pd.concat([parks, bcs], ignore_index=True)
        pa_m = (
            pa_all.merge(pa_df, left_on="join_name", right_on="PA_name", how="left")
            if pa_df is not None
            else pa_all
        )
        dzg_m = (
            dzg.merge(dz_df, left_on="dzongkhag", right_on="Dzongkhag", how="left")
            if dz_df is not None
            else dzg
        )

        spatial_maps = [
            (
                "Dzongkhag_Carbon_Stock_Map.png",
                dz_df is not None,
                lambda: _map_dzongkhag_stock(dzg_m, dzg, m / "Dzongkhag_Carbon_Stock_Map.png"),
                "Choropleth: carbon stock by Dzongkhag 2020",
            ),
            (
                "Dzongkhag_Carbon_Density_Map.png",
                dz_df is not None,
                lambda: _map_dzongkhag_density(dzg_m, dzg, m / "Dzongkhag_Carbon_Density_Map.png"),
                "Choropleth: carbon density (tC/ha) by Dzongkhag",
            ),
            (
                "Dzongkhag_Carbon_Change_Map.png",
                dz_df is not None,
                lambda: _map_dzongkhag_change(dzg_m, dzg, m / "Dzongkhag_Carbon_Change_Map.png"),
                "Choropleth: carbon change 2014-2024 by Dzongkhag",
            ),
            (
                "Protected_Areas_Carbon_Density_Map.png",
                pa_df is not None,
                lambda: _map_pa_density(pa_m, dzg, m / "Protected_Areas_Carbon_Density_Map.png"),
                "Protected area carbon density map",
            ),
            (
                "PA_vs_NonPA_Spatial_Map.png",
                zone_df is not None and pa_df is not None,
                lambda: _map_pa_vs_nonpa(
                    pa_shp, pa_m, dzg, dzg_m, zone_df, m / "PA_vs_NonPA_Spatial_Map.png"
                ),
                "Spatial PA vs non-PA carbon overview",
            ),
            # new shapefile-based maps
            (
                "Validation_Residuals_Map.png",
                val_pts is not None,
                lambda: _map_validation_residuals_spatial(
                    val_pts, dzg, m / "Validation_Residuals_Map.png"
                ),
                "Scatter map of AGB validation residuals at NFI plot locations",
            ),
            (
                "Dzongkhag_Sequestration_Rate_Map.png",
                dz_df is not None
                and "Seq_rate_tC_ha_yr" in (dz_df.columns if dz_df is not None else []),
                lambda: _map_dzongkhag_seqrate(
                    dzg_m, dzg, m / "Dzongkhag_Sequestration_Rate_Map.png"
                ),
                "Choropleth: net carbon sequestration rate by Dzongkhag (tC/ha/yr)",
            ),
        ]

        for fname, condition, fn, desc in spatial_maps:
            if condition:
                try:
                    fn()
                    _reg(context, m / fname, fname.replace(".png", ""), desc, ftype="figure")
                    LOGGER.info("figures: saved map %s", fname)
                except Exception as exc:
                    LOGGER.warning("figures: failed to generate map %s — %s", fname, exc)
            else:
                LOGGER.warning("figures: skipping map %s (required data missing)", fname)

    # ── raster maps (rasterio-based) ──────────────────────────────────────────
    if dzg is None:
        LOGGER.warning("figures: dzg shapefile not found — skipping raster maps")
        LOGGER.info("figures stage complete")
        return

    def _rp(*names: str) -> Path:
        """Locate a raster in context.rasters_dir or fallback output paths."""
        for name in names:
            p = context.rasters_dir / name
            if p.exists():
                return p
        # fallback: look in canonical outputs/rasters/
        for name in names:
            p = config.repo_root / "outputs" / "rasters" / name
            if p.exists():
                return p
        return context.rasters_dir / names[0]  # return anyway; caller checks .exists()

    agb_2014_tif = config.repo_root / config.rasters.agb_2014
    agb_2020_tif = config.repo_root / config.rasters.agb_2020
    bgb_2014_tif = config.repo_root / config.rasters.bgb_2014
    bgb_2020_tif = config.repo_root / config.rasters.bgb_2020
    carbon_2014 = _rp("final_carbon_products/Carbon_CO2_2014.tif")
    carbon_2020 = _rp("final_carbon_products/Carbon_CO2_2020.tif")
    carbon_2024 = _rp("final_carbon_products/Carbon_CO2_2024.tif")
    litter_tif = _rp("Litter_Carbon_tCha.tif")
    dwood_tif = _rp("DeadWood_Carbon_tCha.tif")
    p05_tif = _rp("Carbon_Total_P05_500m.tif")
    p95_tif = _rp("Carbon_Total_P95_500m.tif")
    soc_q05_tif = _rp("SOC_uncertainty_Q05_500m.tif")
    soc_q95_tif = _rp("SOC_uncertainty_Q95_500m.tif")
    npp_pval_tif = _rp(
        "final_carbon_products/NPP_Mann_Kendall_P_Value_2014-2024.tif",
        "NPP_trends/NPP_Mann_Kendall_P_Value_2014-2024.tif",
    )

    raster_maps = [
        (
            "AGB_2014_Map.png",
            agb_2014_tif.exists(),
            lambda: _rmap_agb_2014(agb_2014_tif, dzg, m / "AGB_2014_Map.png"),
            "Above-ground biomass 2014 raster map (Mg/ha)",
        ),
        (
            "AGB_2020_Map.png",
            agb_2020_tif.exists(),
            lambda: _rmap_agb_2020(agb_2020_tif, dzg, m / "AGB_2020_Map.png"),
            "Above-ground biomass 2020 raster map (Mg/ha)",
        ),
        (
            "BGB_2014_Map.png",
            bgb_2014_tif.exists(),
            lambda: _rmap_bgb_2014(bgb_2014_tif, dzg, m / "BGB_2014_Map.png"),
            "Below-ground biomass carbon 2014 raster map (tC/ha)",
        ),
        (
            "BGB_2020_Map.png",
            bgb_2020_tif.exists(),
            lambda: _rmap_bgb_2020(bgb_2020_tif, dzg, m / "BGB_2020_Map.png"),
            "Below-ground biomass carbon 2020 raster map (tC/ha)",
        ),
        (
            "Carbon_Stock_2014_Map.png",
            carbon_2014.exists(),
            lambda: _rmap_carbon_stock_2014(carbon_2014, dzg, m / "Carbon_Stock_2014_Map.png"),
            "Total forest carbon stock 2014 raster map (tC/ha)",
        ),
        (
            "Carbon_Stock_2020_Map.png",
            carbon_2020.exists(),
            lambda: _rmap_carbon_stock_2020(carbon_2020, dzg, m / "Carbon_Stock_2020_Map.png"),
            "Total forest carbon stock 2020 raster map (tC/ha)",
        ),
        (
            "Carbon_Change_2014_2020_Map.png",
            carbon_2014.exists() and carbon_2020.exists(),
            lambda: _rmap_carbon_change_1420(
                carbon_2014, carbon_2020, dzg, m / "Carbon_Change_2014_2020_Map.png"
            ),
            "Carbon stock change 2014→2020 raster map (tC/ha, diverging)",
        ),
        (
            "Carbon_Change_2020_2024_Map.png",
            carbon_2020.exists() and carbon_2024.exists(),
            lambda: _rmap_carbon_change_2024(
                carbon_2020, carbon_2024, dzg, m / "Carbon_Change_2020_2024_Map.png"
            ),
            "Carbon stock change 2020→2024 raster map (tC/ha, diverging)",
        ),
        (
            "Litter_Carbon_Map.png",
            litter_tif.exists(),
            lambda: _rmap_litter(litter_tif, dzg, m / "Litter_Carbon_Map.png"),
            "Litter carbon pool raster map (tC/ha)",
        ),
        (
            "DeadWood_Carbon_Map.png",
            dwood_tif.exists(),
            lambda: _rmap_deadwood(dwood_tif, dzg, m / "DeadWood_Carbon_Map.png"),
            "Deadwood (CWD) carbon pool raster map (tC/ha)",
        ),
        (
            "Carbon_Uncertainty_P05_Map.png",
            p05_tif.exists(),
            lambda: _rmap_carbon_p05(p05_tif, dzg, m / "Carbon_Uncertainty_P05_Map.png"),
            "Carbon stock 5th percentile (P05) uncertainty map (tC/ha)",
        ),
        (
            "Carbon_Uncertainty_P95_Map.png",
            p95_tif.exists(),
            lambda: _rmap_carbon_p95(p95_tif, dzg, m / "Carbon_Uncertainty_P95_Map.png"),
            "Carbon stock 95th percentile (P95) uncertainty map (tC/ha)",
        ),
        (
            "SOC_Uncertainty_Width_Map.png",
            soc_q05_tif.exists() and soc_q95_tif.exists(),
            lambda: _rmap_soc_uncertainty_width(
                soc_q05_tif, soc_q95_tif, dzg, m / "SOC_Uncertainty_Width_Map.png"
            ),
            "SOC uncertainty width (Q95 − Q05) raster map (tC/ha)",
        ),
        (
            "NPP_MannKendall_Pvalue_Map.png",
            npp_pval_tif.exists(),
            lambda: _rmap_npp_pvalue(npp_pval_tif, dzg, m / "NPP_MannKendall_Pvalue_Map.png"),
            "NPP Mann-Kendall trend significance (p-value) map 2014-2024",
        ),
    ]

    for fname, condition, fn, desc in raster_maps:
        if condition:
            try:
                fn()
                _reg(context, m / fname, fname.replace(".png", ""), desc, ftype="figure")
                LOGGER.info("figures: saved raster map %s", fname)
            except Exception as exc:
                LOGGER.warning("figures: failed to generate raster map %s — %s", fname, exc)
        else:
            LOGGER.warning("figures: skipping raster map %s (source raster not found)", fname)

    LOGGER.info("figures stage complete")
