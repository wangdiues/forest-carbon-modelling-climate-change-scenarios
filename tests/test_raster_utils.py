"""Tests for raster_utils.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.errors import RasterioIOError
from rasterio.transform import from_bounds

from forest_carbon.raster_utils import (
    RasterData,
    align_raster_to_reference,
    assert_rasters_aligned,
    open_raster,
    pixel_area_array_hectares,
    pixel_area_hectares,
    raster_matches_reference,
    sample_rasters,
    write_raster,
)
from tests.conftest import TEST_CRS, TEST_SHAPE, make_raster

# ---------------------------------------------------------------------------
# open_raster
# ---------------------------------------------------------------------------


def test_open_raster_returns_float32(agb_2014_path: Path) -> None:
    rd = open_raster(agb_2014_path)
    assert rd.data.dtype == np.float32


def test_open_raster_dimensions(agb_2014_path: Path) -> None:
    rd = open_raster(agb_2014_path)
    assert rd.band_count == 1
    assert rd.width == TEST_SHAPE[1]
    assert rd.height == TEST_SHAPE[0]


def test_open_raster_reads_band_description(agb_2014_path: Path) -> None:
    rd = open_raster(agb_2014_path)
    assert rd.band_names == ["AGB_2014_t_ha"]


def test_open_raster_unnamed_bands_use_default(raster_dir: Path) -> None:
    path = make_raster(raster_dir / "noname.tif")
    rd = open_raster(path)
    assert rd.band_names == ["band_1"]


def test_open_raster_records_source_path(agb_2014_path: Path) -> None:
    rd = open_raster(agb_2014_path)
    assert rd.path == agb_2014_path


def test_open_raster_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(RasterioIOError):
        open_raster(tmp_path / "nonexistent.tif")


def test_open_raster_uint_raster_with_nodata_is_cast_before_nan_fill(tmp_path: Path) -> None:
    path = tmp_path / "uint_masked.tif"
    data = np.array([[1, 0], [3, 4]], dtype="uint32")
    profile = {
        "driver": "GTiff",
        "dtype": "uint32",
        "width": 2,
        "height": 2,
        "count": 1,
        "crs": TEST_CRS,
        "transform": from_bounds(90.0, 27.0, 91.0, 28.0, 2, 2),
        "nodata": 0,
    }
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(data, 1)

    rd = open_raster(path)
    assert rd.data.dtype == np.float32
    assert np.isnan(rd.data[0, 0, 1])
    assert rd.data[0, 1, 0] == pytest.approx(3.0)


# ---------------------------------------------------------------------------
# write_raster
# ---------------------------------------------------------------------------


def test_write_raster_creates_file(sample_raster_data: RasterData, tmp_path: Path) -> None:
    out = tmp_path / "out.tif"
    write_raster(out, sample_raster_data.data, sample_raster_data.profile)
    assert out.exists()


def test_write_raster_roundtrip_values(sample_raster_data: RasterData, tmp_path: Path) -> None:
    out = tmp_path / "rt.tif"
    write_raster(out, sample_raster_data.data, sample_raster_data.profile)
    reopened = open_raster(out)
    np.testing.assert_allclose(reopened.data, sample_raster_data.data, rtol=1e-5)


def test_write_raster_roundtrip_band_names(sample_raster_data: RasterData, tmp_path: Path) -> None:
    out = tmp_path / "named.tif"
    write_raster(out, sample_raster_data.data, sample_raster_data.profile, band_names=["my_band"])
    reopened = open_raster(out)
    assert reopened.band_names == ["my_band"]


def test_write_raster_creates_parent_directories(
    sample_raster_data: RasterData, tmp_path: Path
) -> None:
    out = tmp_path / "deep" / "nested" / "dir" / "out.tif"
    write_raster(out, sample_raster_data.data, sample_raster_data.profile)
    assert out.exists()


def test_write_raster_2d_input_is_promoted(sample_raster_data: RasterData, tmp_path: Path) -> None:
    out = tmp_path / "2d.tif"
    # squeeze to 2-D
    data_2d = sample_raster_data.data[0]
    write_raster(out, data_2d, sample_raster_data.profile)
    reopened = open_raster(out)
    assert reopened.band_count == 1


# ---------------------------------------------------------------------------
# raster_matches_reference
# ---------------------------------------------------------------------------


def test_raster_matches_reference_same_object(sample_raster_data: RasterData) -> None:
    assert raster_matches_reference(sample_raster_data, sample_raster_data)


def test_raster_matches_reference_copy(sample_raster_data: RasterData, tmp_path: Path) -> None:
    path = tmp_path / "copy.tif"
    write_raster(path, sample_raster_data.data, sample_raster_data.profile)
    copy = open_raster(path)
    assert raster_matches_reference(copy, sample_raster_data)


def test_raster_does_not_match_different_size(raster_dir: Path) -> None:
    small_t = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
    large_t = from_bounds(90.0, 27.0, 91.0, 28.0, 20, 20)
    small = open_raster(make_raster(raster_dir / "sz_small.tif", transform=small_t))
    large = open_raster(
        make_raster(
            raster_dir / "sz_large.tif",
            data=np.ones((20, 20), dtype="float32"),
            transform=large_t,
        )
    )
    assert not raster_matches_reference(small, large)


# ---------------------------------------------------------------------------
# align_raster_to_reference
# ---------------------------------------------------------------------------


def test_align_raster_already_aligned_is_noop(
    sample_raster_data: RasterData, tmp_path: Path
) -> None:
    path = tmp_path / "src.tif"
    write_raster(path, sample_raster_data.data, sample_raster_data.profile)
    aligned = align_raster_to_reference(path, sample_raster_data)
    assert raster_matches_reference(aligned, sample_raster_data)


def test_align_raster_accepts_rasterdata_input(sample_raster_data: RasterData) -> None:
    aligned = align_raster_to_reference(sample_raster_data, sample_raster_data)
    assert raster_matches_reference(aligned, sample_raster_data)


def test_align_raster_invalid_resampling_raises(raster_dir: Path) -> None:
    # Two rasters with different sizes so the early-return shortcut is not taken
    small_t = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
    large_t = from_bounds(90.0, 27.0, 91.0, 28.0, 20, 20)
    source = open_raster(make_raster(raster_dir / "rs_src.tif", transform=small_t))
    ref = open_raster(
        make_raster(
            raster_dir / "rs_ref.tif", data=np.ones((20, 20), dtype="float32"), transform=large_t
        )
    )
    with pytest.raises(ValueError, match="Unsupported resampling"):
        align_raster_to_reference(source, ref, resampling="nonsense")


# ---------------------------------------------------------------------------
# pixel_area_hectares
# ---------------------------------------------------------------------------


def test_pixel_area_hectares_positive(sample_raster_data: RasterData) -> None:
    with pytest.warns(UserWarning, match="CRS is geographic"):
        area = pixel_area_hectares(sample_raster_data.profile)
    assert area > 0


def test_pixel_area_hectares_value(sample_raster_data: RasterData) -> None:
    # 1°×1° split into 10×10 → each pixel = 0.1°×0.1°
    # abs(0.1 * -0.1) / 10000 = 1e-6 ha
    with pytest.warns(UserWarning, match="CRS is geographic"):
        area = pixel_area_hectares(sample_raster_data.profile)
    assert pytest.approx(area, rel=1e-5) == 1e-6


# ---------------------------------------------------------------------------
# pixel_area_array_hectares
# ---------------------------------------------------------------------------


def test_pixel_area_array_hectares_shape(sample_raster_data: RasterData) -> None:
    area = pixel_area_array_hectares(sample_raster_data.profile)
    assert area.shape == (TEST_SHAPE[0], TEST_SHAPE[1])


def test_pixel_area_array_hectares_positive(sample_raster_data: RasterData) -> None:
    area = pixel_area_array_hectares(sample_raster_data.profile)
    assert np.all(area > 0)


def test_pixel_area_array_hectares_geographic_varies_by_row(sample_raster_data: RasterData) -> None:
    """For a geographic CRS, pixel area should differ between rows (geodesic computation)."""
    area = pixel_area_array_hectares(sample_raster_data.profile)
    # Not all rows should be identical — latitude variation changes area slightly
    row_means = area.mean(axis=1)
    assert not np.allclose(row_means, row_means[0], rtol=1e-8), (
        "Expected geographic pixel areas to vary by latitude row"
    )


def test_pixel_area_array_hectares_projected_uniform(tmp_path: Path) -> None:
    """For a projected CRS (metres), every pixel should have the same area."""
    from rasterio.crs import CRS
    from rasterio.transform import from_bounds

    proj_crs = CRS.from_epsg(32646)  # UTM zone 46N (covers Bhutan)
    transform = from_bounds(400_000, 2_900_000, 500_000, 3_000_000, 10, 10)
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "width": 10,
        "height": 10,
        "count": 1,
        "crs": proj_crs,
        "transform": transform,
        "nodata": float("nan"),
    }
    area = pixel_area_array_hectares(profile)
    assert np.allclose(area, area[0, 0], rtol=1e-10)


# ---------------------------------------------------------------------------
# sample_rasters
# ---------------------------------------------------------------------------


def test_sample_rasters_returns_correct_columns(agb_2014_path: Path, nfi_csv: Path) -> None:
    from forest_carbon.vector_utils import load_points_table

    points = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    result = sample_rasters({"agb": agb_2014_path}, points)
    assert "agb" in result.columns


def test_sample_rasters_length_matches_points(agb_2014_path: Path, nfi_csv: Path) -> None:
    from forest_carbon.vector_utils import load_points_table

    points = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    result = sample_rasters({"agb": agb_2014_path}, points)
    assert len(result) == len(points)


# ---------------------------------------------------------------------------
# assert_rasters_aligned
# ---------------------------------------------------------------------------


def test_assert_rasters_aligned_passes_for_matching_rasters(sample_raster_data: RasterData) -> None:
    assert_rasters_aligned(sample_raster_data, sample_raster_data)  # must not raise


def test_assert_rasters_aligned_raises_for_mismatched_size(raster_dir: Path) -> None:
    small_t = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
    large_t = from_bounds(90.0, 27.0, 91.0, 28.0, 20, 20)
    small = open_raster(make_raster(raster_dir / "sm.tif", transform=small_t))
    large = open_raster(
        make_raster(
            raster_dir / "lg.tif", data=np.ones((20, 20), dtype="float32"), transform=large_t
        )
    )
    with pytest.raises(ValueError, match="not aligned"):
        assert_rasters_aligned(small, large)


def test_assert_rasters_aligned_includes_label_in_error(raster_dir: Path) -> None:
    small_t = from_bounds(90.0, 27.0, 91.0, 28.0, 10, 10)
    large_t = from_bounds(90.0, 27.0, 91.0, 28.0, 20, 20)
    small = open_raster(make_raster(raster_dir / "a.tif", transform=small_t))
    large = open_raster(
        make_raster(
            raster_dir / "b.tif", data=np.ones((20, 20), dtype="float32"), transform=large_t
        )
    )
    with pytest.raises(ValueError, match="my_label"):
        assert_rasters_aligned(small, large, label="my_label")


def test_sample_rasters_uniform_raster_gives_same_value(raster_dir: Path, nfi_csv: Path) -> None:
    """Sampling a uniform raster should return the same value at every point."""
    from forest_carbon.vector_utils import load_points_table

    uniform_path = make_raster(
        raster_dir / "uni.tif", data=np.full(TEST_SHAPE, 99.0, dtype="float32")
    )
    points = load_points_table(nfi_csv, longitude_column="longitude", latitude_column="latitude")
    result = sample_rasters({"val": uniform_path}, points)
    vals = result["val"].dropna()
    assert len(vals) > 0
    assert float(vals.iloc[0]) == pytest.approx(99.0, abs=0.1)
