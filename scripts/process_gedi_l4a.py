"""Post-process the GEDI L4A CSV exported from Google Earth Engine.

Usage
-----
    python scripts/process_gedi_l4a.py [--input PATH] [--output PATH]

Defaults
--------
    --input   ~/Downloads/gedi_l4a_bhutan.csv   (GEE Drive download location)
    --output  data/tables/GEDI_L4A/gedi_l4a_bhutan.csv

What this script does
---------------------
1. Renames GEE auto-generated columns:
       longitude / .geo → lon
       latitude          → lat
       agbd              → agb_gedi
2. Drops rows where agb_gedi is null, zero, or > 500 Mg/ha
3. Drops rows with fewer than 2 GEDI acquisitions (unreliable single-pass obs)
4. Writes clean CSV ready for the pipeline (config.tables.gedi_csv)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd


def process(input_path: Path, output_path: Path) -> None:
    print(f"Reading {input_path} ...")
    df = pd.read_csv(input_path)
    n_raw = len(df)
    print(f"  Raw rows: {n_raw}")
    print(f"  Columns:  {list(df.columns)}")

    # GEE exports geometry as a JSON .geo column containing both lon and lat.
    # Extract coordinates from it first if present.
    if ".geo" in df.columns:
        import json
        df["lon"] = df[".geo"].apply(lambda g: json.loads(g)["coordinates"][0])
        df["lat"] = df[".geo"].apply(lambda g: json.loads(g)["coordinates"][1])
        df = df.drop(columns=[".geo"])

    # Handle explicit longitude/latitude column names
    if "longitude" in df.columns:
        df = df.rename(columns={"longitude": "lon"})
    if "latitude" in df.columns:
        df = df.rename(columns={"latitude": "lat"})

    if "lon" not in df.columns or "lat" not in df.columns:
        raise ValueError(
            f"Cannot find lon/lat columns. Found: {list(df.columns)}"
        )

    # Rename AGB column
    if "agbd" in df.columns:
        df = df.rename(columns={"agbd": "agb_gedi"})
    elif "agb_gedi" not in df.columns:
        raise ValueError(f"No 'agbd' or 'agb_gedi' column found. Columns: {list(df.columns)}")

    # Quality filters
    before = len(df)
    df = df[df["agb_gedi"].notna() & (df["agb_gedi"] > 0) & (df["agb_gedi"] <= 500)]
    print(f"  After null/range filter (0 < agb_gedi <= 500): {len(df)} rows dropped {before - len(df)}")

    if "n_acquisitions" in df.columns:
        before = len(df)
        df = df[df["n_acquisitions"] >= 2]
        print(f"  After n_acquisitions >= 2 filter: {len(df)} rows dropped {before - len(df)}")

    # Drop GEE system columns
    system_cols = [c for c in df.columns if c.startswith("system:")]
    df = df.drop(columns=system_cols, errors="ignore")

    # Keep only the columns the pipeline needs
    keep_cols = ["lon", "lat", "agb_gedi"]
    if "n_acquisitions" in df.columns:
        keep_cols.append("n_acquisitions")
    df = df[keep_cols]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"\nWrote {len(df)} rows -> {output_path}")
    print(f"  agb_gedi: mean={df['agb_gedi'].mean():.1f}  "
          f"min={df['agb_gedi'].min():.1f}  max={df['agb_gedi'].max():.1f}")
    print(
        "\nNext step: update config/scenarios.yaml\n"
        "    gedi_csv: data/tables/GEDI_L4A/gedi_l4a_bhutan.csv"
    )


def main() -> None:
    default_input = Path.home() / "Downloads" / "gedi_l4a_bhutan.csv"
    default_output = Path("data/tables/GEDI_L4A/gedi_l4a_bhutan.csv")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",  type=Path, default=default_input)
    parser.add_argument("--output", type=Path, default=default_output)
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input file not found: {args.input}", file=sys.stderr)
        print("Download gedi_l4a_bhutan.csv from Google Drive first.", file=sys.stderr)
        sys.exit(1)

    process(args.input, args.output)


if __name__ == "__main__":
    main()
