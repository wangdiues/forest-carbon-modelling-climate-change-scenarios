"""
Organize GEE Export Downloads → Correct Project Paths
======================================================
Project : Bhutan Forest Carbon Modelling
Updated : 2026-04-11

USAGE:
    python scripts/organize_gee_downloads.py --drive-folder "C:/Users/DELL/Downloads/Forest_Carbon_Bhutan"

WHAT IT DOES:
    1. Scans your downloaded Google Drive folder for all GEE export files
    2. Moves each file to its correct project path (see ROUTING_MAP below)
    3. Renames GEDI CSV columns to match pipeline config (lon, lat, agb_gedi)
    4. Fixes AGB_2020_100m.tif path (moves from subfolder to expected location)
    5. Prints a final status report of what's present vs still missing

GOOGLE DRIVE FOLDERS TO DOWNLOAD:
    - Forest_Carbon_Bhutan/        → contains EVI, AGB, Hansen, Fire, Sentinel-2, GEDI
    - Forest_Carbon_Bhutan_NPP/   → contains NPP_Bhutan_2014.tif … NPP_Bhutan_2024.tif

    Download both folders and pass either one with --drive-folder.
    Script will search recursively.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

# ---------------------------------------------------------------------------
# Project root
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# ---------------------------------------------------------------------------
# Routing map  {filename_pattern: destination_directory}
# Patterns are matched against the stem (filename without extension),
# case-insensitive, using str.startswith / str.endswith / exact match.
# ---------------------------------------------------------------------------
ROUTING_MAP: list[tuple[str, Path]] = [
    # EVI
    ("EVI_mean_2014_500m",              DATA / "rasters"),
    ("EVI_mean_2020_500m",              DATA / "rasters"),
    ("EVI_slope_2014_2020_500m",        DATA / "rasters"),

    # AGB
    ("AGB_2014_500m",                   DATA / "rasters"),
    ("AGB_2020_500m",                   DATA / "rasters"),

    # GEDI
    ("gedi_l4a_bhutan",                 DATA / "tables" / "GEDI_L2B"),

    # Hansen
    ("Hansen_lossyear",                 DATA / "rasters" / "Disturbances" / "Forest_Loss"),
    ("Hansen_treecover2000",            DATA / "rasters" / "Disturbances" / "Forest_Loss"),

    # Fire
    ("MODIS_BurnedArea_2014_2024",      DATA / "rasters" / "Disturbances" / "Fire"),

    # Sentinel-2
    ("sentinel2_ndvi_30m",              DATA / "rasters" / "Sentinel-2" / "NDVI"),
    ("sentinel2_rededge_30m",           DATA / "rasters" / "Sentinel-2" / "RedEdge"),
]

# NPP files match pattern NPP_Bhutan_{year}
NPP_DIR = DATA / "rasters" / "NPP_2014-2024"

# ---------------------------------------------------------------------------
# AGB_2020_100m fix: move from subfolder to flat rasters/
# ---------------------------------------------------------------------------
AGB_100M_WRONG = DATA / "rasters" / "AGB_2020_100m" / "AGB_2020_100m.tif"
AGB_100M_RIGHT = DATA / "rasters" / "AGB_2020_100m.tif"


def fix_agb_100m_path():
    """Move AGB_2020_100m.tif from subfolder to expected flat path."""
    if AGB_100M_WRONG.exists() and not AGB_100M_RIGHT.exists():
        shutil.move(str(AGB_100M_WRONG), str(AGB_100M_RIGHT))
        print(f"  [FIX] Moved AGB_2020_100m.tif → data/rasters/AGB_2020_100m.tif")
        # Remove empty subfolder
        try:
            AGB_100M_WRONG.parent.rmdir()
        except OSError:
            pass
    elif AGB_100M_RIGHT.exists():
        print(f"  [OK]  AGB_2020_100m.tif already at correct path")
    else:
        print(f"  [--]  AGB_2020_100m.tif not found (skip)")


# ---------------------------------------------------------------------------
# GEDI CSV column rename
# ---------------------------------------------------------------------------
def fix_gedi_columns(csv_path: Path):
    """Rename GEDI CSV columns to match pipeline config."""
    try:
        import pandas as pd
    except ImportError:
        print("  [WARN] pandas not installed — skipping GEDI column rename")
        return

    df = pd.read_csv(csv_path)
    rename = {}

    # GEE sample() exports geometry as .geo JSON or as longitude/latitude columns
    if "longitude" in df.columns:
        rename["longitude"] = "lon"
    if "latitude" in df.columns:
        rename["latitude"] = "lat"
    if "agbd" in df.columns:
        rename["agbd"] = "agb_gedi"

    # Sometimes GEE exports coordinates inside a .geo column — extract if needed
    if ".geo" in df.columns and "lon" not in df.columns:
        import json
        coords = df[".geo"].apply(lambda x: json.loads(x)["coordinates"] if pd.notna(x) else [None, None])
        df["lon"] = coords.apply(lambda c: c[0])
        df["lat"] = coords.apply(lambda c: c[1])
        df = df.drop(columns=[".geo"])
        print(f"  [FIX] Extracted lon/lat from .geo column")

    if rename:
        df = df.rename(columns=rename)
        print(f"  [FIX] Renamed GEDI columns: {rename}")

    # Drop rows with missing biomass
    before = len(df)
    df = df.dropna(subset=["agb_gedi"])
    df = df[df["agb_gedi"] > 0]
    dropped = before - len(df)
    if dropped:
        print(f"  [FIX] Dropped {dropped} rows with null/zero agb_gedi")

    df.to_csv(csv_path, index=False)
    print(f"  [OK]  GEDI CSV ready: {len(df)} valid rows → {csv_path.name}")


# ---------------------------------------------------------------------------
# Route one file to its destination
# ---------------------------------------------------------------------------
def route_file(src: Path) -> bool:
    stem = src.stem.lower()

    # NPP files: NPP_Bhutan_2014 … NPP_Bhutan_2024
    if stem.startswith("npp_bhutan_"):
        dest_dir = NPP_DIR
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        if dest.exists():
            print(f"  [SKIP] {src.name} already exists")
            return True
        shutil.copy2(src, dest)
        print(f"  [MOVE] {src.name} → data/rasters/NPP_2014-2024/")
        return True

    # All other files from ROUTING_MAP
    for pattern, dest_dir in ROUTING_MAP:
        if stem == pattern.lower():
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / src.name
            if dest.exists():
                print(f"  [SKIP] {src.name} already exists")
            else:
                shutil.copy2(src, dest)
                rel = dest.relative_to(ROOT)
                print(f"  [MOVE] {src.name} → {rel}")

            # Post-processing for GEDI
            if stem == "gedi_l4a_bhutan" and src.suffix.lower() == ".csv":
                fix_gedi_columns(dest)

            return True

    return False  # unrecognised file


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Organize GEE downloads into project paths")
    parser.add_argument("--drive-folder", required=True,
                        help="Path to downloaded Google Drive folder (searched recursively)")
    args = parser.parse_args()

    drive_folder = Path(args.drive_folder)
    if not drive_folder.exists():
        print(f"ERROR: folder not found: {drive_folder}")
        return

    print(f"\n{'='*60}")
    print(f"  Scanning: {drive_folder}")
    print(f"{'='*60}")

    # Fix AGB path first
    print("\n[1] Fixing AGB_2020_100m path...")
    fix_agb_100m_path()

    # Route all tif/csv files
    print(f"\n[2] Routing GEE downloads...")
    all_files = list(drive_folder.rglob("*.tif")) + list(drive_folder.rglob("*.csv"))
    routed, skipped = 0, []

    for f in sorted(all_files):
        if route_file(f):
            routed += 1
        else:
            skipped.append(f.name)

    if skipped:
        print(f"\n  [WARN] Unrecognised files (not routed):")
        for s in skipped:
            print(f"    - {s}")

    # Final status report
    print(f"\n{'='*60}")
    print(f"  STATUS REPORT")
    print(f"{'='*60}")

    EXPECTED = {
        "data/rasters/AGB_2014_500m.tif":                       "AGB 2014 (500m)",
        "data/rasters/AGB_2020_500m.tif":                       "AGB 2020 (500m)",
        "data/rasters/AGB_2020_100m.tif":                       "AGB 2020 (100m)",
        "data/rasters/EVI_mean_2014_500m.tif":                  "EVI 2014",
        "data/rasters/EVI_mean_2020_500m.tif":                  "EVI 2020",
        "data/rasters/EVI_slope_2014_2020_500m.tif":            "EVI Slope",
        "data/rasters/Sentinel-2/NDVI/sentinel2_ndvi_30m.tif":  "Sentinel-2 NDVI",
        "data/rasters/Sentinel-2/RedEdge/sentinel2_rededge_30m.tif": "Sentinel-2 RedEdge",
        "data/rasters/Disturbances/Forest_Loss/Hansen_lossyear.tif": "Hansen Loss Year",
        "data/rasters/Disturbances/Forest_Loss/Hansen_treecover2000.tif": "Hansen Treecover",
        "data/rasters/Disturbances/Fire/MODIS_BurnedArea_2014_2024.tif": "MODIS Burned Area",
        "data/tables/GEDI_L2B/gedi_l2b_bhutan.csv":             "GEDI L4A",
        "data/tables/NFI_Field_Data/NFI_plots.csv":              "NFI Full CSV",
        "data/tables/Metadata/Allometric_Coefficients.csv":     "Allometric Coefficients",
    }

    # NPP files
    for yr in range(2014, 2025):
        EXPECTED[f"data/rasters/NPP_2014-2024/NPP_Bhutan_{yr}.tif"] = f"NPP {yr}"

    done, missing = [], []
    for rel_path, label in EXPECTED.items():
        full = ROOT / rel_path
        if full.exists():
            done.append(label)
        else:
            missing.append(label)

    print(f"\n  PRESENT ({len(done)}):")
    for d in done:
        print(f"    [OK]  {d}")

    print(f"\n  MISSING ({len(missing)}):")
    for m in missing:
        print(f"    [--]  {m}")

    print(f"\n  Routed {routed} files from Drive folder.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
