"""Shared pytest fixtures for the forest_carbon test suite.

Provides reusable synthetic datasets (10×10 pixel GeoTIFFs, minimal CSV
tables, simple shapefiles) so that unit and integration tests can run without
any real remote-sensing data on disk.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_bounds
from shapely.geometry import box

from forest_carbon.config import (
    AppConfig,
    ColumnSettings,
    GEDIColumns,
    ModelingSettings,
    NFIColumns,
    RasterInputs,
    ScienceSettings,
    TableInputs,
    VectorInputs,
)
from forest_carbon.raster_utils import RasterData

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

TEST_CRS = CRS.from_epsg(4326)
# 1°×1° bounding box (90–91°E, 27–28°N) divided into 10×10 pixels
TEST_TRANSFORM = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
TEST_SHAPE = (10, 10)
_RNG = np.random.default_rng(42)


# ---------------------------------------------------------------------------
# Low-level factory (used by fixtures; also importable in test modules)
# ---------------------------------------------------------------------------


def make_raster(
    path: Path,
    data: np.ndarray | None = None,
    *,
    crs: CRS = TEST_CRS,
    transform=TEST_TRANSFORM,
    nodata: float = float("nan"),
    band_names: list[str] | None = None,
) -> Path:
    """Write a small synthetic GeoTIFF and return its path.

    Parameters
    ----------
    path:
        Destination file.  Parent directories are created automatically.
    data:
        2-D or 3-D float32 array.  Defaults to a 10×10 array of random values
        in [50, 300].
    crs:
        Coordinate reference system for the output raster.
    transform:
        Affine transform mapping pixel coordinates to geographic coordinates.
    nodata:
        No-data sentinel value written to the GeoTIFF profile.
    band_names:
        Optional band description strings (one entry per band).
    """
    if data is None:
        data = _RNG.uniform(50, 300, TEST_SHAPE).astype("float32")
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


# ---------------------------------------------------------------------------
# Directory fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def raster_dir(tmp_path: Path) -> Path:
    """Temporary sub-directory dedicated to raster files."""
    d = tmp_path / "rasters"
    d.mkdir()
    return d


# ---------------------------------------------------------------------------
# Individual raster fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def agb_2014_path(raster_dir: Path) -> Path:
    """Uniform 150 t/ha AGB raster for 2014."""
    return make_raster(
        raster_dir / "AGB_2014_500m.tif",
        data=np.full(TEST_SHAPE, 150.0, dtype="float32"),
        band_names=["AGB_2014_t_ha"],
    )


@pytest.fixture()
def agb_2020_path(raster_dir: Path) -> Path:
    """Uniform 170 t/ha AGB raster for 2020."""
    return make_raster(
        raster_dir / "AGB_2020_500m.tif",
        data=np.full(TEST_SHAPE, 170.0, dtype="float32"),
        band_names=["AGB_2020_t_ha"],
    )


@pytest.fixture()
def evi_path(raster_dir: Path) -> Path:
    """Generic EVI raster (reused for 2014, 2020, and slope stand-ins)."""
    return make_raster(
        raster_dir / "EVI.tif",
        data=np.full(TEST_SHAPE, 0.05, dtype="float32"),
    )


@pytest.fixture()
def npp_dir(raster_dir: Path) -> Path:
    """Directory containing 11 synthetic annual NPP rasters (2014–2024)."""
    d = raster_dir / "NPP"
    d.mkdir()
    for year in range(2014, 2025):
        make_raster(
            d / f"NPP_Bhutan_{year}.tif",
            data=_RNG.uniform(200, 600, TEST_SHAPE).astype("float32"),
        )
    return d


@pytest.fixture()
def sample_raster_data() -> RasterData:
    """In-memory RasterData with a single 10×10 float32 band."""
    data = _RNG.uniform(50, 300, (1, *TEST_SHAPE)).astype("float32")
    return RasterData(
        data=data,
        profile={
            "driver": "GTiff",
            "dtype": "float32",
            "width": TEST_SHAPE[1],
            "height": TEST_SHAPE[0],
            "count": 1,
            "crs": TEST_CRS,
            "transform": TEST_TRANSFORM,
            "nodata": float("nan"),
            "compress": "lzw",
        },
        transform=TEST_TRANSFORM,
        crs=TEST_CRS,
        band_names=["band_1"],
    )


# ---------------------------------------------------------------------------
# Vector and tabular fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def forest_type_shp(tmp_path: Path) -> Path:
    """Two-polygon forest type shapefile covering the 10×10 test raster extent."""
    frame = gpd.GeoDataFrame(
        {
            "CLASS": ["Forests", "Forests"],
            "SUBClASS": ["Broadleaf", "Bluepine"],
        },
        geometry=[box(90.0, 27.0, 90.5, 28.0), box(90.5, 27.0, 91.0, 28.0)],
        crs="EPSG:4326",
    )
    path = tmp_path / "forest_type.shp"
    frame.to_file(path)
    return path


@pytest.fixture()
def nfi_csv(tmp_path: Path) -> Path:
    """Minimal NFI CSV with three plot locations inside the test extent."""
    frame = pd.DataFrame(
        {
            "longitude": [90.25, 90.50, 90.75],
            "latitude": [27.25, 27.50, 27.75],
            "AGB": [120.0, 150.0, 180.0],
            "BGB": [30.0, 37.5, 45.0],
            "Forest_Type": ["Broadleaf", "Bluepine", "Broadleaf"],
        }
    )
    path = tmp_path / "nfi.csv"
    frame.to_csv(path, index=False)
    return path


@pytest.fixture()
def gedi_csv(tmp_path: Path, raster_dir: Path) -> Path:
    """GEDI biomass CSV with 20 points and matching auxiliary rasters.

    Also writes dummy Sentinel-2 NDVI/RedEdge, slope, and aspect rasters to
    *raster_dir* so that ensemble_agb can locate predictor inputs.
    """
    for name in (
        "sentinel2_ndvi_30m.tif",
        "sentinel2_rededge_30m.tif",
        "srtm_slope_30m.tif",
        "srtm_aspect_30m.tif",
    ):
        make_raster(raster_dir / name, data=np.full(TEST_SHAPE, 0.5, dtype="float32"))

    lons = _RNG.uniform(90.05, 90.95, 20)
    lats = _RNG.uniform(27.05, 27.95, 20)
    frame = pd.DataFrame(
        {
            "lon": lons,
            "lat": lats,
            "agb_gedi": _RNG.uniform(80, 300, 20),
        }
    )
    path = tmp_path / "gedi.csv"
    frame.to_csv(path, index=False)
    return path


# ---------------------------------------------------------------------------
# AppConfig fixture
# ---------------------------------------------------------------------------


@pytest.fixture()
def minimal_config(
    tmp_path: Path,
    raster_dir: Path,
    agb_2014_path: Path,
    agb_2020_path: Path,
    evi_path: Path,
    nfi_csv: Path,
    forest_type_shp: Path,
    npp_dir: Path,
) -> AppConfig:
    """Minimal AppConfig wired to synthetic tmp_path fixtures.

    All raster, vector, and table paths point to small in-memory files
    created by the supporting fixtures.  The output root is ``tmp_path/outputs``.
    Suitable for running individual pipeline stages without real data.
    """
    outputs = tmp_path / "outputs"
    outputs.mkdir(exist_ok=True)

    # Ensure Sentinel-2, topography, and projected AGB rasters always exist
    for name in (
        "sentinel2_ndvi_30m.tif",
        "sentinel2_rededge_30m.tif",
        "srtm_slope_30m.tif",
        "srtm_aspect_30m.tif",
    ):
        if not (raster_dir / name).exists():
            make_raster(raster_dir / name, data=np.full(TEST_SHAPE, 0.5, dtype="float32"))

    # bgb_estimation preflight requires projected AGB when agb_projection not in stages
    outputs.mkdir(parents=True, exist_ok=True)
    make_raster(
        outputs / "AGB_2024_projected_500m.tif", data=np.full(TEST_SHAPE, 120.0, dtype="float32")
    )

    raster_d = raster_dir

    rasters = RasterInputs(
        agb_2014=str(agb_2014_path),
        agb_2020=str(agb_2020_path),
        agb_2024_projected=str(outputs / "AGB_2024_projected_500m.tif"),
        agb_ensemble_100m=str(outputs / "AGB_Ensemble_100m.tif"),
        bgb_2014=str(outputs / "BGB_2014_500m.tif"),
        bgb_2020=str(outputs / "BGB_2020_500m.tif"),
        bgb_2024=str(outputs / "BGB_2024_500m.tif"),
        bgb_ensemble_100m=str(outputs / "BGB_Ensemble_100m.tif"),
        evi_2014=str(evi_path),
        evi_2020=str(evi_path),
        evi_slope=str(evi_path),
        dem=str(agb_2014_path),
        slope=str(evi_path),
        aspect=str(evi_path),
        sentinel_ndvi=str(raster_d / "sentinel2_ndvi_30m.tif"),
        sentinel_rededge=str(raster_d / "sentinel2_rededge_30m.tif"),
        esa_agb_2020=str(agb_2020_path),
        npp_dir=str(npp_dir),
        npp_pattern="NPP_Bhutan_{year}.tif",
    )
    vectors = VectorInputs(
        forest_type=str(forest_type_shp),
        forest_type_column="SUBClASS",
        forest_mask_column="CLASS",
        forest_mask_values=["Forests"],
    )
    tables = TableInputs(
        nfi_csv=str(nfi_csv),
        gedi_csv=str(tmp_path / "gedi.csv"),
    )
    return AppConfig(
        rasters=rasters,
        vectors=vectors,
        tables=tables,
        science=ScienceSettings(),
        modeling=ModelingSettings(
            cv_folds=2,
            n_estimators=10,
            npp_chunk_size=50,
        ),
        columns=ColumnSettings(
            gedi=GEDIColumns(longitude="lon", latitude="lat", agb_observed="agb_gedi"),
            nfi=NFIColumns(
                longitude="longitude",
                latitude="latitude",
                agb_observed="AGB",
                bgb_observed="BGB",
                forest_type="Forest_Type",
            ),
        ),
        config_path=tmp_path / "config.yaml",
        repo_root=tmp_path,
    )
