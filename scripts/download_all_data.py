"""
Download all missing datasets for the Bhutan Forest Carbon project.

Usage:
    python scripts/download_all_data.py --all
    python scripts/download_all_data.py --slope-aspect
    python scripts/download_all_data.py --soilgrids
    python scripts/download_all_data.py --esa-cci
    python scripts/download_all_data.py --modis-npp
    python scripts/download_all_data.py --sentinel2
    python scripts/download_all_data.py --esa-worldcover
    python scripts/download_all_data.py --disturbances

Authentication Required:
    - NASA Earthdata (GEDI, MODIS NPP, ESA CCI, Hansen GFC): https://urs.earthdata.nasa.gov
    - USGS EarthExplorer (optional for DEM): https://ers.cr.usgs.gov
    - ISRIC/SoilGrids: Free, no auth needed

Set credentials in credentials/earthdata.env:
    EARTHDATA_USERNAME=your_username
    EARTHDATA_PASSWORD=your_password
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import numpy as np
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.warp import calculate_default_transform, reproject

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
RASTERS = ROOT / "data" / "rasters"
SHAPEFILES = ROOT / "data" / "shapefiles"
TABLES = ROOT / "data" / "tables"

# Bhutan bounding box (approximate, used for some portals)
BHUTAN_BOUNDS = {"west": 88.75, "south": 26.7, "east": 92.1, "north": 28.3}

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def load_earthdata_credentials() -> dict[str, str] | None:
    """Load NASA Earthdata credentials from credentials/earthdata.env."""
    env_file = ROOT / "credentials" / "earthdata.env"
    if not env_file.exists():
        return None
    creds = {}
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and "=" in line and not line.startswith("#"):
            key, val = line.split("=", 1)
            creds[key.strip()] = val.strip().strip("\"'")
    if creds.get("EARTHDATA_USERNAME") and creds.get("EARTHDATA_PASSWORD"):
        return creds
    return None


def earthdata_session() -> requests.Session | None:
    """Create a requests session authenticated with NASA Earthdata."""
    creds = load_earthdata_credentials()
    if not creds:
        print("  ⚠ No Earthdata credentials found in credentials/earthdata.env")
        print("    Create that file with EARTHDATA_USERNAME and EARTHDATA_PASSWORD")
        return None
    session = requests.Session()
    session.auth = (creds["EARTHDATA_USERNAME"], creds["EARTHDATA_PASSWORD"])
    # Earthdata requires accepting cookies for redirects
    return session


# ---------------------------------------------------------------------------
# 1. Slope & Aspect (derive from existing DEM)
# ---------------------------------------------------------------------------

def download_slope_aspect():
    """Derive slope and aspect rasters from the existing DEM."""
    dem_path = RASTERS / "Topography" / "SRTM_DEM" / "DEM_Bhutan_12.5NG.tif"
    slope_dir = RASTERS / "Topography" / "Slope"
    aspect_dir = RASTERS / "Topography" / "Aspect"
    slope_out = slope_dir / "srtm_slope_30m.tif"
    aspect_out = aspect_dir / "srtm_aspect_30m.tif"

    if not dem_path.exists():
        print(f"  ❌ DEM not found at {dem_path}")
        return False

    for d in [slope_dir, aspect_dir]:
        d.mkdir(parents=True, exist_ok=True)

    if slope_out.exists() and aspect_out.exists():
        print("  ⏭ Slope and Aspect already exist, skipping.")
        return True

    try:
        import richdem as rd
    except ImportError:
        print("  ⚠ richdem not installed. Install with: pip install richdem")
        print("    Falling back to rasterio-based computation...")
        return _slope_aspect_rasterio(dem_path, slope_out, aspect_out)

    print("  Computing slope and aspect with richdem...")
    dem = rd.LoadGDAL(str(dem_path))
    slope = rd.TerrainAttribute(dem, attrib="slope_riserun")
    aspect = rd.TerrainAttribute(dem, attrib="aspect")
    rd.SaveGDAL(str(slope_out), slope, no_data=-9999)
    rd.SaveGDAL(str(aspect_out), aspect, no_data=-9999)
    print(f"  ✅ Slope: {slope_out}")
    print(f"  ✅ Aspect: {aspect_out}")
    return True


def _slope_aspect_rasterio(dem_path: Path, slope_out: Path, aspect_out: Path) -> bool:
    """Compute slope and aspect using numpy gradients with chunked processing."""
    import gc
    from rasterio.windows import Window

    print("  Reading DEM metadata...")
    with rasterio.open(dem_path) as src:
        nodata = src.nodata if src.nodata is not None else -9999
        transform = src.transform
        crs = src.crs
        height = src.height
        width = src.width
        dtype = src.dtypes[0]

    print(f"  DEM size: {width}×{height}, cell size: {transform.a}m, CRS: {crs}")

    # Use large chunks to fit in memory; need 1-pixel overlap for gradient
    chunk_size = 4000
    overlap = 2  # pixels of overlap for gradient continuity

    res_x = transform.a
    res_y = abs(transform.e)

    # Initialize output rasters
    profile = {
        "driver": "GTiff",
        "height": height,
        "width": width,
        "count": 1,
        "dtype": "float32",
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "compress": "lzw",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
    }

    with rasterio.open(slope_out, "w", **profile) as slope_dst, \
         rasterio.open(aspect_out, "w", **profile) as aspect_dst:

        row_start = 0
        while row_start < height:
            row_end = min(row_start + chunk_size, height)
            # Add overlap for gradient at boundaries
            read_row_start = max(0, row_start - overlap)
            read_row_end = min(height, row_end + overlap)

            win_h = read_row_end - read_row_start
            col_start = 0
            print(f"  Processing rows {row_start}-{row_end}/{height}...")

            while col_start < width:
                col_end = min(col_start + chunk_size, width)
                read_col_start = max(0, col_start - overlap)
                read_col_end = min(width, col_end + overlap)

                # Read chunk
                window = Window(
                    read_col_start, read_row_start,
                    read_col_end - read_col_start,
                    win_h
                )
                with rasterio.open(dem_path) as src:
                    chunk = src.read(1, window=window).astype(np.float64)

                # Mask nodata
                chunk_mask = chunk == nodata
                chunk = chunk.astype(np.float64)
                chunk[chunk_mask] = np.nan

                # Compute gradient
                grad_y, grad_x = np.gradient(chunk, res_y, res_x)

                # Slope in degrees
                slope_chunk = np.arctan(np.sqrt(grad_x**2 + grad_y**2)) * 180 / np.pi
                # Aspect in degrees from north
                aspect_chunk = (270 + np.arctan2(-grad_y, -grad_x) * 180 / np.pi) % 360

                # Restore nodata
                slope_chunk[chunk_mask] = nodata
                aspect_chunk[chunk_mask] = nodata

                # Crop off overlap
                out_row_start = 0 if read_row_start == 0 else overlap
                out_col_start = 0 if read_col_start == 0 else overlap
                write_row_end = row_end - row_start
                write_col_end = col_end - col_start

                write_window = Window(col_start, row_start, write_col_end, write_row_end)
                slope_dst.write(
                    slope_chunk[out_row_start:out_row_start+write_row_end,
                               out_col_start:out_col_start+write_col_end].astype(np.float32),
                    1, window=write_window
                )
                aspect_dst.write(
                    aspect_chunk[out_row_start:out_row_start+write_row_end,
                                out_col_start:out_col_start+write_col_end].astype(np.float32),
                    1, window=write_window
                )

                del chunk, grad_x, grad_y, slope_chunk, aspect_chunk
                gc.collect()

                if col_end >= width:
                    break
                col_start = col_end

            if row_end >= height:
                break
            row_start = row_end

    print(f"  ✅ Slope: {slope_out}")
    print(f"  ✅ Aspect: {aspect_out}")
    return True


# ---------------------------------------------------------------------------
# 2. SoilGrids (ISRIC — no auth required)
# ---------------------------------------------------------------------------

SOILGRIDS_VARIABLES = {
    "SoilGrids_SOC": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/soc/{layer}.tif",
        "layers": ["soc_0-5cm_mean", "soc_5-15cm_mean", "soc_15-30cm_mean",
                    "soc_30-60cm_mean", "soc_60-100cm_mean", "soc_100-200cm_mean"],
        "description": "Soil Organic Carbon content (g/kg)",
    },
    "SoilGrids_Depths": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/ocs/{layer}.tif",
        "layers": ["ocs_0-5cm_mean", "ocs_5-15cm_mean", "ocs_15-30cm_mean",
                    "ocs_30-60cm_mean", "ocs_60-100cm_mean", "ocs_100-200cm_mean"],
        "description": "Organic Carbon Stock (0.1 dag/kg = t/ha per cm)",
    },
    "BulkDensity": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/bdod/{layer}.tif",
        "layers": ["bdod_0-5cm_mean", "bdod_5-15cm_mean", "bdod_15-30cm_mean",
                    "bdod_30-60cm_mean", "bdod_60-100cm_mean", "bdod_100-200cm_mean"],
        "description": "Bulk Density of the Fine Earth (0.01 g/cm³)",
    },
    "pH": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/phh2o/{layer}.tif",
        "layers": ["phh2o_0-5cm_mean", "phh2o_5-15cm_mean", "phh2o_15-30cm_mean",
                    "phh2o_30-60cm_mean", "phh2o_60-100cm_mean", "phh2o_100-200cm_mean"],
        "description": "pH in H2O",
    },
    "CEC": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/cec/{layer}.tif",
        "layers": ["cec_0-5cm_mean", "cec_5-15cm_mean", "cec_15-30cm_mean",
                    "cec_30-60cm_mean", "cec_60-100cm_mean", "cec_100-200cm_mean"],
        "description": "Cation Exchange Capacity (mmol(c)/kg)",
    },
    "Texture": {
        "url_template": "https://files.isric.org/soilgrids/latest/data/clay/{layer}.tif",
        "layers": ["clay_0-5cm_mean", "clay_5-15cm_mean", "clay_15-30cm_mean",
                    "clay_30-60cm_mean", "clay_60-100cm_mean", "clay_100-200cm_mean"],
        "description": "Clay content (< 0.002 mm) — g/kg (add sand/silt as needed)",
    },
}


def download_soilgrids():
    """Download SoilGrids GeoTIFFs from ISRIC."""
    print("  Downloading SoilGrids from ISRIC (no auth required)...")
    session = requests.Session()

    all_ok = True
    for category, info in SOILGRIDS_VARIABLES.items():
        out_dir = RASTERS / "Soil" / category
        out_dir.mkdir(parents=True, exist_ok=True)

        for layer in info["layers"]:
            url = info["url_template"].format(layer=layer)
            out_file = out_dir / f"{layer}.tif"

            if out_file.exists():
                print(f"    ⏭ {layer}.tif already exists")
                continue

            print(f"    ↓ {layer}.tif ...")
            try:
                resp = session.get(url, stream=True, timeout=300)
                resp.raise_for_status()
                with open(out_file, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                print(f"    ✅ {out_file.name} ({out_file.stat().st_size / 1e6:.1f} MB)")
            except Exception as e:
                print(f"    ❌ Failed: {e}")
                all_ok = False

    return all_ok


# ---------------------------------------------------------------------------
# 3. ESA CCI Biomass & EVI (via Earthdata or direct HTTP)
# ---------------------------------------------------------------------------

def download_esa_cci():
    """
    Download ESA CCI Biomass rasters (2014, 2020) for Bhutan.
    These are available from the ESA CCI Biomass portal as GeoTIFFs.
    """
    print("  Downloading ESA CCI Biomass data...")
    print("  Note: These files are large global/continental rasters.")
    print("  Recommended: Download from https://climate.esa.int/en/odp/#/dashboard/biomass")
    print("  Or use the GEE script: scripts/GEE_01_AGB_EVI_Prep.js")
    print("")
    print("  Direct download URLs (if available):")
    print("    https://globbiomass.org/data/products/")
    print("")
    print("  ⚠ Manual download recommended — place files at:")
    print(f"    {RASTERS}/AGB_2014_500m.tif")
    print(f"    {RASTERS}/AGB_2020_500m.tif")
    print(f"    {RASTERS}/EVI_mean_2014_500m.tif")
    print(f"    {RASTERS}/EVI_mean_2020_500m.tif")
    print(f"    {RASTERS}/EVI_slope_2014_2020_500m.tif")
    return False  # Requires manual action


# ---------------------------------------------------------------------------
# 4. MODIS NPP (Earthdata)
# ---------------------------------------------------------------------------

NPP_YEARS = list(range(2014, 2025))


def download_modis_npp():
    """
    Download MODIS NPP (MOD17A3HGF) for Bhutan, 2014–2024.
    Uses NASA LP DAAC download.
    """
    out_dir = RASTERS / "NPP_2014-2024"
    out_dir.mkdir(parents=True, exist_ok=True)

    session = earthdata_session()
    if session is None:
        print("  ⚠ Cannot download NPP without Earthdata credentials.")
        print("  Alternative: Run scripts/GEE_02_NPP_Export.js in GEE Editor.")
        return False

    print("  Downloading MODIS NPP (MOD17A3HGF) from NASA LP DAAC...")
    print("  Note: MODIS NPP is available as HDF5 tiles. You may need to:")
    print("    1. Download the tile covering Bhutan (h26v05)")
    print("    2. Extract the NPP band as GeoTIFF")
    print("  Recommended: Use the GEE export script for pre-clipped GeoTIFFs.")
    print(f"  Expected output: {out_dir}/NPP_Bhutan_{{year}}.tif")
    return False  # Requires GEE or manual HDF subsetting


# ---------------------------------------------------------------------------
# 5. Sentinel-2 NDVI & Red Edge (Earthdata / GEE)
# ---------------------------------------------------------------------------

def download_sentinel2():
    """
    Download Sentinel-2 derived products for Bhutan.
    Recommended: Compute via GEE or download from Copernicus Data Space.
    """
    ndvi_dir = RASTERS / "Sentinel-2" / "NDVI"
    rededge_dir = RASTERS / "Sentinel-2" / "RedEdge"
    ndvi_dir.mkdir(parents=True, exist_ok=True)
    rededge_dir.mkdir(parents=True, exist_ok=True)

    print("  Downloading Sentinel-2 products for Bhutan...")
    print("  Recommended sources:")
    print("    1. Copernicus Data Space: https://dataspace.copernicus.eu/")
    print("    2. Compute via GEE from Sentinel-2 SR collection")
    print("    3. Use the existing GEE script: scripts/GEE_01_AGB_EVI_Prep.js")
    print("")
    print(f"  Expected outputs:")
    print(f"    {ndvi_dir}/sentinel2_ndvi_30m.tif")
    print(f"    {rededge_dir}/sentinel2_rededge_30m.tif")
    return False  # Requires Copernicus auth or GEE


# ---------------------------------------------------------------------------
# 6. ESA WorldCover 2021
# ---------------------------------------------------------------------------

ESA_WORLDCOVER_TILES = [
    "N24E087", "N24E090", "N27E087", "N27E090",  # Bhutan coverage
]


def download_esa_worldcover():
    """Download ESA WorldCover 2021 tiles for Bhutan."""
    out_dir = RASTERS / "LandCover" / "ESA_WorldCover_2021"
    out_dir.mkdir(parents=True, exist_ok=True)

    base_url = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_"
    session = requests.Session()

    for tile in ESA_WORLDCOVER_TILES:
        url = f"{base_url}{tile}_Map.tif"
        out_file = out_dir / f"{tile}_ESA_WorldCover_2021.tif"

        if out_file.exists():
            print(f"    ⏭ {tile} already exists")
            continue

        print(f"    ↓ {tile} ...")
        try:
            resp = session.get(url, stream=True, timeout=600)
            resp.raise_for_status()
            with open(out_file, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"    ✅ {out_file.name} ({out_file.stat().st_size / 1e6:.1f} MB)")
        except Exception as e:
            print(f"    ❌ Failed {tile}: {e}")

    print(f"  Mosaic tiles with: rasterio or gdal_merge.py")
    return True


# ---------------------------------------------------------------------------
# 7. Disturbances (Hansen GFC + MODIS Burned Area)
# ---------------------------------------------------------------------------

def download_disturbances():
    """Download Hansen Global Forest Change and MODIS Burned Area."""
    loss_dir = RASTERS / "Disturbances" / "Forest_Loss"
    fire_dir = RASTERS / "Disturbances" / "Fire"
    loss_dir.mkdir(parents=True, exist_ok=True)
    fire_dir.mkdir(parents=True, exist_ok=True)

    session = earthdata_session()

    # Hansen GFC
    print("  Hansen Global Forest Change (30m):")
    print("    Download from: https://glad.earthdata.nasa.gov/")
    print("    Or: https://storage.googleapis.com/earthenginepartners-hansen/GFC-2023-v1.11/")
    print("    Bhutan tile: HANSEN_GFC-2023-v1.11_loss_2001_2023.tif")
    print(f"    Place at: {loss_dir}/")
    print()

    # MODIS Burned Area (MCD64A1)
    print("  MODIS Burned Area (MCD64A1, 500m):")
    if session is None:
        print("    ⚠ Need Earthdata credentials for NASA LAADSD")
    else:
        print("    Download from: https://ladsweb.modaps.eosdis.nasa.gov/")
        print("    Product: MCD64A1.061 — monthly, tile h26v05")
    print(f"    Place at: {fire_dir}/")
    return False  # Requires manual or Earthdata auth


# ---------------------------------------------------------------------------
# 8. GEDI (ORNL DAAC / NASA Earthdata)
# ---------------------------------------------------------------------------

def download_gedi():
    """Download GEDI L2B/L4A biomass data for Bhutan."""
    out_dir = TABLES / "GEDI_L2B"
    out_dir.mkdir(parents=True, exist_ok=True)

    print("  GEDI Biomass Data (ORNL DAAC / NASA Earthdata):")
    print("    Portal: https://daac.ornl.gov/GEDI/guides/GEDI_L4A_AGB_Density_V2_2.html")
    print("    Earthdata Search: https://search.earthdata.nasa.gov/")
    print("")
    print("    Steps:")
    print("    1. Go to NASA Earthdata Search")
    print("    2. Search for 'GEDI_L4A' (footprint biomass) or 'GEDI_L4B' (gridded)")
    print("    3. Draw bounding box over Bhutan: 88.75–92.1°E, 26.7–28.3°N")
    print("    4. Download H5 files (or CSV if available)")
    print("    5. Extract AGB values and coordinates to CSV")
    print("")
    print(f"    Expected output: {out_dir}/gedi_l2b_bhutan.csv")
    print("    Required columns: lon, lat, agb_gedi")
    return False


# ---------------------------------------------------------------------------
# 9. NFI Full Dataset
# ---------------------------------------------------------------------------

def check_nfi_data():
    """Check if full NFI dataset exists (we only have a sample)."""
    sample_path = TABLES / "NFI_Field_Data" / "NFI_plots_sample.csv"
    full_path = TABLES / "NFI_Field_Data" / "NFI_plots.csv"

    if sample_path.exists():
        import pandas as pd
        df = pd.read_csv(sample_path, nrows=5)
        print(f"  Sample NFI found: {sample_path}")
        print(f"  Columns: {list(df.columns)}")
        print(f"  Rows (sample): {len(df)}")

    if full_path.exists():
        print(f"  ✅ Full NFI dataset found: {full_path}")
        return True
    else:
        print(f"  ❌ Full NFI dataset NOT found at: {full_path}")
        print("  Source: Bhutan's 2nd National Forest Inventory (2021–2022)")
        print("  Contact: Department of Forest and Park Services, Bhutan")
        print("  Required columns per config: longitude, latitude, AGB, BGB, Forest_Type")
        return False


# ---------------------------------------------------------------------------
# Main dispatcher
# ---------------------------------------------------------------------------

DOWNLOADERS = {
    "slope-aspect": ("Slope & Aspect (from DEM)", download_slope_aspect),
    "soilgrids": ("SoilGrids (SOC, BD, pH, CEC, Texture)", download_soilgrids),
    "esa-cci": ("ESA CCI Biomass & EVI", download_esa_cci),
    "modis-npp": ("MODIS NPP 2014–2024", download_modis_npp),
    "sentinel2": ("Sentinel-2 NDVI & Red Edge", download_sentinel2),
    "esa-worldcover": ("ESA WorldCover 2021", download_esa_worldcover),
    "disturbances": ("Hansen GFC + MODIS Burned Area", download_disturbances),
    "gedi": ("GEDI L2B/L4A Biomass", download_gedi),
    "nfi": ("NFI Field Data check", check_nfi_data),
}


def main():
    parser = argparse.ArgumentParser(
        description="Download all data for Bhutan Forest Carbon project"
    )
    parser.add_argument("--all", action="store_true", help="Run all downloaders")
    for key in DOWNLOADERS:
        parser.add_argument(f"--{key}", action="store_true",
                            help=f"Download {DOWNLOADERS[key][0]}")
    args = parser.parse_args()

    # If no args, show help
    if not any([args.all] + [getattr(args, k.replace("-", "_")) for k in DOWNLOADERS]):
        parser.print_help()
        print("\nAvailable datasets:")
        for key, (desc, _) in DOWNLOADERS.items():
            print(f"  --{key:20s} {desc}")
        return

    selected = []
    if args.all:
        selected = list(DOWNLOADERS.keys())
    else:
        for key in DOWNLOADERS:
            if getattr(args, key.replace("-", "_")):
                selected.append(key)

    results = {}
    for key in selected:
        desc, func = DOWNLOADERS[key]
        print(f"\n{'='*60}")
        print(f"  {desc}")
        print(f"{'='*60}")
        try:
            results[key] = func()
        except Exception as e:
            print(f"  ❌ Error: {e}")
            results[key] = False

    # Summary
    print(f"\n{'='*60}")
    print("  DOWNLOAD SUMMARY")
    print(f"{'='*60}")
    for key, ok in results.items():
        status = "✅ Done" if ok else "⚠ Manual action needed"
        print(f"  {DOWNLOADERS[key][0]:40s} {status}")


if __name__ == "__main__":
    main()
