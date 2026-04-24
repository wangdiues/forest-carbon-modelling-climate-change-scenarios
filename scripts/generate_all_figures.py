"""Generate all key scientific figures from pipeline outputs in outputs/tables/."""
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as mticker
from matplotlib.colors import BoundaryNorm
import matplotlib.cm as cm
from pathlib import Path

T   = Path("outputs/tables")
FIG = Path("outputs/figures")
FIG.mkdir(exist_ok=True)

# ── load all tables ──────────────────────────────────────────────────────────
proj   = pd.read_csv(T / "projection_summary.csv")
elev   = pd.read_csv(T / "carbon_by_elevation_band.csv")
ncs    = pd.read_csv(T / "national_carbon_stock_summary.csv")
soc_ft = pd.read_csv(T / "soc_summary_by_forest_type.csv")
soc_el = pd.read_csv(T / "soc_summary_by_elevation.csv")
unc_d  = pd.read_csv(T / "uncertainty_decomposition.csv")
unc_s  = pd.read_csv(T / "uncertainty_summary.csv")
val_e  = pd.read_csv(T / "validation_by_elevation_band.csv")
val_m  = pd.read_csv(T / "validation_metrics_summary.csv")
npp    = pd.read_csv(T / "national_average_npp.csv")
dist   = pd.read_csv(T / "disturbance_summary.csv")
cv_cl  = pd.read_csv(T / "climate_cv_summary.csv")
rf_cv  = pd.read_csv(T / "rf_model_cv_folds.csv")

SSP_COLORS = {"ssp126": "#1a9641", "ssp245": "#fdae61", "ssp370": "#d7191c", "ssp585": "#7b2d8b"}
SSP_LABELS = {"ssp126": "SSP1-2.6", "ssp245": "SSP2-4.5", "ssp370": "SSP3-7.0", "ssp585": "SSP5-8.5"}
PERIODS = ["2021-2050", "2051-2080", "2071-2100"]
HORIZON  = [2035, 2065, 2085]

# ════════════════════════════════════════════════════════════════════════════
# FIG 1 — Climate SSP Trajectories  (line + uncertainty band)
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Mean AGB trajectory
ax = axes[0]
baseline = proj[proj.ssp == "ssp126"].iloc[0]["mean_agb_Mgha"]  # approx 2020 baseline
ax.axhline(60.3, color="grey", linestyle=":", alpha=0.7, label="2020 baseline (60.3 Mg/ha)")
for ssp in ["ssp126", "ssp245", "ssp370", "ssp585"]:
    sub = proj[proj.ssp == ssp].sort_values("horizon_year")
    ax.errorbar(sub["horizon_year"], sub["mean_agb_Mgha"],
                yerr=sub["sd_agb_Mgha"],
                color=SSP_COLORS[ssp], marker="o", linewidth=2, markersize=6,
                capsize=4, label=SSP_LABELS[ssp])
ax.set_xlabel("Period midpoint", fontsize=10)
ax.set_ylabel("Mean AGB (Mg/ha)", fontsize=10)
ax.set_title("Projected AGB by Climate Scenario", fontsize=11, fontweight="bold")
ax.set_xticks(HORIZON)
ax.legend(fontsize=9)
ax.set_xlim(2025, 2095)

# Novel climate fraction
ax2 = axes[1]
x = np.arange(len(PERIODS))
w = 0.2
for i, ssp in enumerate(["ssp126", "ssp245", "ssp370", "ssp585"]):
    sub = proj[proj.ssp == ssp].sort_values("horizon_year")
    ax2.bar(x + i*w, sub["pct_novel_climate"].values, width=w,
            color=SSP_COLORS[ssp], label=SSP_LABELS[ssp], edgecolor="white")
ax2.set_xticks(x + 1.5*w)
ax2.set_xticklabels(PERIODS, fontsize=9)
ax2.set_ylabel("Novel climate fraction (%)", fontsize=10)
ax2.set_title("% Pixels Outside Training Climate Envelope (MESS)", fontsize=11, fontweight="bold")
ax2.legend(fontsize=9)

plt.suptitle("CMIP6 Climate Projections — Bhutan Forest AGB (10 GCMs)", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Climate_SSP_Trajectories.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 1 done — Climate_SSP_Trajectories")

# ════════════════════════════════════════════════════════════════════════════
# FIG 2 — National Carbon Stock 2014 / 2020 / 2024
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(13, 5))
years = ncs["Year"].astype(str).tolist()
x = np.arange(len(years))
w = 0.35

