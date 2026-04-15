"""Spatial carbon analysis: Dzongkhag, Protected Areas, PA vs Non-PA."""
import warnings; warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.mask import mask as rio_mask
from shapely.geometry import mapping
from shapely.ops import unary_union
from pathlib import Path

RUN   = Path("outputs/runs/20260413T013431Z_0466625")
C2014 = RUN / "rasters/final_carbon_products/Carbon_CO2_2014.tif"
C2020 = RUN / "rasters/final_carbon_products/Carbon_CO2_2020.tif"
C2024 = RUN / "rasters/final_carbon_products/Carbon_CO2_2024.tif"
SEQ   = RUN / "rasters/final_carbon_products/Annual_Carbon_Sequestration_Rate.tif"
AGB   = Path("outputs/rasters/AGB_Ensemble_100m.tif")
SOC   = Path("data/rasters/Soil/SoilGrids_Depths/ocs_0-30cm_mean.tif")
OUT   = Path("outputs/tables")
OUT.mkdir(parents=True, exist_ok=True)

PA_FULL = {
    "WCNP":  "Wangchuck Centennial National Park",
    "JDWNP": "Jigme Dorji Wangchuch National Park",
    "JSWNP": "Jigme Singye Wangchuck National Park",
    "JKSNR": "Jigme Khesar Strict Nature Reserve",
    "PNP":   "Phrumsengla National Park",
    "RMNP":  "Royal Manas National Park",
    "BWS":   "Bumdeling Wildlife Sanctuary",
    "SWS":   "Sakteng Wildlife Sanctuary",
    "JWS":   "Jomotsangkha Wildlife Sanctuary",
    "PWS":   "Phibsoo Wildlife Sanctuary",
    "RBP":   "Royal Botanical Park",
}


def px_ha(src, lat):
    res = src.res
    return abs(res[0]) * abs(res[1]) * (111320 ** 2) * np.cos(np.radians(lat)) / 10000


def zonal(raster_path, geom):
    """Return (mean_val, total_MtC, area_Mha) with dtype-aware nodata handling."""
    try:
        with rasterio.open(raster_path) as src:
            nd  = src.nodata
            dt  = src.dtypes[0]
            lat = geom.centroid.y
            ha  = px_ha(src, lat)
            # dtype-safe fill value for rio_mask
            if "int" in dt:
                fill = int(nd) if nd is not None else -9999
            else:
                fill = float(nd) if nd is not None else float("nan")
            out, _ = rio_mask(src, [mapping(geom)], crop=True,
                              nodata=fill, all_touched=False)
        d = out[0].astype("float64")
        if nd is not None:
            d[d == float(nd)] = np.nan
        d[d < -1e6] = np.nan
        valid = np.isfinite(d) & (d > 0)
        if not valid.any():
            return np.nan, np.nan, 0.0
        area_Mha  = valid.sum() * ha / 1e6
        mean_val  = float(d[valid].mean())
        total_MtC = float(d[valid].sum() * ha / 1e6)
        return mean_val, total_MtC, area_Mha
    except Exception as e:
        print(f"    WARN zonal({Path(raster_path).name}): {e}")
        return np.nan, np.nan, 0.0


def make_row(geom, label=None):
    c14m, c14t, _   = zonal(C2014, geom)
    c20m, c20t, ar  = zonal(C2020, geom)
    c24m, c24t, _   = zonal(C2024, geom)
    agbm, agbt, _   = zonal(AGB,   geom)
    seqm, seqt, _   = zonal(SEQ,   geom)
    socm, soct, _   = zonal(SOC,   geom)
    chg  = round(c24t - c14t, 3) if np.isfinite(c14t) and np.isfinite(c24t) else np.nan
    chgp = round(chg / c14t * 100, 1) if np.isfinite(chg) and c14t > 0 else np.nan
    cden = round(c20t * 1e6 / (ar * 1e6), 1) if ar > 0 else np.nan
    return {
        "Area_Mha":              round(ar,   3),
        "AGB_mean_t_ha":         round(agbm, 1) if np.isfinite(agbm) else np.nan,
        "AGB_total_MtC":         round(agbt, 3) if np.isfinite(agbt) else np.nan,
        "Carbon_2014_MtC":       round(c14t, 3) if np.isfinite(c14t) else np.nan,
        "Carbon_2020_MtC":       round(c20t, 3) if np.isfinite(c20t) else np.nan,
        "Carbon_2024_MtC":       round(c24t, 3) if np.isfinite(c24t) else np.nan,
        "Change_2014_2024_MtC":  chg,
        "Change_2014_2024_pct":  chgp,
        "C_density_2020_tC_ha":  cden,
        "Seq_rate_tC_ha_yr":     round(seqm, 3) if np.isfinite(seqm) else np.nan,
        "SOC_0_30cm_mean_tC_ha": round(socm, 1) if np.isfinite(socm) else np.nan,
        "SOC_0_30cm_total_MtC":  round(soct, 3) if np.isfinite(soct) else np.nan,
    }


