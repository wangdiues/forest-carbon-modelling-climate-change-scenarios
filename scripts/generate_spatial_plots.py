"""Generate spatial plots and charts for Dzongkhag, Protected Area, and PA vs Non-PA analyses."""
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from pathlib import Path

OUT = Path("outputs/FINAL/maps")
FIG = Path("outputs/FINAL/figures")
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

dz_df   = pd.read_csv("outputs/tables/dzongkhag_carbon_analysis.csv")
pa_df   = pd.read_csv("outputs/tables/protected_area_carbon_analysis.csv")
zone_df = pd.read_csv("outputs/tables/pa_vs_nonpa_carbon_summary.csv")

dzg    = gpd.read_file("data/shapefiles/Administrative/Dzongkhags/Dzongkhag Boundary.shp").to_crs("EPSG:4326")
pa_shp = gpd.read_file("data/shapefiles/Administrative/Protected_Areas/PA_BC.shp").to_crs("EPSG:4326")

dzg_m = dzg.merge(dz_df, left_on="dzongkhag", right_on="Dzongkhag", how="left")

is_bc = pa_shp["PA_name"].str.startswith("BC", na=False)
parks = pa_shp[~is_bc].copy()
bcs   = pa_shp[is_bc].copy()
bcs["join_name"]   = bcs["PA_name"].str.replace(r"BC\s*(\d+)", r"Biological Corridor \1", regex=True)
parks["join_name"] = parks["PA_name"].map(pa_df.set_index("PA_code")["PA_name"].to_dict())
pa_all = pd.concat([parks, bcs], ignore_index=True)
pa_m   = pa_all.merge(pa_df, left_on="join_name", right_on="PA_name", how="left")


def bhutan_extent(ax, pad=0.05):
    b = dzg.total_bounds
    ax.set_xlim(b[0]-pad, b[2]+pad)
    ax.set_ylim(b[1]-pad, b[3]+pad)
    ax.set_aspect("equal")
    ax.axis("off")