ax = axes[0]
b1 = ax.bar(x - w/2, ncs["Total_Carbon_Stock_MtC"], width=w,
            color=["#a8d5a2", "#4caf50", "#1b5e20"], label="RS-based", edgecolor="white")
b2 = ax.bar(x + w/2, ncs["NFI_area_scaled_Carbon_MtC"], width=w,
            color=["#b3cde3", "#6baed6", "#2171b5"], label="NFI-area scaled", edgecolor="white")
ax.set_xticks(x); ax.set_xticklabels(years)
ax.set_ylabel("Total Carbon Stock (MtC)", fontsize=10)
ax.set_title("National Carbon Stock — RS vs NFI-Scaled", fontsize=11, fontweight="bold")
ax.axhline(246.0, color="red", linestyle="--", alpha=0.8, label="NFI 2021 reference (246 MtC)")
ax.legend(fontsize=8)
for bar in [*b1, *b2]:
    ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+3,
            f"{bar.get_height():.0f}", ha="center", fontsize=8)

# CO2 equivalent
ax2 = axes[1]
ax2.bar(x, ncs["Total_CO2_Equivalent_MtCO2"],
        color=["#ffcc80", "#ff9800", "#e65100"], edgecolor="white")
ax2.set_xticks(x); ax2.set_xticklabels(years)
ax2.set_ylabel("CO₂ Equivalent (MtCO₂)", fontsize=10)
ax2.set_title("National Carbon as CO₂ Equivalent", fontsize=11, fontweight="bold")
for i, row in ncs.iterrows():
    ax2.text(i, row["Total_CO2_Equivalent_MtCO2"]+10,
             f"{row['Total_CO2_Equivalent_MtCO2']:.0f}", ha="center", fontsize=9, fontweight="bold")

plt.suptitle("Bhutan National Forest Carbon Stock 2014–2024", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "National_Carbon_Stock_Temporal.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 2 done — National_Carbon_Stock_Temporal")

# ════════════════════════════════════════════════════════════════════════════
# FIG 3 — Carbon by Elevation Band (grouped bar, 3 years)
# ════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(12, 5))
bands = elev["Elevation_Band"].unique()
years_e = [2014, 2020, 2024]
x = np.arange(len(bands))
w = 0.25
colors_y = ["#a5d6a7", "#43a047", "#1b5e20"]
for j, yr in enumerate(years_e):
    sub = elev[elev["Year"] == yr]
    vals = [sub[sub["Elevation_Band"] == b]["Total_Carbon_Stock_MtC"].values[0] for b in bands]
    bars = ax.bar(x + j*w, vals, width=w, color=colors_y[j], label=str(yr), edgecolor="white")

ax.set_xticks(x + w); ax.set_xticklabels(bands, fontsize=9)
ax.set_xlabel("Elevation Band", fontsize=10)
ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
ax.set_title("Carbon Stock by Elevation Band — 2014, 2020, 2024", fontsize=12, fontweight="bold")
ax.legend(fontsize=9, title="Year")
plt.tight_layout()
fig.savefig(FIG / "Carbon_by_Elevation_Band.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 3 done — Carbon_by_Elevation_Band")

# ════════════════════════════════════════════════════════════════════════════
# FIG 4 — Forest Carbon Pool Budget (stacked bar)
# ════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(9, 6))

agb_2020 = ncs[ncs["Year"] == 2020]["NFI_area_scaled_Carbon_MtC"].values[0]
# NFI reference values for pools (from NFI Table 3.2 x scaling)
# Use pipeline outputs where available
nfi_agb    = 246.0    # NFI 2021 Tree+sapling+shrub+herb AGB total
nfi_bgb    = 67.38    # NFI BGB trees + saplings
nfi_soc    = 182.33   # NFI SOC 0-30cm
nfi_litter = 19.71    # NFI litter
nfi_cwd    = 8.46     # NFI CWD
nfi_total  = nfi_agb + nfi_bgb + nfi_soc + nfi_litter + nfi_cwd

# Pipeline outputs (NFI-scaled)
pipe_soc   = 174.1    # from soc_modeling log (NFI-scaled)
pipe_litter= 21.12 * (2.677 / 3.812)  # scale litter to NFI area
pipe_cwd   = 9.057 * (2.677 / 3.812)  # scale CWD to NFI area
pipe_bgb   = agb_2020 * 0.22          # rough BGB estimate
pipe_agb   = agb_2020

