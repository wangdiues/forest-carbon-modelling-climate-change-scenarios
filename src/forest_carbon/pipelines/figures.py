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
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

from ..config import AppConfig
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


def _reg(context: RunContext, path: Path, name: str, desc: str, ftype: str = "figure") -> None:
    context.register_artifact(
        name=name,
        path=path,
        stage=_STAGE,
        artifact_type=ftype,
        description=desc,
    )


def _bhutan_extent(ax: plt.Axes, dzg: gpd.GeoDataFrame, pad: float = 0.05) -> None:
    b = dzg.total_bounds
    ax.set_xlim(b[0] - pad, b[2] + pad)
    ax.set_ylim(b[1] - pad, b[3] + pad)
    ax.set_aspect("equal")
    ax.axis("off")


# ── helper: load shapefiles once ─────────────────────────────────────────────

def _load_spatial(config: AppConfig) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Return (dzongkhag GDF, PA/BC GDF) in EPSG:4326."""
    ft_path  = Path(config.vectors.forest_type)
    shp_root = ft_path.parent.parent.parent  # data/shapefiles/LandCover → data/shapefiles
    dzg_path = shp_root / "Administrative" / "Dzongkhags" / "Dzongkhag Boundary.shp"
    pa_path  = shp_root / "Administrative" / "Protected_Areas" / "PA_BC.shp"
    dzg = gpd.read_file(dzg_path).to_crs("EPSG:4326") if dzg_path.exists() else None
    pa  = gpd.read_file(pa_path).to_crs("EPSG:4326")  if pa_path.exists()  else None
    return dzg, pa


# ─────────────────────────────────────────────────────────────────────────────
# CHARTS
# ─────────────────────────────────────────────────────────────────────────────

def _fig_climate_ssp(proj: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    ax = axes[0]
    ax.axhline(60.3, color="grey", linestyle=":", alpha=0.7, label="2020 baseline (60.3 Mg/ha)")
    for ssp in ["ssp126", "ssp245", "ssp370", "ssp585"]:
        sub = proj[proj.ssp == ssp].sort_values("horizon_year")
        ax.errorbar(sub["horizon_year"], sub["mean_agb_Mgha"],
                    yerr=sub["sd_agb_Mgha"], color=SSP_COLORS[ssp],
                    marker="o", linewidth=2, markersize=6, capsize=4, label=SSP_LABELS[ssp])
    ax.set_xlabel("Period midpoint", fontsize=10)
    ax.set_ylabel("Mean AGB (Mg/ha)", fontsize=10)
    ax.set_title("Projected AGB by Climate Scenario", fontsize=11, fontweight="bold")
    ax.set_xticks([2035, 2065, 2085])
    ax.legend(fontsize=9)
    ax.set_xlim(2025, 2095)

    ax2 = axes[1]
    periods = ["2021-2050", "2051-2080", "2071-2100"]
    x = np.arange(len(periods))
    w = 0.2
    for i, ssp in enumerate(["ssp126", "ssp245", "ssp370", "ssp585"]):
        sub = proj[proj.ssp == ssp].sort_values("horizon_year")
        ax2.bar(x + i * w, sub["pct_novel_climate"].values, width=w,
                color=SSP_COLORS[ssp], label=SSP_LABELS[ssp], edgecolor="white")
    ax2.set_xticks(x + 1.5 * w)
    ax2.set_xticklabels(periods, fontsize=9)
    ax2.set_ylabel("Novel climate fraction (%)", fontsize=10)
    ax2.set_title("% Pixels Outside Training Climate Envelope (MESS)", fontsize=11, fontweight="bold")
    ax2.legend(fontsize=9)

    plt.suptitle("CMIP6 Climate Projections — Bhutan Forest AGB (10 GCMs)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_national_carbon(ncs: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    years = ncs["Year"].astype(str).tolist()
    x = np.arange(len(years))
    w = 0.35
    b1 = axes[0].bar(x - w / 2, ncs["Total_Carbon_Stock_MtC"], width=w,
                     color=["#a8d5a2", "#4caf50", "#1b5e20"], label="RS-based", edgecolor="white")
    b2 = axes[0].bar(x + w / 2, ncs["NFI_area_scaled_Carbon_MtC"], width=w,
                     color=["#b3cde3", "#6baed6", "#2171b5"], label="NFI-area scaled", edgecolor="white")
    axes[0].set_xticks(x); axes[0].set_xticklabels(years)
    axes[0].set_ylabel("Total Carbon Stock (MtC)", fontsize=10)
    axes[0].set_title("National Carbon Stock — RS vs NFI-Scaled", fontsize=11, fontweight="bold")
    axes[0].axhline(246.0, color="red", linestyle="--", alpha=0.8, label="NFI 2021 ref (246 MtC)")
    axes[0].legend(fontsize=8)
    for bar in [*b1, *b2]:
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 3,
                     f"{bar.get_height():.0f}", ha="center", fontsize=8)
    axes[1].bar(x, ncs["Total_CO2_Equivalent_MtCO2"],
                color=["#ffcc80", "#ff9800", "#e65100"], edgecolor="white")
    axes[1].set_xticks(x); axes[1].set_xticklabels(years)
    axes[1].set_ylabel("CO\u2082 Equivalent (MtCO\u2082)", fontsize=10)
    axes[1].set_title("National Carbon as CO\u2082 Equivalent", fontsize=11, fontweight="bold")
    for i, row in ncs.iterrows():
        axes[1].text(i, row["Total_CO2_Equivalent_MtCO2"] + 10,
                     f"{row['Total_CO2_Equivalent_MtCO2']:.0f}", ha="center", fontsize=9, fontweight="bold")
    plt.suptitle("Bhutan National Forest Carbon Stock 2014\u20132024", fontsize=13, fontweight="bold")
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
    ax.set_xticks(x + w); ax.set_xticklabels(bands, fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
    ax.set_title("Carbon Stock by Elevation Band \u2014 2014, 2020, 2024", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9, title="Year")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pool_budget(ncs: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    agb_2020 = ncs[ncs["Year"] == 2020]["NFI_area_scaled_Carbon_MtC"].values[0]
    pipe_soc    = 174.1
    pipe_litter = 21.12 * (2.677 / 3.812)
    pipe_cwd    = 9.057 * (2.677 / 3.812)
    pipe_bgb    = agb_2020 * 0.22
    pipeline_vals = [agb_2020, pipe_bgb, pipe_soc, pipe_litter, pipe_cwd]
    nfi_vals      = [246.0, 67.38, 182.33, 19.71, 8.46]
    pools = ["AGB", "BGB", "SOC\n(0-30cm)", "Litter", "CWD"]
    colors_p = ["#2e7d32", "#66bb6a", "#795548", "#ff8f00", "#5d4037"]
    x = np.arange(len(pools)); w = 0.35
    b1 = ax.bar(x - w / 2, pipeline_vals, width=w, color=colors_p, edgecolor="white",
                label="This study (2020)")
    b2 = ax.bar(x + w / 2, nfi_vals, width=w, color=colors_p, edgecolor="white",
                alpha=0.45, label="NFI Vol.II 2023 (2021)", hatch="//")
    for bar, val in zip(b1, pipeline_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1, f"{val:.0f}", ha="center", fontsize=8)
    for bar, val in zip(b2, nfi_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 1, f"{val:.0f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(pools, fontsize=10)
    ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
    ax.set_title("Forest Carbon Pool Budget \u2014 Pipeline vs NFI Reference", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_soc_forest_type(soc_ft: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    soc_ft_f = soc_ft[soc_ft["forest_type"] != "Non Forest"].sort_values("mean_SOC_030_tCha", ascending=True)
    x = np.arange(len(soc_ft_f)); w = 0.38
    ax.barh(x - w / 2, soc_ft_f["mean_SOC_030_tCha"], height=w, color="#8d6e63", label="SOC 0-30cm")
    ax.barh(x + w / 2, soc_ft_f["mean_SOC_0100_tCha"], height=w, color="#4e342e", label="SOC 0-100cm")
    ax.set_yticks(x); ax.set_yticklabels(soc_ft_f["forest_type"], fontsize=9)
    ax.set_xlabel("Mean SOC (tC/ha)", fontsize=10)
    ax.set_title("Soil Organic Carbon by Forest Type", fontsize=12, fontweight="bold")
    ax.axvline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
    ax.legend(fontsize=9)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_soc_elevation(soc_el: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(soc_el)); w = 0.35
    b1 = ax.bar(x - w / 2, soc_el["mean_SOC_030_tCha"], width=w, color="#bcaaa4", label="SOC 0-30cm")
    b2 = ax.bar(x + w / 2, soc_el["mean_SOC_0100_tCha"], width=w, color="#6d4c41", label="SOC 0-100cm")
    ax.set_xticks(x); ax.set_xticklabels(soc_el["elevation_band"], fontsize=9)
    ax.set_xlabel("Elevation Band", fontsize=10)
    ax.set_ylabel("Mean SOC (tC/ha)", fontsize=10)
    ax.set_title("Soil Organic Carbon by Elevation Band", fontsize=12, fontweight="bold")
    ax.axhline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
    ax.legend(fontsize=9)
    for bar in [*b1, *b2]:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{bar.get_height():.0f}", ha="center", fontsize=8)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_uncertainty(unc_d: pd.DataFrame, unc_s: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    ud = unc_d.set_index("factor")
    sizes = [ud.loc["SOC", "variance_fraction"],
             ud.loc["AGB", "variance_fraction"],
             ud.loc["RSR", "variance_fraction"] + ud.loc["carbon_fraction", "variance_fraction"]]
    labels = ["SOC\n(97.4%)", "AGB\n(2.5%)", "CF + RSR\n(0.1%)"]
    axes[0].pie(sizes, labels=labels, colors=["#795548", "#4caf50", "#9e9e9e"],
                autopct="%1.1f%%", startangle=140, textprops={"fontsize": 10})
    axes[0].set_title("Uncertainty Decomposition\n(Variance Fractions)", fontsize=11, fontweight="bold")

    metrics = unc_s.set_index("metric")["mean_tCha"]
    vals = [metrics["P05"], metrics["P50"], metrics["P95"]]
    bars = axes[1].barh(["5th percentile", "Median (P50)", "95th percentile"], vals,
                        color=["#ef9a9a", "#4caf50", "#ef5350"], edgecolor="white")
    axes[1].set_xlabel("Total Carbon Stock (tC/ha)", fontsize=10)
    axes[1].set_title("Monte Carlo Uncertainty\n(N=1000 iterations)", fontsize=11, fontweight="bold")
    for bar, v in zip(bars, vals):
        axes[1].text(v + 1, bar.get_y() + bar.get_height() / 2, f"{v:.1f} tC/ha", va="center", fontsize=10)
    ci_width = metrics["P95"] - metrics["P05"]
    axes[1].text(0.97, 0.05, f"90% CI width = {ci_width:.1f} tC/ha",
                 transform=axes[1].transAxes, ha="right", fontsize=9,
                 bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
    plt.suptitle("Carbon Stock Uncertainty Analysis", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_validation(val_e: pd.DataFrame, val_m: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    agb_e = val_e[val_e["Pool"] == "AGB"].reset_index(drop=True)
    bgb_e = val_e[val_e["Pool"] == "BGB"].reset_index(drop=True)
    x = np.arange(len(agb_e)); w = 0.35
    axes[0].bar(x - w / 2, agb_e["RMSE"], width=w, color="#4caf50", label="AGB RMSE")
    axes[0].bar(x + w / 2, bgb_e["RMSE"], width=w, color="#2196f3", label="BGB RMSE")
    axes[0].set_xticks(x); axes[0].set_xticklabels(agb_e["Elevation_Band"], fontsize=9)
    axes[0].set_ylabel("RMSE (t/ha)", fontsize=10)
    axes[0].set_title("Validation RMSE by Elevation Band", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=9)
    for i, row in agb_e.iterrows():
        axes[0].text(i - w / 2, row["RMSE"] + 1, f"n={row['n_plots']}", ha="center", fontsize=7)

    val_ft_agb = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] != "Overall")].dropna(subset=["RMSE"])
    val_ft_agb = val_ft_agb.sort_values("RMSE", ascending=False).head(9)
    axes[1].barh(val_ft_agb["Forest_Type"], val_ft_agb["RMSE"], color="#ff7043")
    overall_rmse = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] == "Overall")]["RMSE"].values[0]
    axes[1].axvline(overall_rmse, color="black", linestyle="--", alpha=0.7,
                    label=f"Overall RMSE={overall_rmse:.1f}")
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
    ax2.plot(npp["year"], npp["mean_npp"], "k-o", markersize=4, linewidth=1.5, alpha=0.6, label="Mean NPP")
    ax2.plot(npp["year"], np.poly1d(z)(npp["year"]), "r--", linewidth=1.5,
             label=f"Trend: {z[0]:+.1f} gC/m\u00b2/yr per year")
    ax2.set_ylabel("Mean NPP (gC/m\u00b2/yr)", fontsize=9)
    ax2.legend(loc="upper right", fontsize=8)
    ax.set_xlabel("Year", fontsize=10)
    ax.set_ylabel("NPP Anomaly (gC/m\u00b2/yr)", fontsize=10)
    ax.set_title("Annual NPP Anomaly from Long-term Mean \u2014 Bhutan Forests 2014\u20132024",
                 fontsize=11, fontweight="bold")
    ax.set_xticks(npp["year"])
    ax.text(0.01, 0.95, f"Mean = {mean_npp:.0f} gC/m\u00b2/yr", transform=ax.transAxes,
            fontsize=9, va="top", bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_disturbance(dist: pd.DataFrame, out: Path) -> None:
    dist_colors = {"forest_loss": "#b71c1c", "fire": "#ff6f00", "litter": "#558b2f", "deadwood": "#5d4037"}
    dist_labels = {"forest_loss": "Forest Loss", "fire": "Fire", "litter": "Litter Pool", "deadwood": "Deadwood (CWD)"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    bar1 = axes[0].bar([dist_labels[r] for r in dist["disturbance_type"]],
                       dist["total_carbon_MtC"],
                       color=[dist_colors[r] for r in dist["disturbance_type"]], edgecolor="white")
    axes[0].set_ylabel("Carbon (MtC)", fontsize=10)
    axes[0].set_title("Disturbance & Dead Organic Matter Carbon", fontsize=11, fontweight="bold")
    for bar in bar1:
        axes[0].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2,
                     f"{bar.get_height():.2f}", ha="center", fontsize=9)
    bar2 = axes[1].bar([dist_labels[r] for r in dist["disturbance_type"]],
                       dist["total_co2eq_MtCO2"],
                       color=[dist_colors[r] for r in dist["disturbance_type"]], edgecolor="white")
    axes[1].set_ylabel("CO\u2082 Equivalent (MtCO\u2082)", fontsize=10)
    axes[1].set_title("Disturbance & DOM Carbon as CO\u2082 Equivalent", fontsize=11, fontweight="bold")
    for bar in bar2:
        axes[1].text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                     f"{bar.get_height():.1f}", ha="center", fontsize=9)
    total_dist = dist[dist["disturbance_type"].isin(["forest_loss", "fire"])]["total_carbon_MtC"].sum()
    axes[0].text(0.97, 0.97, f"Active disturbance:\n{total_dist:.2f} MtC/yr",
                 transform=axes[0].transAxes, ha="right", va="top", fontsize=8,
                 bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
    plt.suptitle("Carbon in Disturbance & Dead Organic Matter Pools", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_spatial_cv(rf_cv: pd.DataFrame, cv_cl: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    folds = np.arange(1, len(rf_cv) + 1)
    axes[0].bar(folds, rf_cv["r2"], color="#4caf50", edgecolor="white")
    axes[0].axhline(rf_cv["r2"].mean(), color="red", linestyle="--",
                    label=f"Mean R\u00b2 = {rf_cv['r2'].mean():.3f}")
    axes[0].set_xlabel("CV Fold", fontsize=10); axes[0].set_ylabel("R\u00b2", fontsize=10)
    axes[0].set_title("Ensemble AGB RF \u2014 Spatial Block CV", fontsize=11, fontweight="bold")
    axes[0].set_ylim(-0.1, 1.0); axes[0].legend(fontsize=9)
    axes[0].text(0.97, 0.05, f"RMSE = {rf_cv['rmse'].mean():.1f} t/ha",
                 transform=axes[0].transAxes, ha="right", fontsize=9,
                 bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
    axes[1].bar(cv_cl["fold"], cv_cl["r2"], color="#2196f3", edgecolor="white")
    axes[1].axhline(cv_cl["r2"].mean(), color="red", linestyle="--",
                    label=f"Mean R\u00b2 = {cv_cl['r2'].mean():.3f}")
    axes[1].set_xlabel("CV Fold", fontsize=10); axes[1].set_ylabel("R\u00b2", fontsize=10)
    axes[1].set_title("Climate Projection RF \u2014 Spatial Block CV", fontsize=11, fontweight="bold")
    axes[1].set_ylim(-0.1, 1.0); axes[1].legend(fontsize=9)
    axes[1].text(0.97, 0.05, f"RMSE = {cv_cl['rmse_Mgha'].mean():.1f} Mg/ha",
                 transform=axes[1].transAxes, ha="right", fontsize=9,
                 bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
    plt.suptitle("Spatial Block Cross-Validation Performance", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_ssp_heatmap(proj: pd.DataFrame, out: Path) -> None:
    ssps = ["ssp126", "ssp245", "ssp370", "ssp585"]
    periods = ["2021-2050", "2051-2080", "2071-2100"]
    change_m = np.zeros((len(ssps), len(periods)))
    novel_m  = np.zeros((len(ssps), len(periods)))
    for i, ssp in enumerate(ssps):
        for j, p in enumerate(periods):
            row = proj[(proj.ssp == ssp) & (proj.period == p)]
            if len(row):
                change_m[i, j] = row["mean_agb_change_Mgha"].values[0]
                novel_m[i, j]  = row["pct_novel_climate"].values[0]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    im1 = axes[0].imshow(change_m, cmap="RdYlGn", aspect="auto")
    axes[0].set_xticks(range(len(periods))); axes[0].set_xticklabels(periods, fontsize=9)
    axes[0].set_yticks(range(len(ssps))); axes[0].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
    axes[0].set_title("Mean AGB Change vs 2020 Baseline (Mg/ha)", fontsize=10, fontweight="bold")
    fig.colorbar(im1, ax=axes[0], fraction=0.04)
    for i in range(len(ssps)):
        for j in range(len(periods)):
            axes[0].text(j, i, f"{change_m[i, j]:+.2f}", ha="center", va="center", fontsize=9)
    im2 = axes[1].imshow(novel_m, cmap="YlOrRd", aspect="auto", vmin=0, vmax=25)
    axes[1].set_xticks(range(len(periods))); axes[1].set_xticklabels(periods, fontsize=9)
    axes[1].set_yticks(range(len(ssps))); axes[1].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
    axes[1].set_title("Novel Climate Fraction (%)", fontsize=10, fontweight="bold")
    fig.colorbar(im2, ax=axes[1], fraction=0.04)
    for i in range(len(ssps)):
        for j in range(len(periods)):
            axes[1].text(j, i, f"{novel_m[i, j]:.1f}%", ha="center", va="center", fontsize=9)
    plt.suptitle("Climate Scenario Summary \u2014 AGB Change & Novel Climate", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_dzongkhag_comparison(dz_df: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    dz_s1 = dz_df.sort_values("Carbon_2020_MtC", ascending=True)
    colors1 = plt.cm.YlGn(np.linspace(0.3, 0.9, len(dz_s1)))
    axes[0].barh(dz_s1["Dzongkhag"], dz_s1["Carbon_2020_MtC"], color=colors1)
    axes[0].axvline(dz_df["Carbon_2020_MtC"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean")
    axes[0].set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
    axes[0].set_title("Dzongkhag Carbon Stock (2020)", fontsize=11, fontweight="bold")
    axes[0].legend(fontsize=8)
    dz_s2 = dz_df.sort_values("C_density_2020_tC_ha", ascending=True)
    colors2 = plt.cm.RdYlGn(np.linspace(0.1, 0.9, len(dz_s2)))
    axes[1].barh(dz_s2["Dzongkhag"], dz_s2["C_density_2020_tC_ha"], color=colors2)
    axes[1].axvline(dz_df["C_density_2020_tC_ha"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean")
    axes[1].set_xlabel("Carbon Density (tC/ha)", fontsize=10)
    axes[1].set_title("Dzongkhag Carbon Density (2020)", fontsize=11, fontweight="bold")
    axes[1].legend(fontsize=8)
    plt.suptitle("Carbon Distribution Across Bhutan's 20 Dzongkhags", fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pa_stocks(pa_df: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 8))
    pa_parks = pa_df[pa_df["Type"] == "Park / Sanctuary"].sort_values("Carbon_2020_MtC", ascending=True)
    pa_bcs   = pa_df[pa_df["Type"] == "Biological Corridor"].sort_values("Carbon_2020_MtC", ascending=True)
    pa_plot  = pd.concat([pa_bcs, pa_parks])
    colors_pa = ["#4472c4" if t == "Park / Sanctuary" else "#70ad47" for t in pa_plot["Type"]]
    bars = ax.barh(pa_plot["PA_name"], pa_plot["Carbon_2020_MtC"], color=colors_pa, edgecolor="white")
    ax.set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
    ax.set_title("Carbon Stock in Bhutan's Protected Areas & Biological Corridors (2020)", fontsize=11, fontweight="bold")
    p1 = mpatches.Patch(color="#4472c4", label="Parks & Sanctuaries")
    p2 = mpatches.Patch(color="#70ad47", label="Biological Corridors")
    ax.legend(handles=[p1, p2], fontsize=9)
    for bar, val in zip(bars, pa_plot["Carbon_2020_MtC"]):
        ax.text(val + 0.2, bar.get_y() + bar.get_height() / 2, f"{val:.1f}", va="center", fontsize=7)
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _fig_pa_comparison(zone_df: pd.DataFrame, out: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    zones = zone_df[zone_df["Zone"].isin(["Inside PA", "Outside PA"])]
    colors = ["#4472c4", "#ed7d31"]
    for ax, col, ylabel, title in [
        (axes[0], "C_density_2020_tC_ha",  "tC/ha",   "Carbon Density (2020)"),
        (axes[1], "Carbon_2020_MtC",        "MtC",     "Total Carbon Stock (2020)"),
        (axes[2], "Change_2014_2024_pct",   "Change (%)", "Carbon Change 2014-2024 (%)"),
    ]:
        ax.bar(zones["Zone"], zones[col], color=colors, edgecolor="white", width=0.5)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_title(title, fontsize=11, fontweight="bold")
        for i, (_, row) in enumerate(zones.iterrows()):
            sign = "+" if col == "Change_2014_2024_pct" else ""
            ax.text(i, row[col] * 1.03, f"{sign}{row[col]:.1f}", ha="center", fontsize=10, fontweight="bold")
        ax.set_ylim(0, zones[col].max() * 1.25)
    plt.suptitle("Protected Areas vs Non-Protected Areas \u2014 Forest Carbon", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


# ─────────────────────────────────────────────────────────────────────────────
# SPATIAL MAPS
# ─────────────────────────────────────────────────────────────────────────────

def _map_dzongkhag_stock(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(column="Carbon_2020_MtC", ax=ax, cmap="YlGn", legend=False,
               edgecolor="white", linewidth=0.6, missing_kwds={"color": "lightgrey"})
    sm = ScalarMappable(cmap="YlGn", norm=Normalize(vmin=dzg_m["Carbon_2020_MtC"].min(),
                                                     vmax=dzg_m["Carbon_2020_MtC"].max()))
    sm.set_array([])
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("Carbon Stock 2020 (MtC)", fontsize=9)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["Carbon_2020_MtC"]):
            ax.annotate(f"{row['dzongkhag'][:5]}\n{row['Carbon_2020_MtC']:.1f}",
                        xy=(c.x, c.y), ha="center", va="center", fontsize=5.2)
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Stock by Dzongkhag (2020, MtC)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_dzongkhag_density(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(column="C_density_2020_tC_ha", ax=ax, cmap="RdYlGn", legend=False,
               edgecolor="white", linewidth=0.6, missing_kwds={"color": "lightgrey"})
    sm = ScalarMappable(cmap="RdYlGn", norm=Normalize(vmin=dzg_m["C_density_2020_tC_ha"].min(),
                                                       vmax=dzg_m["C_density_2020_tC_ha"].max()))
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label("Carbon Density (tC/ha)", fontsize=9)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["C_density_2020_tC_ha"]):
            ax.annotate(f"{row['dzongkhag'][:5]}\n{row['C_density_2020_tC_ha']:.0f}",
                        xy=(c.x, c.y), ha="center", va="center", fontsize=5.2)
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Density by Dzongkhag (2020, tC/ha)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_dzongkhag_change(dzg_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg_m.plot(column="Change_2014_2024_pct", ax=ax, cmap="Greens", legend=False,
               edgecolor="white", linewidth=0.6, missing_kwds={"color": "lightgrey"})
    sm = ScalarMappable(cmap="Greens", norm=Normalize(vmin=0, vmax=dzg_m["Change_2014_2024_pct"].max()))
    sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label("Carbon Change 2014-2024 (%)", fontsize=9)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        if pd.notna(row["Change_2014_2024_pct"]):
            ax.annotate(f"{row['dzongkhag'][:4]}\n+{row['Change_2014_2024_pct']:.0f}%",
                        xy=(c.x, c.y), ha="center", va="center", fontsize=5.0)
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Stock Change 2014\u20132024 by Dzongkhag (%)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_pa_density(pa_m: gpd.GeoDataFrame, dzg: gpd.GeoDataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg.plot(ax=ax, color="#e8f5e9", edgecolor="#bbb", linewidth=0.5)
    vmin, vmax = pa_m["C_density_2020_tC_ha"].min(), pa_m["C_density_2020_tC_ha"].max()
    norm = Normalize(vmin=vmin, vmax=vmax)
    pa_m[pa_m["Type"] == "Park / Sanctuary"].plot(
        column="C_density_2020_tC_ha", ax=ax, cmap="Blues", norm=norm, edgecolor="navy", linewidth=0.9)
    pa_m[pa_m["Type"] == "Biological Corridor"].plot(
        column="C_density_2020_tC_ha", ax=ax, cmap="Blues", norm=norm,
        edgecolor="steelblue", linewidth=0.6, linestyle="--")
    sm = ScalarMappable(cmap="Blues", norm=norm); sm.set_array([])
    fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01).set_label("Carbon Density (tC/ha)", fontsize=9)
    ax.legend(handles=[
        mpatches.Patch(facecolor="steelblue", edgecolor="navy", label="Parks & Sanctuaries"),
        mpatches.Patch(facecolor="lightblue", edgecolor="steelblue", label="Biological Corridors"),
    ], loc="lower left", fontsize=8)
    _bhutan_extent(ax, dzg)
    ax.set_title("Carbon Density in Protected Areas (2020, tC/ha)", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()


def _map_pa_vs_nonpa(pa_shp: gpd.GeoDataFrame, pa_m: gpd.GeoDataFrame,
                     dzg: gpd.GeoDataFrame, dzg_m: gpd.GeoDataFrame,
                     zone_df: pd.DataFrame, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    dzg.plot(ax=ax, color="#f1f8e9", edgecolor="#bbb", linewidth=0.4)
    pa_union = gpd.GeoDataFrame(geometry=[pa_shp.dissolve().geometry.iloc[0]], crs=pa_shp.crs)
    pa_union.plot(ax=ax, color="steelblue", alpha=0.4, edgecolor="navy", linewidth=1.0)
    pa_m[pa_m["Type"] == "Park / Sanctuary"].plot(ax=ax, color="none", edgecolor="navy", linewidth=1.1)
    pa_m[pa_m["Type"] == "Biological Corridor"].plot(ax=ax, color="none", edgecolor="steelblue",
                                                       linewidth=0.8, linestyle="--")
    dzg.plot(ax=ax, color="none", edgecolor="#666", linewidth=0.5)
    for _, row in dzg_m.iterrows():
        c = row.geometry.centroid
        ax.annotate(row["dzongkhag"][:4], xy=(c.x, c.y), ha="center", va="center",
                    fontsize=4.5, color="#333")
    inside  = zone_df[zone_df["Zone"] == "Inside PA"].iloc[0]
    outside = zone_df[zone_df["Zone"] == "Outside PA"].iloc[0]
    ax.text(0.02, 0.95,
            f"Inside PA:  {inside['C_density_2020_tC_ha']:.0f} tC/ha  |  {inside['Carbon_2020_MtC']:.0f} MtC\n"
            f"Outside PA: {outside['C_density_2020_tC_ha']:.0f} tC/ha  |  {outside['Carbon_2020_MtC']:.0f} MtC",
            transform=ax.transAxes, fontsize=8, va="top",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
    ax.legend(handles=[
        mpatches.Patch(facecolor="steelblue", alpha=0.4, edgecolor="navy", label="Protected Areas"),
        mpatches.Patch(facecolor="#f1f8e9", edgecolor="#666", label="Non-Protected Areas"),
    ], loc="lower left", fontsize=8)
    _bhutan_extent(ax, dzg)
    ax.set_title("Protected vs Non-Protected Forest Carbon \u2014 Bhutan", fontsize=11, fontweight="bold")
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

    proj    = _load("projection_summary.csv")
    elev    = _load("carbon_by_elevation_band.csv")
    ncs     = _load("national_carbon_stock_summary.csv")
    soc_ft  = _load("soc_summary_by_forest_type.csv")
    soc_el  = _load("soc_summary_by_elevation.csv")
    unc_d   = _load("uncertainty_decomposition.csv")
    unc_s   = _load("uncertainty_summary.csv")
    val_e   = _load("validation_by_elevation_band.csv")
    val_m   = _load("validation_metrics_summary.csv")
    npp     = _load("national_average_npp.csv")
    dist    = _load("disturbance_summary.csv")
    cv_cl   = _load("climate_cv_summary.csv")
    rf_cv   = _load("rf_model_cv_folds.csv")
    dz_df   = _load("dzongkhag_carbon_analysis.csv")
    pa_df   = _load("protected_area_carbon_analysis.csv")
    zone_df = _load("pa_vs_nonpa_carbon_summary.csv")

    # ── charts ───────────────────────────────────────────────────────────────
    charts = [
        ("Climate_SSP_Trajectories.png",      proj is not None,
         lambda: _fig_climate_ssp(proj, f / "Climate_SSP_Trajectories.png"),
         "CMIP6 SSP AGB trajectories with novel-climate fraction"),
        ("National_Carbon_Stock_Temporal.png", ncs is not None,
         lambda: _fig_national_carbon(ncs, f / "National_Carbon_Stock_Temporal.png"),
         "National carbon stock 2014/2020/2024 RS vs NFI-scaled"),
        ("Carbon_by_Elevation_Band.png",       elev is not None,
         lambda: _fig_elevation_carbon(elev, f / "Carbon_by_Elevation_Band.png"),
         "Carbon stock by elevation band — 2014, 2020, 2024"),
        ("Carbon_Pool_Budget.png",             ncs is not None,
         lambda: _fig_pool_budget(ncs, f / "Carbon_Pool_Budget.png"),
         "Forest carbon pool budget vs NFI reference"),
        ("SOC_by_Forest_Type.png",             soc_ft is not None,
         lambda: _fig_soc_forest_type(soc_ft, f / "SOC_by_Forest_Type.png"),
         "Soil organic carbon by forest type (0-30cm, 0-100cm)"),
        ("SOC_by_Elevation.png",               soc_el is not None,
         lambda: _fig_soc_elevation(soc_el, f / "SOC_by_Elevation.png"),
         "Soil organic carbon by elevation band"),
        ("Uncertainty_Decomposition.png",      unc_d is not None and unc_s is not None,
         lambda: _fig_uncertainty(unc_d, unc_s, f / "Uncertainty_Decomposition.png"),
         "Monte Carlo uncertainty decomposition — SOC dominates (97.4%)"),
        ("Validation_Performance.png",         val_e is not None and val_m is not None,
         lambda: _fig_validation(val_e, val_m, f / "Validation_Performance.png"),
         "Validation RMSE by elevation band and forest type"),
        ("NPP_Anomaly_Trend.png",              npp is not None,
         lambda: _fig_npp_anomaly(npp, f / "NPP_Anomaly_Trend.png"),
         "Annual NPP anomaly and trend 2014-2024"),
        ("Disturbance_Carbon_Budget.png",      dist is not None,
         lambda: _fig_disturbance(dist, f / "Disturbance_Carbon_Budget.png"),
         "Disturbance and dead organic matter carbon budget"),
        ("Spatial_CV_Performance.png",         rf_cv is not None and cv_cl is not None,
         lambda: _fig_spatial_cv(rf_cv, cv_cl, f / "Spatial_CV_Performance.png"),
         "Spatial block CV performance — ensemble RF and climate RF"),
        ("Climate_Scenario_Heatmap.png",       proj is not None,
         lambda: _fig_ssp_heatmap(proj, f / "Climate_Scenario_Heatmap.png"),
         "SSP x period heatmap: AGB change and novel climate fraction"),
        ("Dzongkhag_Carbon_Comparison.png",    dz_df is not None,
         lambda: _fig_dzongkhag_comparison(dz_df, f / "Dzongkhag_Carbon_Comparison.png"),
         "Carbon stock and density by Dzongkhag"),
        ("Protected_Areas_Carbon_Stocks.png",  pa_df is not None,
         lambda: _fig_pa_stocks(pa_df, f / "Protected_Areas_Carbon_Stocks.png"),
         "Carbon stocks in protected areas and biological corridors"),
        ("PA_vs_NonPA_Carbon_Comparison.png",  zone_df is not None,
         lambda: _fig_pa_comparison(zone_df, f / "PA_vs_NonPA_Carbon_Comparison.png"),
         "Protected vs non-protected area carbon comparison"),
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

    # ── spatial maps ─────────────────────────────────────────────────────────
    dzg, pa_shp = _load_spatial(config)
    if dzg is None or pa_shp is None:
        LOGGER.warning("figures: shapefiles not found — skipping spatial maps")
        return

    is_bc = pa_shp["PA_name"].str.startswith("BC", na=False)
    parks = pa_shp[~is_bc].copy()
    bcs   = pa_shp[is_bc].copy()
    bcs["join_name"]   = bcs["PA_name"].str.replace(r"BC\s*(\d+)", r"Biological Corridor \1", regex=True)
    parks["join_name"] = parks["PA_name"].map(
        pa_df.set_index("PA_code")["PA_name"].to_dict() if pa_df is not None else {}
    )
    pa_all = pd.concat([parks, bcs], ignore_index=True)
    pa_m   = pa_all.merge(pa_df, left_on="join_name", right_on="PA_name", how="left") if pa_df is not None else pa_all
    dzg_m  = dzg.merge(dz_df, left_on="dzongkhag", right_on="Dzongkhag", how="left") if dz_df is not None else dzg

    spatial_maps = [
        ("Dzongkhag_Carbon_Stock_Map.png",
         dz_df is not None,
         lambda: _map_dzongkhag_stock(dzg_m, dzg, m / "Dzongkhag_Carbon_Stock_Map.png"),
         "Choropleth: carbon stock by Dzongkhag 2020"),
        ("Dzongkhag_Carbon_Density_Map.png",
         dz_df is not None,
         lambda: _map_dzongkhag_density(dzg_m, dzg, m / "Dzongkhag_Carbon_Density_Map.png"),
         "Choropleth: carbon density (tC/ha) by Dzongkhag"),
        ("Dzongkhag_Carbon_Change_Map.png",
         dz_df is not None,
         lambda: _map_dzongkhag_change(dzg_m, dzg, m / "Dzongkhag_Carbon_Change_Map.png"),
         "Choropleth: carbon change 2014-2024 by Dzongkhag"),
        ("Protected_Areas_Carbon_Density_Map.png",
         pa_df is not None,
         lambda: _map_pa_density(pa_m, dzg, m / "Protected_Areas_Carbon_Density_Map.png"),
         "Protected area carbon density map"),
        ("PA_vs_NonPA_Spatial_Map.png",
         zone_df is not None and pa_df is not None,
         lambda: _map_pa_vs_nonpa(pa_shp, pa_m, dzg, dzg_m, zone_df, m / "PA_vs_NonPA_Spatial_Map.png"),
         "Spatial PA vs non-PA carbon overview"),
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
            LOGGER.warning("figures: skipping map %s (required table missing)", fname)

    LOGGER.info("figures stage complete")