# ── Load shapefiles ────────────────────────────────────────────────────────────
print("Loading shapefiles...")
dzg    = gpd.read_file("data/shapefiles/Administrative/Dzongkhags/Dzongkhag Boundary.shp").to_crs("EPSG:4326")
pa_raw = gpd.read_file("data/shapefiles/Administrative/Protected_Areas/PA_BC.shp").to_crs("EPSG:4326")
is_bc  = pa_raw["PA_name"].str.startswith("BC", na=False)
parks  = pa_raw[~is_bc].dissolve(by="PA_name", aggfunc="first").reset_index()
bio_c  = pa_raw[is_bc].dissolve(by="PA_name", aggfunc="first").reset_index()
print(f"  {len(dzg)} Dzongkhags | {len(parks)} parks/sanctuaries | {len(bio_c)} biological corridors")

# ══════════════════════════════════════════════════════════════════════════════
# 1. DZONGKHAG
# ══════════════════════════════════════════════════════════════════════════════
print("\n[1/3] Dzongkhag zonal stats...")
dz_rows = []
for _, row in dzg.iterrows():
    print(f"  {row['dzongkhag']}...", end=" ", flush=True)
    r = make_row(row.geometry)
    r["Dzongkhag"] = row["dzongkhag"]
    dz_rows.append(r)
    print(f"C2020={r['Carbon_2020_MtC']} SOC={r['SOC_0_30cm_mean_tC_ha']}")

dz_df = pd.DataFrame(dz_rows)
cols  = ["Dzongkhag"] + [c for c in dz_df.columns if c != "Dzongkhag"]
dz_df = dz_df[cols].sort_values("Carbon_2020_MtC", ascending=False).reset_index(drop=True)
dz_df.to_csv(OUT / "dzongkhag_carbon_analysis.csv", index=False)
print(f"  Saved dzongkhag_carbon_analysis.csv")

# ══════════════════════════════════════════════════════════════════════════════
# 2. PROTECTED AREAS
# ══════════════════════════════════════════════════════════════════════════════
print("\n[2/3] Protected Area zonal stats...")
pa_rows = []
for _, row in parks.iterrows():
    code = row["PA_name"]
    print(f"  {code}...", end=" ", flush=True)
    r = make_row(row.geometry)
    r["PA_name"]  = PA_FULL.get(code, code)
    r["PA_code"]  = code
    r["Type"]     = "Park / Sanctuary"
    pa_rows.append(r)
    print(f"C2020={r['Carbon_2020_MtC']} SOC={r['SOC_0_30cm_mean_tC_ha']}")

for _, row in bio_c.iterrows():
    name = row["PA_name"]
    num  = name.replace("BC ", "").strip()
    print(f"  {name}...", end=" ", flush=True)
    r = make_row(row.geometry)
    r["PA_name"]  = f"Biological Corridor {num}"
    r["PA_code"]  = name.replace(" ", "")
    r["Type"]     = "Biological Corridor"
    pa_rows.append(r)
    print(f"C2020={r['Carbon_2020_MtC']} SOC={r['SOC_0_30cm_mean_tC_ha']}")

pa_df = pd.DataFrame(pa_rows)
cols  = ["PA_name","PA_code","Type"] + [c for c in pa_df.columns if c not in ("PA_name","PA_code","Type")]
pa_df = pa_df[cols].sort_values(["Type","Carbon_2020_MtC"], ascending=[True,False]).reset_index(drop=True)
pa_df.to_csv(OUT / "protected_area_carbon_analysis.csv", index=False)
print(f"  Saved protected_area_carbon_analysis.csv")

# ══════════════════════════════════════════════════════════════════════════════
# 3. PA vs NON-PA SUMMARY
# ══════════════════════════════════════════════════════════════════════════════
print("\n[3/3] PA vs Non-PA summary...")
pa_union = unary_union(pa_raw.geometry)
bhutan   = unary_union(dzg.geometry)
outside  = bhutan.difference(pa_union)

zone_rows = []
for label, geom in [("Inside PA", pa_union), ("Outside PA", outside), ("All Bhutan", bhutan)]:
    print(f"  {label}...", end=" ", flush=True)
    r = make_row(geom)
    r["Zone"] = label
    zone_rows.append(r)
    print(f"C2020={r['Carbon_2020_MtC']} area={r['Area_Mha']} SOC={r['SOC_0_30cm_mean_tC_ha']}")

zone_df = pd.DataFrame(zone_rows)
cols    = ["Zone"] + [c for c in zone_df.columns if c != "Zone"]
zone_df = zone_df[cols]
zone_df.to_csv(OUT / "pa_vs_nonpa_carbon_summary.csv", index=False)
print(f"  Saved pa_vs_nonpa_carbon_summary.csv")

print("\n=== ALL DONE ===")
print("\nDZONGKHAG:")
print(dz_df.to_string(index=False))
print("\nPROTECTED AREAS:")
print(pa_df.to_string(index=False))
print("\nPA vs NON-PA:")
print(zone_df.to_string(index=False))