pools = ["AGB", "BGB", "SOC\n(0-30cm)", "Litter", "CWD"]
pipeline_vals = [pipe_agb, pipe_bgb, pipe_soc, pipe_litter, pipe_cwd]
nfi_vals      = [nfi_agb,  nfi_bgb,  nfi_soc,  nfi_litter,  nfi_cwd]
colors_p = ["#2e7d32", "#66bb6a", "#795548", "#ff8f00", "#5d4037"]

x = np.arange(len(pools))
w = 0.35
b1 = ax.bar(x - w/2, pipeline_vals, width=w, color=colors_p, edgecolor="white", label="This study (2020)")
b2 = ax.bar(x + w/2, nfi_vals,      width=w, color=colors_p, edgecolor="white", alpha=0.45,
            label="NFI Vol.II 2023 (2021)", hatch="//")
for bar, val in zip(b1, pipeline_vals):
    ax.text(bar.get_x()+bar.get_width()/2, val+1, f"{val:.0f}", ha="center", fontsize=8)
for bar, val in zip(b2, nfi_vals):
    ax.text(bar.get_x()+bar.get_width()/2, val+1, f"{val:.0f}", ha="center", fontsize=8)

ax.set_xticks(x); ax.set_xticklabels(pools, fontsize=10)
ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
ax.set_title("Forest Carbon Pool Budget — Pipeline vs NFI Reference", fontsize=12, fontweight="bold")
ax.legend(fontsize=9)
plt.tight_layout()
fig.savefig(FIG / "Carbon_Pool_Budget.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 4 done — Carbon_Pool_Budget")

# ════════════════════════════════════════════════════════════════════════════
# FIG 5 — SOC by Forest Type (0-30cm vs 0-100cm)
# ════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(12, 5))
soc_ft_f = soc_ft[soc_ft["forest_type"] != "Non Forest"].sort_values("mean_SOC_030_tCha", ascending=True)
x = np.arange(len(soc_ft_f))
w = 0.38
ax.barh(x - w/2, soc_ft_f["mean_SOC_030_tCha"], height=w, color="#8d6e63", label="SOC 0-30cm")
ax.barh(x + w/2, soc_ft_f["mean_SOC_0100_tCha"], height=w, color="#4e342e", label="SOC 0-100cm")
ax.set_yticks(x)
ax.set_yticklabels(soc_ft_f["forest_type"], fontsize=9)
ax.set_xlabel("Mean SOC (tC/ha)", fontsize=10)
ax.set_title("Soil Organic Carbon by Forest Type", fontsize=12, fontweight="bold")
ax.axvline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
ax.legend(fontsize=9)
plt.tight_layout()
fig.savefig(FIG / "SOC_by_Forest_Type.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 5 done — SOC_by_Forest_Type")

# ════════════════════════════════════════════════════════════════════════════
# FIG 6 — SOC depth profile by elevation
# ════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(9, 5))
x = np.arange(len(soc_el))
w = 0.35
colors_soc = ["#bcaaa4", "#6d4c41"]
b1 = ax.bar(x - w/2, soc_el["mean_SOC_030_tCha"],  width=w, color=colors_soc[0], label="SOC 0-30cm")
b2 = ax.bar(x + w/2, soc_el["mean_SOC_0100_tCha"], width=w, color=colors_soc[1], label="SOC 0-100cm")
ax.set_xticks(x)
ax.set_xticklabels(soc_el["elevation_band"], fontsize=9)
ax.set_xlabel("Elevation Band", fontsize=10)
ax.set_ylabel("Mean SOC (tC/ha)", fontsize=10)
ax.set_title("Soil Organic Carbon by Elevation Band", fontsize=12, fontweight="bold")
ax.axhline(68.12, color="red", linestyle="--", alpha=0.7, label="NFI ref 0-30cm (68.12 tC/ha)")
ax.legend(fontsize=9)
for bar in [*b1, *b2]:
    ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+2,
            f"{bar.get_height():.0f}", ha="center", fontsize=8)
plt.tight_layout()
fig.savefig(FIG / "SOC_by_Elevation.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 6 done — SOC_by_Elevation")

