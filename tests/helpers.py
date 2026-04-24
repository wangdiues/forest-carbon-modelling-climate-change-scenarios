"""Shared test utilities importable by any test module."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds

TEST_CRS = CRS.from_epsg(4326)
TEST_TRANSFORM = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
TEST_SHAPE = (10, 10)


def make_raster(
    path: Path,
    data: np.ndarray | None = None,
    *,
    crs: CRS = TEST_CRS,
    transform=TEST_TRANSFORM,
    nodata: float = float("nan"),
    band_names: list[str] | None = None,
) -> Path:
    """Write a small synthetic GeoTIFF and return its path."""
    if data is None:
        data = np.random.default_rng(42).uniform(50, 300, TEST_SHAPE).astype("float32")
    if data.ndim == 2:
        data = data[np.newaxis, ...]
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "width": data.shape[2],
        "height": data.shape[1],
        "count": data.shape[0],
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
        "compress": "lzw",
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data)
        if band_names:
            for idx, name in enumerate(band_names, start=1):
                dst.set_band_description(idx, name)
    return path