# ── MAP 1: Dzongkhag Carbon Stock 2020 ───────────────────────────────────────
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
bhutan_extent(ax)
ax.set_title("Carbon Stock by Dzongkhag (2020, MtC)", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(OUT / "Dzongkhag_Carbon_Stock_Map.png", dpi=150, bbox_inches="tight")
plt.close()
print("MAP 1 done")

# ── MAP 2: Dzongkhag Carbon Density ──────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
dzg_m.plot(column="C_density_2020_tC_ha", ax=ax, cmap="RdYlGn", legend=False,
           edgecolor="white", linewidth=0.6, missing_kwds={"color": "lightgrey"})
sm2 = ScalarMappable(cmap="RdYlGn", norm=Normalize(vmin=dzg_m["C_density_2020_tC_ha"].min(),
                                                     vmax=dzg_m["C_density_2020_tC_ha"].max()))
sm2.set_array([])
cb2 = fig.colorbar(sm2, ax=ax, fraction=0.025, pad=0.01)
cb2.set_label("Carbon Density (tC/ha)", fontsize=9)
for _, row in dzg_m.iterrows():
    c = row.geometry.centroid
    if pd.notna(row["C_density_2020_tC_ha"]):
        ax.annotate(f"{row['dzongkhag'][:5]}\n{row['C_density_2020_tC_ha']:.0f}",
                    xy=(c.x, c.y), ha="center", va="center", fontsize=5.2)
bhutan_extent(ax)
ax.set_title("Carbon Density by Dzongkhag (2020, tC/ha)", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(OUT / "Dzongkhag_Carbon_Density_Map.png", dpi=150, bbox_inches="tight")
plt.close()
print("MAP 2 done")

# ── MAP 3: Protected Areas carbon density ────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
dzg.plot(ax=ax, color="#e8f5e9", edgecolor="#bbb", linewidth=0.5)
vmin3, vmax3 = pa_m["C_density_2020_tC_ha"].min(), pa_m["C_density_2020_tC_ha"].max()
norm3 = Normalize(vmin=vmin3, vmax=vmax3)
parks_p = pa_m[pa_m["Type"] == "Park / Sanctuary"]
bcs_p   = pa_m[pa_m["Type"] == "Biological Corridor"]
parks_p.plot(column="C_density_2020_tC_ha", ax=ax, cmap="Blues", norm=norm3,
             edgecolor="navy", linewidth=0.9)
bcs_p.plot(column="C_density_2020_tC_ha", ax=ax, cmap="Blues", norm=norm3,
           edgecolor="steelblue", linewidth=0.6, linestyle="--")
sm3 = ScalarMappable(cmap="Blues", norm=norm3)
sm3.set_array([])
cb3 = fig.colorbar(sm3, ax=ax, fraction=0.025, pad=0.01)
cb3.set_label("Carbon Density (tC/ha)", fontsize=9)
p1 = mpatches.Patch(facecolor="steelblue", edgecolor="navy", label="Parks & Sanctuaries")
p2 = mpatches.Patch(facecolor="lightblue", edgecolor="steelblue", label="Biological Corridors")
ax.legend(handles=[p1, p2], loc="lower left", fontsize=8)
bhutan_extent(ax)
ax.set_title("Carbon Density in Protected Areas (2020, tC/ha)", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(OUT / "Protected_Areas_Carbon_Density_Map.png", dpi=150, bbox_inches="tight")
plt.close()
print("MAP 3 done")

# ── MAP 4: PA vs Non-PA overlay ───────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
dzg.plot(ax=ax, color="#f1f8e9", edgecolor="#bbb", linewidth=0.4)
pa_union_gdf = gpd.GeoDataFrame(geometry=[pa_shp.dissolve().geometry.iloc[0]], crs=pa_shp.crs)
pa_union_gdf.plot(ax=ax, color="steelblue", alpha=0.4, edgecolor="navy", linewidth=1.0)
parks_p.plot(ax=ax, color="none", edgecolor="navy", linewidth=1.1)
bcs_p.plot(ax=ax, color="none", edgecolor="steelblue", linewidth=0.8, linestyle="--")
dzg.plot(ax=ax, color="none", edgecolor="#666", linewidth=0.5)
for _, row in dzg_m.iterrows():
    c = row.geometry.centroid
    ax.annotate(row["dzongkhag"][:4], xy=(c.x, c.y), ha="center", va="center",
                fontsize=4.5, color="#333")
# Stats annotations
inside = zone_df[zone_df["Zone"] == "Inside PA"].iloc[0]
outside = zone_df[zone_df["Zone"] == "Outside PA"].iloc[0]
ax.text(0.02, 0.95,
        f"Inside PA:  {inside['C_density_2020_tC_ha']:.0f} tC/ha  |  {inside['Carbon_2020_MtC']:.0f} MtC\n"
        f"Outside PA: {outside['C_density_2020_tC_ha']:.0f} tC/ha  |  {outside['Carbon_2020_MtC']:.0f} MtC",
        transform=ax.transAxes, fontsize=8, va="top",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
p1 = mpatches.Patch(facecolor="steelblue", alpha=0.4, edgecolor="navy", label="Protected Areas")
p2 = mpatches.Patch(facecolor="#f1f8e9", edgecolor="#666", label="Non-Protected Areas")
ax.legend(handles=[p1, p2], loc="lower left", fontsize=8)
bhutan_extent(ax)
ax.set_title("Protected vs Non-Protected Forest Carbon — Bhutan", fontsize=11, fontweight="bold")
plt.tight_layout()
fig.savefig(OUT / "PA_vs_NonPA_Spatial_Map.png", dpi=150, bbox_inches="tight")
plt.close()
print("MAP 4 done")

# ── MAP 5: Dzongkhag Carbon Change 2014-2024 ──────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 5))
dzg_m.plot(column="Change_2014_2024_pct", ax=ax, cmap="Greens", legend=False,
           edgecolor="white", linewidth=0.6, missing_kwds={"color": "lightgrey"})
sm5 = ScalarMappable(cmap="Greens", norm=Normalize(vmin=0, vmax=dzg_m["Change_2014_2024_pct"].max()))
sm5.set_array([])
cb5 = fig.colorbar(sm5, ax=ax, fraction=0.025, pad=0.01)
cb5.set_label("Carbon Change 2014-2024 (%)", fontsize=9)
for _, row in dzg_m.iterrows():
    c = row.geometry.centroid
    if pd.notna(row["Change_2014_2024_pct"]):
        ax.annotate(f"{row['dzongkhag'][:4]}\n+{row['Change_2014_2024_pct']:.0f}%",
                    xy=(c.x, c.y), ha="center", va="center", fontsize=5.0)
bhutan_extent(ax)
ax.set_title("Carbon Stock Change 2014-2024 by Dzongkhag (%)", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(OUT / "Dzongkhag_Carbon_Change_Map.png", dpi=150, bbox_inches="tight")
plt.close()
print("MAP 5 done")

# ════════════════════════════════════════════════════════════════════════════
# CHARTS
# ════════════════════════════════════════════════════════════════════════════

# ── FIG 1: Dzongkhag ranked bar chart ────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(14, 7))
dz_sorted = dz_df.sort_values("Carbon_2020_MtC", ascending=True)
colors = plt.cm.YlGn(np.linspace(0.3, 0.9, len(dz_sorted)))
axes[0].barh(dz_sorted["Dzongkhag"], dz_sorted["Carbon_2020_MtC"], color=colors)
axes[0].set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
axes[0].set_title("Dzongkhag Carbon Stock (2020)", fontsize=11, fontweight="bold")
axes[0].axvline(dz_df["Carbon_2020_MtC"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean")
axes[0].legend(fontsize=8)

dz_sorted2 = dz_df.sort_values("C_density_2020_tC_ha", ascending=True)
colors2 = plt.cm.RdYlGn(np.linspace(0.1, 0.9, len(dz_sorted2)))
axes[1].barh(dz_sorted2["Dzongkhag"], dz_sorted2["C_density_2020_tC_ha"], color=colors2)
axes[1].set_xlabel("Carbon Density (tC/ha)", fontsize=10)
axes[1].set_title("Dzongkhag Carbon Density (2020)", fontsize=11, fontweight="bold")
axes[1].axvline(dz_df["C_density_2020_tC_ha"].mean(), color="red", linestyle="--", alpha=0.7, label="Mean")
axes[1].legend(fontsize=8)

plt.suptitle("Carbon Distribution Across Bhutan's 20 Dzongkhags", fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
fig.savefig(FIG / "Dzongkhag_Carbon_Comparison.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 1 done")

# ── FIG 2: PA carbon stocks ranked ───────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 8))
pa_parks = pa_df[pa_df["Type"] == "Park / Sanctuary"].sort_values("Carbon_2020_MtC", ascending=True)
pa_bcs   = pa_df[pa_df["Type"] == "Biological Corridor"].sort_values("Carbon_2020_MtC", ascending=True)
pa_plot  = pd.concat([pa_bcs, pa_parks])
colors_pa = ["#4472c4" if t == "Park / Sanctuary" else "#70ad47" for t in pa_plot["Type"]]
bars = ax.barh(pa_plot["PA_name"], pa_plot["Carbon_2020_MtC"], color=colors_pa, edgecolor="white", linewidth=0.4)
ax.set_xlabel("Carbon Stock 2020 (MtC)", fontsize=10)
ax.set_title("Carbon Stock in Bhutan's Protected Areas & Biological Corridors (2020)", fontsize=11, fontweight="bold")
p1 = mpatches.Patch(color="#4472c4", label="Parks & Sanctuaries")
p2 = mpatches.Patch(color="#70ad47", label="Biological Corridors")
ax.legend(handles=[p1, p2], fontsize=9)
for bar, val in zip(bars, pa_plot["Carbon_2020_MtC"]):
    ax.text(val + 0.2, bar.get_y() + bar.get_height()/2, f"{val:.1f}", va="center", fontsize=7)
plt.tight_layout()
fig.savefig(FIG / "Protected_Areas_Carbon_Stocks.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 2 done")

# ── FIG 3: PA vs Non-PA comparison ───────────────────────────────────────────
fig, axes = plt.subplots(1, 3, figsize=(14, 5))
zones = zone_df[zone_df["Zone"].isin(["Inside PA", "Outside PA"])]
zone_colors = ["#4472c4", "#ed7d31"]

# Carbon density
axes[0].bar(zones["Zone"], zones["C_density_2020_tC_ha"], color=zone_colors, edgecolor="white", width=0.5)
axes[0].set_ylabel("tC/ha", fontsize=10)
axes[0].set_title("Carbon Density (2020)", fontsize=11, fontweight="bold")
for i, (_, row) in enumerate(zones.iterrows()):
    axes[0].text(i, row["C_density_2020_tC_ha"] + 1, f"{row['C_density_2020_tC_ha']:.1f}",
                 ha="center", fontsize=10, fontweight="bold")
axes[0].set_ylim(0, zones["C_density_2020_tC_ha"].max() * 1.2)

# Total carbon stock
axes[1].bar(zones["Zone"], zones["Carbon_2020_MtC"], color=zone_colors, edgecolor="white", width=0.5)
axes[1].set_ylabel("MtC", fontsize=10)
axes[1].set_title("Total Carbon Stock (2020)", fontsize=11, fontweight="bold")
for i, (_, row) in enumerate(zones.iterrows()):
    axes[1].text(i, row["Carbon_2020_MtC"] + 2, f"{row['Carbon_2020_MtC']:.1f}",
                 ha="center", fontsize=10, fontweight="bold")
axes[1].set_ylim(0, zones["Carbon_2020_MtC"].max() * 1.2)

# Carbon change 2014-2024
axes[2].bar(zones["Zone"], zones["Change_2014_2024_pct"], color=zone_colors, edgecolor="white", width=0.5)
axes[2].set_ylabel("Change (%)", fontsize=10)
axes[2].set_title("Carbon Change 2014-2024 (%)", fontsize=11, fontweight="bold")
for i, (_, row) in enumerate(zones.iterrows()):
    axes[2].text(i, row["Change_2014_2024_pct"] + 0.2, f"+{row['Change_2014_2024_pct']:.1f}%",
                 ha="center", fontsize=10, fontweight="bold")
axes[2].set_ylim(0, zones["Change_2014_2024_pct"].max() * 1.3)

plt.suptitle("Protected Areas vs Non-Protected Areas — Forest Carbon Comparison", fontsize=12, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "PA_vs_NonPA_Carbon_Comparison.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 3 done")

# ── FIG 4: Sequestration rate by Dzongkhag ───────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 7))
dz_seq = dz_df.sort_values("Seq_rate_tC_ha_yr", ascending=True)
colors_seq = plt.cm.Greens(np.linspace(0.3, 0.9, len(dz_seq)))
ax.barh(dz_seq["Dzongkhag"], dz_seq["Seq_rate_tC_ha_yr"], color=colors_seq)
ax.axvline(dz_df["Seq_rate_tC_ha_yr"].mean(), color="red", linestyle="--", alpha=0.8,
           label=f"Mean = {dz_df['Seq_rate_tC_ha_yr'].mean():.2f} tC/ha/yr")
ax.set_xlabel("Net Sequestration Rate (tC/ha/yr)", fontsize=10)
ax.set_title("Annual Carbon Sequestration Rate by Dzongkhag", fontsize=12, fontweight="bold")
ax.legend(fontsize=9)
for i, (_, row) in enumerate(dz_seq.iterrows()):
    ax.text(row["Seq_rate_tC_ha_yr"] + 0.01, i, f"{row['Seq_rate_tC_ha_yr']:.3f}", va="center", fontsize=7)
plt.tight_layout()
fig.savefig(FIG / "Dzongkhag_Sequestration_Rate.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 4 done")

# ── FIG 5: Carbon pool breakdown PA type ────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
by_type = pa_df.groupby("Type").agg(
    AGB=("AGB_total_MtC", "sum"),
    SOC=("SOC_0_30cm_total_MtC", "sum"),
    Area=("Area_Mha", "sum")
).reset_index()
x = np.arange(len(by_type))
w = 0.3
b1 = ax.bar(x - w/2, by_type["AGB"], width=w, label="AGB (MtC)", color="#2196F3")
b2 = ax.bar(x + w/2, by_type["SOC"], width=w, label="SOC 0-30cm (MtC)", color="#795548")
ax.set_xticks(x)
ax.set_xticklabels(by_type["Type"], fontsize=10)
ax.set_ylabel("Carbon Stock (MtC)", fontsize=10)
ax.set_title("AGB vs SOC Carbon Stocks by Protected Area Type", fontsize=11, fontweight="bold")
ax.legend(fontsize=9)
for bar in [*b1, *b2]:
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
            f"{bar.get_height():.0f}", ha="center", fontsize=9, fontweight="bold")
plt.tight_layout()
fig.savefig(FIG / "PA_Type_Carbon_Pool_Breakdown.png", dpi=150, bbox_inches="tight")
plt.close()
print("FIG 5 done")

print(f"\nAll plots saved:")
print(f"  Maps: {OUT}")
print(f"  Figures: {FIG}")