# ════════════════════════════════════════════════════════════════════════════
# FIG 7 — Uncertainty Decomposition (pie + interval bar)
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# Pie
ax = axes[0]
labels = ["SOC\n(97.4%)", "AGB\n(2.5%)", "CF + RSR\n(0.1%)"]
sizes  = [unc_d.set_index("factor").loc["SOC","variance_fraction"],
          unc_d.set_index("factor").loc["AGB","variance_fraction"],
          unc_d.set_index("factor").loc["RSR","variance_fraction"] +
          unc_d.set_index("factor").loc["carbon_fraction","variance_fraction"]]
colors_pie = ["#795548", "#4caf50", "#9e9e9e"]
wedges, texts, autotexts = ax.pie(sizes, labels=labels, colors=colors_pie,
                                   autopct="%1.1f%%", startangle=140,
                                   textprops={"fontsize": 10})
ax.set_title("Uncertainty Decomposition\n(Variance Fractions)", fontsize=11, fontweight="bold")

# Uncertainty interval
ax2 = axes[1]
metrics = unc_s.set_index("metric")["mean_tCha"]
vals = [metrics["P05"], metrics["P50"], metrics["P95"]]
labels2 = ["5th percentile", "Median (P50)", "95th percentile"]
colors2 = ["#ef9a9a", "#4caf50", "#ef5350"]
bars = ax2.barh(labels2, vals, color=colors2, edgecolor="white")
ax2.axvline(vals[1], color="black", linestyle="--", alpha=0.5)
ax2.set_xlabel("Total Carbon Stock (tC/ha)", fontsize=10)
ax2.set_title("Monte Carlo Uncertainty\n(N=1000 iterations)", fontsize=11, fontweight="bold")
for bar, v in zip(bars, vals):
    ax2.text(v+1, bar.get_y()+bar.get_height()/2, f"{v:.1f} tC/ha", va="center", fontsize=10)
ci_width = metrics["P95"] - metrics["P05"]
ax2.text(0.97, 0.05, f"90% CI width = {ci_width:.1f} tC/ha",
         transform=ax2.transAxes, ha="right", fontsize=9,
         bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

plt.suptitle("Carbon Stock Uncertainty Analysis", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Uncertainty_Decomposition.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 7 done — Uncertainty_Decomposition")

# ════════════════════════════════════════════════════════════════════════════
# FIG 8 — Validation performance heatmap (RMSE by elevation & forest type)
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# By elevation
agb_e = val_e[val_e["Pool"] == "AGB"].copy()
bgb_e = val_e[val_e["Pool"] == "BGB"].copy()
x = np.arange(len(agb_e))
w = 0.35
axes[0].bar(x - w/2, agb_e["RMSE"], width=w, color="#4caf50", label="AGB RMSE")
axes[0].bar(x + w/2, bgb_e["RMSE"], width=w, color="#2196f3", label="BGB RMSE")
axes[0].set_xticks(x)
axes[0].set_xticklabels(agb_e["Elevation_Band"], fontsize=9)
axes[0].set_ylabel("RMSE (t/ha)", fontsize=10)
axes[0].set_title("Validation RMSE by Elevation Band", fontsize=11, fontweight="bold")
axes[0].legend(fontsize=9)
for i, row in agb_e.iterrows():
    n = row["n_plots"]
    axes[0].text(x[list(agb_e.index).index(i)] - w/2, row["RMSE"]+1,
                 f"n={n}", ha="center", fontsize=7)

# By forest type (AGB only — top 8 by n_plots)
val_ft_agb = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] != "Overall")].dropna(subset=["RMSE"])
val_ft_agb = val_ft_agb.sort_values("RMSE", ascending=False).head(9)
axes[1].barh(val_ft_agb["Forest_Type"], val_ft_agb["RMSE"], color="#ff7043")
axes[1].set_xlabel("RMSE (t/ha)", fontsize=10)
axes[1].set_title("AGB Validation RMSE by Forest Type", fontsize=11, fontweight="bold")
overall_rmse = val_m[(val_m["Pool"] == "AGB") & (val_m["Forest_Type"] == "Overall")]["RMSE"].values[0]
axes[1].axvline(overall_rmse, color="black", linestyle="--", alpha=0.7,
                label=f"Overall RMSE={overall_rmse:.1f}")
axes[1].legend(fontsize=8)

