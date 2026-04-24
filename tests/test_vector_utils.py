"""Tests for vector_utils.py."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from forest_carbon.vector_utils import (
    load_points_table,
    load_vector,
    map_categories,
    normalize_category,
    vector_columns,
)

# ---------------------------------------------------------------------------
# load_vector
# ---------------------------------------------------------------------------


def test_load_vector_returns_geodataframe(forest_type_shp: Path) -> None:
    gdf = load_vector(forest_type_shp)
    assert isinstance(gdf, gpd.GeoDataFrame)


def test_load_vector_has_geometry(forest_type_shp: Path) -> None:
    gdf = load_vector(forest_type_shp)
    assert "geometry" in gdf.columns
    assert gdf.geometry.is_valid.all()


# ---------------------------------------------------------------------------
# vector_columns
# ---------------------------------------------------------------------------


def test_vector_columns_returns_expected_names(forest_type_shp: Path) -> None:
    cols = vector_columns(forest_type_shp)
    assert "SUBClASS" in cols
    assert "CLASS" in cols


def test_vector_columns_includes_geometry(forest_type_shp: Path) -> None:
    cols = vector_columns(forest_type_shp)
    assert "geometry" in cols


# ---------------------------------------------------------------------------
# load_points_table
# ---------------------------------------------------------------------------


def test_load_points_table_creates_geodataframe(nfi_csv: Path) -> None:
    gdf = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    assert isinstance(gdf, gpd.GeoDataFrame)


def test_load_points_table_correct_row_count(nfi_csv: Path) -> None:
    gdf = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    assert len(gdf) == 3


def test_load_points_table_default_crs(nfi_csv: Path) -> None:
    gdf = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    assert gdf.crs.to_epsg() == 4326


def test_load_points_table_custom_crs(nfi_csv: Path) -> None:
    gdf = load_points_table(
        nfi_csv,
        longitude_column="longitude",
        latitude_column="latitude",
        crs="EPSG:32646",
    )
    assert gdf.crs.to_epsg() == 32646


def test_load_points_table_preserves_attributes(nfi_csv: Path) -> None:
    gdf = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    assert "AGB" in gdf.columns
    assert "BGB" in gdf.columns


# ---------------------------------------------------------------------------
# normalize_category
# ---------------------------------------------------------------------------


def test_normalize_category_strips_whitespace() -> None:
    assert normalize_category("  Broadleaf  ") == "broadleaf"


def test_normalize_category_lowercases() -> None:
    assert normalize_category("BLUEPINE") == "bluepine"


def test_normalize_category_handles_numeric() -> None:
    result = normalize_category(123)
    assert result == "123"


# ---------------------------------------------------------------------------
# map_categories
# ---------------------------------------------------------------------------


def test_map_categories_basic_lookup() -> None:
    series = pd.Series(["Broadleaf", "Bluepine"])
    lookup = {"Broadleaf": 0.20, "Bluepine": 0.22}
    result = map_categories(series, lookup)
    assert float(result.iloc[0]) == pytest.approx(0.20)
    assert float(result.iloc[1]) == pytest.approx(0.22)


def test_map_categories_case_insensitive() -> None:
    series = pd.Series(["BROADLEAF", "bluepine"])
    lookup = {"Broadleaf": 0.20, "Bluepine": 0.22}
    result = map_categories(series, lookup)
    assert float(result.iloc[0]) == pytest.approx(0.20)
    assert float(result.iloc[1]) == pytest.approx(0.22)


def test_map_categories_default_for_unknown() -> None:
    series = pd.Series(["UnknownType"])
    result = map_categories(series, {"Broadleaf": 0.20}, default=0.0)
    assert float(result.iloc[0]) == pytest.approx(0.0)


def test_map_categories_nan_returns_default() -> None:
    series = pd.Series([np.nan])
    result = map_categories(series, {"Broadleaf": 0.20}, default=-1.0)
    assert float(result.iloc[0]) == pytest.approx(-1.0)


def test_map_categories_output_dtype_float32() -> None:
    series = pd.Series(["Broadleaf"])
    result = map_categories(series, {"Broadleaf": 0.20})
    assert result.dtype == np.float32
