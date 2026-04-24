"""Vector and tabular geospatial helpers.

Provides thin wrappers around geopandas for loading spatial data and simple
utilities for normalising and mapping categorical values (e.g. forest types to
root-to-shoot ratios).
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd


def load_vector(path: str | Path) -> gpd.GeoDataFrame:
    """Read any OGR-supported vector file into a GeoDataFrame."""
    return gpd.read_file(path)


def vector_columns(path: str | Path) -> list[str]:
    """Return the column names of a vector file without loading all features."""
    frame = gpd.read_file(path, rows=1)
    return list(frame.columns)


def load_points_table(
    csv_path: str | Path,
    *,
    longitude_column: str,
    latitude_column: str,
    crs: str = "EPSG:4326",
) -> gpd.GeoDataFrame:
    """Load a CSV table of field-plot or sensor observations as a GeoDataFrame.

    Parameters
    ----------
    csv_path:
        Path to the CSV file.
    longitude_column:
        Column name containing longitude (X) coordinates.
    latitude_column:
        Column name containing latitude (Y) coordinates.
    crs:
        EPSG string for the coordinate reference system of the coordinates
        (default: ``"EPSG:4326"`` — WGS 84 geographic).

    Returns
    -------
    gpd.GeoDataFrame
        GeoDataFrame with a Point geometry column built from the coordinate
        columns.  All original CSV columns are preserved.
    """
    frame = pd.read_csv(csv_path)
    return gpd.GeoDataFrame(
        frame,
        geometry=gpd.points_from_xy(frame[longitude_column], frame[latitude_column]),
        crs=crs,
    )


def normalize_category(value: object) -> str:
    """Normalise a category label to lowercase with leading/trailing whitespace stripped."""
    return str(value).strip().lower()


def map_categories(
    series: pd.Series, lookup: dict[str, float], *, default: float = np.nan
) -> pd.Series:
    """Map a categorical pandas Series to float values using a lookup dictionary.

    Category matching is case-insensitive and whitespace-tolerant on both the
    series values and the lookup keys.

    Parameters
    ----------
    series:
        String-valued Series of category labels (e.g. forest type names).
    lookup:
        Mapping of category label → numeric value (e.g. root-to-shoot ratio).
    default:
        Value returned for labels not found in *lookup* and for NaN entries
        (default: ``np.nan``).

    Returns
    -------
    pd.Series
        Float32 Series of the same length as *series*.
    """
    normalized = {normalize_category(key): value for key, value in lookup.items()}

    def _lookup(value: object) -> float:
        if pd.isna(value):
            return default
        return float(normalized.get(normalize_category(value), default))

    return series.map(_lookup).astype("float32")