plt.suptitle("Model Validation Performance", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Validation_Performance.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 8 done — Validation_Performance")

# ════════════════════════════════════════════════════════════════════════════
# FIG 9 — NPP Anomaly bar chart
# ════════════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(10, 4))
mean_npp = npp["mean_npp"].mean()
npp["anomaly"] = npp["mean_npp"] - mean_npp
colors_npp = ["#2e7d32" if v >= 0 else "#c62828" for v in npp["anomaly"]]
ax.bar(npp["year"], npp["anomaly"], color=colors_npp, edgecolor="white", linewidth=0.5)
ax.axhline(0, color="black", linewidth=0.8)

# Add trend line
z = np.polyfit(npp["year"], npp["mean_npp"], 1)
p = np.poly1d(z)
ax2 = ax.twinx()
ax2.plot(npp["year"], npp["mean_npp"], "k-o", markersize=4, linewidth=1.5, alpha=0.6, label="Mean NPP")
ax2.plot(npp["year"], p(npp["year"]), "r--", linewidth=1.5,
         label=f"Trend: {z[0]:+.1f} gC/m²/yr per year")
ax2.set_ylabel("Mean NPP (gC/m²/yr)", fontsize=9)
ax2.legend(loc="upper right", fontsize=8)

ax.set_xlabel("Year", fontsize=10)
ax.set_ylabel("NPP Anomaly (gC/m²/yr)", fontsize=10)
ax.set_title("Annual NPP Anomaly from Long-term Mean — Bhutan Forests 2014–2024", fontsize=11, fontweight="bold")
ax.set_xticks(npp["year"])
ax.text(0.01, 0.95, f"Mean = {mean_npp:.0f} gC/m²/yr", transform=ax.transAxes,
        fontsize=9, va="top", bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))
plt.tight_layout()
fig.savefig(FIG / "NPP_Anomaly_Trend.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 9 done — NPP_Anomaly_Trend")

# ════════════════════════════════════════════════════════════════════════════
# FIG 10 — Disturbance Carbon Budget
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

dist_colors = {"forest_loss": "#b71c1c", "fire": "#ff6f00", "litter": "#558b2f", "deadwood": "#5d4037"}
dist_labels = {"forest_loss": "Forest Loss", "fire": "Fire", "litter": "Litter Pool", "deadwood": "Deadwood (CWD)"}

# Total carbon
ax = axes[0]
bars = ax.bar([dist_labels[r] for r in dist["disturbance_type"]],
              dist["total_carbon_MtC"],
              color=[dist_colors[r] for r in dist["disturbance_type"]],
              edgecolor="white")
ax.set_ylabel("Carbon (MtC)", fontsize=10)
ax.set_title("Disturbance & Dead Organic Matter Carbon", fontsize=11, fontweight="bold")
for bar in bars:
    ax.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.2,
            f"{bar.get_height():.2f}", ha="center", fontsize=9)

# CO2 equivalent
ax2 = axes[1]
bars2 = ax2.bar([dist_labels[r] for r in dist["disturbance_type"]],
                dist["total_co2eq_MtCO2"],
                color=[dist_colors[r] for r in dist["disturbance_type"]],
                edgecolor="white")
ax2.set_ylabel("CO₂ Equivalent (MtCO₂)", fontsize=10)
ax2.set_title("Disturbance & DOM Carbon as CO₂ Equivalent", fontsize=11, fontweight="bold")
for bar in bars2:
    ax2.text(bar.get_x()+bar.get_width()/2, bar.get_height()+0.5,
             f"{bar.get_height():.1f}", ha="center", fontsize=9)

