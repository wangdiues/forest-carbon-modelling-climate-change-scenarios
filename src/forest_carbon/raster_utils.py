"""Raster I/O, alignment, and sampling helpers.

All rasters are read and written as float32 GeoTIFFs with LZW compression.
Masked (no-data) pixels are normalised to ``np.nan`` on read so that
downstream arithmetic and statistics use a single sentinel value.

Typical usage::

    from forest_carbon.raster_utils import open_raster, write_raster, align_raster_to_reference

    agb_2020 = open_raster("data/rasters/AGB_2020_500m.tif")
    agb_2014 = align_raster_to_reference("data/rasters/AGB_2014_500m.tif", agb_2020)
    diff = agb_2020.data[0] - agb_2014.data[0]
    write_raster("outputs/AGB_diff.tif", diff, agb_2020.profile, band_names=["AGB_change_t_ha"])
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject


@dataclass(slots=True)
class RasterData:
    """Container for an in-memory raster with its geospatial metadata.

    Attributes
    ----------
    data:
        3-D float32 array of shape ``(bands, height, width)``.  No-data pixels
        are represented as ``np.nan``.
    profile:
        rasterio-compatible profile dictionary (driver, CRS, transform, …).
    transform:
        Affine transform mapping pixel indices to geographic coordinates.
    crs:
        Coordinate reference system of the raster.
    band_names:
        Human-readable description for each band (length == ``band_count``).
    path:
        Original file path if the object was loaded from disk; ``None``
        for in-memory objects.
    """

    data: np.ndarray
    profile: dict[str, Any]
    transform: Any
    crs: Any
    band_names: list[str]
    path: Path | None = None

    @property
    def band_count(self) -> int:
        """Number of bands in the raster."""
        return int(self.data.shape[0])

    @property
    def height(self) -> int:
        """Number of rows (pixels in the Y direction)."""
        return int(self.data.shape[1])

    @property
    def width(self) -> int:
        """Number of columns (pixels in the X direction)."""
        return int(self.data.shape[2])


def _to_resampling(name: str) -> Resampling:
    try:
        return Resampling[name]
    except KeyError as error:
        raise ValueError(f"Unsupported resampling method: {name}") from error


def assert_rasters_aligned(source: RasterData, reference: RasterData, label: str = "") -> None:
    """Raise :class:`ValueError` if *source* and *reference* do not share a common grid.

    Call this before performing pixel-wise arithmetic (addition, multiplication,
    etc.) between two :class:`RasterData` objects to catch grid mismatches early
    rather than silently producing NaN-filled or shape-mismatched results.

    Parameters
    ----------
    source:
        The raster whose alignment is being verified.
    reference:
        The reference grid that *source* must match.
    label:
        Optional descriptor (e.g. ``"AGB 2014 vs AGB 2020"``) included in the
        error message to aid debugging.

    Raises
    ------
    ValueError
        When *source* and *reference* differ in width, height, transform,
        or CRS.
    """
    if not raster_matches_reference(source, reference):
        prefix = f"{label}: " if label else ""
        raise ValueError(
            f"{prefix}Rasters are not aligned. "
            f"source=({source.width}×{source.height}, {source.crs}), "
            f"reference=({reference.width}×{reference.height}, {reference.crs})."
        )


def open_raster(path: str | Path) -> RasterData:
    """Read a GeoTIFF (or any rasterio-supported format) into a :class:`RasterData`.

    Masked / no-data pixels are filled with ``np.nan``.  The output array is
    always cast to float32 and shaped ``(bands, height, width)``.

    Parameters
    ----------
    path:
        Path to the source raster file.

    Returns
    -------
    RasterData
        In-memory representation of the raster with geospatial metadata.
    """
    raster_path = Path(path)
    with rasterio.open(raster_path) as dataset:
        data = dataset.read(masked=True)
        if data.ndim == 2:
            data = data[np.newaxis, ...]
        # Cast masked integer rasters before filling so NaN is a valid sentinel.
        float_data: np.ndarray = np.asarray(
            np.ma.asarray(data, dtype="float32").filled(np.nan),
            dtype="float32",
        )
        profile = dataset.profile.copy()
        profile.update(dtype="float32", count=float_data.shape[0], compress="lzw")
        band_names = [
            description if description else f"band_{index + 1}"
            for index, description in enumerate(dataset.descriptions)
        ]
        return RasterData(
            data=float_data,
            profile=profile,
            transform=dataset.transform,
            crs=dataset.crs,
            band_names=band_names,
            path=raster_path,
        )


def raster_matches_reference(source: RasterData, reference: RasterData) -> bool:
    """Return ``True`` when *source* and *reference* share extent, resolution, and CRS.

    Two rasters match when they have identical width, height, affine transform,
    and coordinate reference system.  Band count is *not* checked.
    """
    return (
        source.width == reference.width
        and source.height == reference.height
        and source.transform == reference.transform
        and source.crs == reference.crs
    )


def align_raster_to_reference(
    source: str | Path | RasterData,
    reference: RasterData,
    *,
    resampling: str = "bilinear",
) -> RasterData:
    """Reproject and snap *source* to the grid of *reference*.

    If *source* already matches *reference* (same extent, resolution, CRS) it is
    returned unchanged without any reprojection.

    Parameters
    ----------
    source:
        Source raster — a file path or an existing :class:`RasterData`.
    reference:
        Target grid that *source* will be warped to.
    resampling:
        Resampling algorithm name accepted by :class:`rasterio.enums.Resampling`
        (e.g. ``"bilinear"``, ``"nearest"``, ``"cubic"``).

    Returns
    -------
    RasterData
        Raster aligned to *reference*'s grid.  Out-of-bounds areas are filled
        with ``np.nan``.
    """
    source_raster = source if isinstance(source, RasterData) else open_raster(source)
    if raster_matches_reference(source_raster, reference):
        return source_raster

    destination = np.full(
        (source_raster.band_count, reference.height, reference.width),
        np.nan,
        dtype="float32",
    )
    resampling_method = _to_resampling(resampling)
    for band_index in range(source_raster.band_count):
        reproject(
            source=source_raster.data[band_index],
            destination=destination[band_index],
            src_transform=source_raster.transform,
            src_crs=source_raster.crs,
            src_nodata=np.nan,
            dst_transform=reference.transform,
            dst_crs=reference.crs,
            dst_nodata=np.nan,
            resampling=resampling_method,
        )

    profile = reference.profile.copy()
    profile.update(count=source_raster.band_count, dtype="float32", compress="lzw")
    return RasterData(
        data=destination,
        profile=profile,
        transform=reference.transform,
        crs=reference.crs,
        band_names=source_raster.band_names,
        path=source_raster.path,
    )


def write_raster(
    path: str | Path,
    data: np.ndarray,
    reference_profile: dict[str, Any],
    *,
    band_names: list[str] | None = None,
    nodata: float = np.nan,
) -> Path:
    """Write *data* to a LZW-compressed float32 GeoTIFF.

    Parameters
    ----------
    path:
        Destination file path.  Parent directories are created automatically.
    data:
        2-D ``(height, width)`` or 3-D ``(bands, height, width)`` array.
        A 2-D array is promoted to a single-band 3-D array before writing.
    reference_profile:
        rasterio profile used as the base for the output metadata (CRS,
        transform, etc.).  Driver, dtype, count, nodata, and compression are
        always overridden.
    band_names:
        Optional list of band description strings.  If provided, its length
        must equal the number of bands in *data*.
    nodata:
        Sentinel value for missing pixels (default: ``np.nan``).

    Returns
    -------
    Path
        The resolved absolute path of the written file.
    """
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if data.ndim == 2:
        data = data[np.newaxis, ...]

    profile = reference_profile.copy()
    if not profile.get("tiled", False):
        profile.pop("blockxsize", None)
        profile.pop("blockysize", None)
    elif "blockxsize" in profile or "blockysize" in profile:
        profile["tiled"] = True
    profile.update(
        driver="GTiff",
        height=data.shape[1],
        width=data.shape[2],
        count=data.shape[0],
        dtype="float32",
        nodata=nodata,
        compress="lzw",
    )

    with rasterio.open(output_path, "w", **profile) as dataset:
        dataset.write(data.astype("float32"))
        if band_names:
            for band_index, name in enumerate(band_names, start=1):
                dataset.set_band_description(band_index, name)
    return output_path


def pixel_area_hectares(profile: dict[str, Any]) -> float:
    """Return the area of a single pixel in hectares.

    Derived from the absolute product of the X and Y pixel sizes stored in the
    affine transform.  For projected CRS (metres) this gives the correct area
    directly.  For geographic CRS (degrees) the result is in "degree-hectares"
    and must be converted to true area using a local scale factor.

    Parameters
    ----------
    profile:
        rasterio profile containing an ``"transform"`` key.
    """
    transform = profile["transform"]
    crs = profile.get("crs")
    if crs is not None and crs.is_geographic:
        warnings.warn(
            f"CRS is geographic ({crs}). pixel_area_hectares returns degree-hectares, "
            "not true hectares. Reproject to an equal-area CRS (e.g. UTM) for "
            "accurate area and carbon-stock calculations.",
            UserWarning,
            stacklevel=2,
        )
    return float(abs(float(transform.a) * float(transform.e)) / 10_000.0)


def pixel_area_array_hectares(profile: dict[str, Any]) -> np.ndarray:
    """Return a 2-D array of geodesic pixel areas in hectares, one per raster cell.

    For **projected CRS** (metre-based), every pixel has the same area, derived
    directly from the affine transform.

    For **geographic CRS** (degree-based, e.g. EPSG:4326), pixel area varies by
    latitude and is computed using the WGS84 geodesic via ``pyproj.Geod``.  This
    eliminates the ~10–20% systematic error in national carbon-stock totals that
    results from treating degree² as if they were metre².

    Parameters
    ----------
    profile:
        rasterio profile containing ``"transform"``, ``"height"``, ``"width"``,
        and optionally ``"crs"``.

    Returns
    -------
    np.ndarray
        2-D float64 array of shape ``(height, width)`` with pixel areas in ha.
    """
    from pyproj import Geod

    transform = profile["transform"]
    height = int(profile["height"])
    width = int(profile["width"])
    crs = profile.get("crs")

    if crs is None or not crs.is_geographic:
        area_ha = abs(transform.a * transform.e) / 10_000.0
        return np.full((height, width), area_ha, dtype="float64")

    geod = Geod(ellps="WGS84")
    dx = abs(float(transform.a))
    abs(float(transform.e))

    row_areas = np.empty(height, dtype="float64")
    for row_idx in range(height):
        lat_top = float(transform.f) + float(transform.e) * row_idx
        lat_bot = lat_top + float(transform.e)  # transform.e is negative
        lons = [0.0, dx, dx, 0.0]
        lats = [lat_top, lat_top, lat_bot, lat_bot]
        area_m2, _ = geod.polygon_area_perimeter(lons, lats)
        row_areas[row_idx] = abs(area_m2) / 10_000.0

    return np.broadcast_to(row_areas[:, np.newaxis], (height, width)).copy()


def sample_rasters(raster_paths: dict[str, Path], points: gpd.GeoDataFrame) -> pd.DataFrame:
    """Extract pixel values from multiple rasters at point locations.

    Points are reprojected to each raster's CRS before sampling so that
    mixed-CRS inputs are handled transparently.

    Parameters
    ----------
    raster_paths:
        Mapping of column name → raster file path.  Each raster contributes
        one column to the returned DataFrame.
    points:
        GeoDataFrame of sample locations.

    Returns
    -------
    pd.DataFrame
        DataFrame with one column per entry in *raster_paths*.  Rows correspond
        to the input *points* in order.  Points that fall outside the raster
        extent are represented as ``np.nan``.
    """
    samples: dict[str, pd.Series] = {}
    for column_name, raster_path in raster_paths.items():
        with rasterio.open(raster_path) as dataset:
            reprojected = points.to_crs(dataset.crs)
            coordinates = [(geom.x, geom.y) for geom in reprojected.geometry]
            nd = dataset.nodata
            values = []
            for v in dataset.sample(coordinates):
                if not len(v):
                    values.append(np.nan)
                    continue
                raw = float(v[0])
                values.append(np.nan if (nd is not None and raw == float(nd)) else raw)
            samples[column_name] = pd.Series(values, index=points.index, dtype="float32")
    return pd.DataFrame(samples)