# Annotate disturbance total
total_dist = dist[dist["disturbance_type"].isin(["forest_loss","fire"])]["total_carbon_MtC"].sum()
axes[0].text(0.97, 0.97, f"Active disturbance:\n{total_dist:.2f} MtC/yr",
             transform=axes[0].transAxes, ha="right", va="top", fontsize=8,
             bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

plt.suptitle("Carbon in Disturbance & Dead Organic Matter Pools", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Disturbance_Carbon_Budget.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 10 done — Disturbance_Carbon_Budget")

# ════════════════════════════════════════════════════════════════════════════
# FIG 11 — Spatial CV fold performance (ensemble RF + climate model)
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(12, 4))

# Ensemble RF (AGB model)
ax = axes[0]
folds = rf_cv.index + 1
ax.bar(folds, rf_cv["r2"], color="#4caf50", edgecolor="white", label="Fold R²")
ax.axhline(rf_cv["r2"].mean(), color="red", linestyle="--",
           label=f"Mean R² = {rf_cv['r2'].mean():.3f}")
ax.set_xlabel("CV Fold", fontsize=10)
ax.set_ylabel("R²", fontsize=10)
ax.set_title("Ensemble AGB RF — Spatial Block CV", fontsize=11, fontweight="bold")
ax.set_ylim(-0.1, 1.0)
ax.legend(fontsize=9)
ax.text(0.97, 0.05, f"RMSE = {rf_cv['rmse'].mean():.1f} t/ha",
        transform=ax.transAxes, ha="right", fontsize=9,
        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

# Climate model spatial CV
ax2 = axes[1]
ax2.bar(cv_cl["fold"], cv_cl["r2"], color="#2196f3", edgecolor="white", label="Fold R²")
ax2.axhline(cv_cl["r2"].mean(), color="red", linestyle="--",
            label=f"Mean R² = {cv_cl['r2'].mean():.3f}")
ax2.set_xlabel("CV Fold", fontsize=10)
ax2.set_ylabel("R²", fontsize=10)
ax2.set_title("Climate Projection RF — Spatial Block CV", fontsize=11, fontweight="bold")
ax2.set_ylim(-0.1, 1.0)
ax2.legend(fontsize=9)
ax2.text(0.97, 0.05, f"RMSE = {cv_cl['rmse_Mgha'].mean():.1f} Mg/ha",
         transform=ax2.transAxes, ha="right", fontsize=9,
         bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

plt.suptitle("Spatial Block Cross-Validation Performance", fontsize=13, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Spatial_CV_Performance.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 11 done — Spatial_CV_Performance")

# ════════════════════════════════════════════════════════════════════════════
# FIG 12 — SSP Carbon change heatmap (period × SSP)
# ════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(1, 2, figsize=(13, 4))

ssps = ["ssp126", "ssp245", "ssp370", "ssp585"]
periods = ["2021-2050", "2051-2080", "2071-2100"]
change_matrix = np.zeros((len(ssps), len(periods)))
novel_matrix  = np.zeros((len(ssps), len(periods)))
for i, ssp in enumerate(ssps):
    for j, p in enumerate(periods):
        row = proj[(proj.ssp==ssp) & (proj.period==p)]
        if len(row):
            change_matrix[i,j] = row["mean_agb_change_Mgha"].values[0]
            novel_matrix[i,j]  = row["pct_novel_climate"].values[0]

# AGB change heatmap
im1 = axes[0].imshow(change_matrix, cmap="RdYlGn", aspect="auto",
                      vmin=change_matrix.min(), vmax=change_matrix.max())
axes[0].set_xticks(range(len(periods))); axes[0].set_xticklabels(periods, fontsize=9)
axes[0].set_yticks(range(len(ssps))); axes[0].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
axes[0].set_title("Mean AGB Change vs 2020 Baseline (Mg/ha)", fontsize=10, fontweight="bold")
fig.colorbar(im1, ax=axes[0], fraction=0.04)
for i in range(len(ssps)):
    for j in range(len(periods)):
        axes[0].text(j, i, f"{change_matrix[i,j]:+.2f}", ha="center", va="center", fontsize=9)

# Novel climate heatmap
im2 = axes[1].imshow(novel_matrix, cmap="YlOrRd", aspect="auto", vmin=0, vmax=25)
axes[1].set_xticks(range(len(periods))); axes[1].set_xticklabels(periods, fontsize=9)
axes[1].set_yticks(range(len(ssps))); axes[1].set_yticklabels([SSP_LABELS[s] for s in ssps], fontsize=9)
axes[1].set_title("Novel Climate Fraction (%)", fontsize=10, fontweight="bold")
fig.colorbar(im2, ax=axes[1], fraction=0.04)
for i in range(len(ssps)):
    for j in range(len(periods)):
        axes[1].text(j, i, f"{novel_matrix[i,j]:.1f}%", ha="center", va="center", fontsize=9)

plt.suptitle("Climate Scenario Summary — AGB Change & Novel Climate", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "Climate_Scenario_Heatmap.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 12 done — Climate_Scenario_Heatmap")

print(f"\nAll 12 figures saved to {FIG}/")
print("New figures:")
for f in sorted(FIG.glob("*.png")):
    size_kb = f.stat().st_size // 1024
    print(f"  {f.name} ({size_kb} KB)")
