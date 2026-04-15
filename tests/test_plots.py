"""Tests for plots.py — raster maps, scatter plots, and line plots."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from forest_carbon.plots import save_line_plot, save_raster_map, save_scatter_plot
from forest_carbon.raster_utils import RasterData
from tests.conftest import TEST_SHAPE, TEST_TRANSFORM, TEST_CRS


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_profile() -> dict:
    return {
        "driver": "GTiff",
        "dtype": "float32",
        "width": TEST_SHAPE[1],
        "height": TEST_SHAPE[0],
        "count": 1,
        "crs": TEST_CRS,
        "transform": TEST_TRANSFORM,
        "nodata": float("nan"),
        "compress": "lzw",
    }


# ---------------------------------------------------------------------------
# save_raster_map
# ---------------------------------------------------------------------------


def test_save_raster_map_creates_png(tmp_path: Path) -> None:
    data = np.random.default_rng(0).uniform(0, 100, TEST_SHAPE).astype("float32")
    out = tmp_path / "map.png"
    result = save_raster_map(data, _make_profile(), out, title="Test Map")
    assert result == out
    assert out.exists()
    assert out.stat().st_size > 0


def test_save_raster_map_with_midpoint(tmp_path: Path) -> None:
    """TwoSlopeNorm is applied when midpoint is given."""
    data = np.linspace(-50, 50, 100).reshape(TEST_SHAPE).astype("float32")
    out = tmp_path / "diverging.png"
    save_raster_map(data, _make_profile(), out, title="Diverging", midpoint=0.0)
    assert out.exists()


def test_save_raster_map_creates_parent_dirs(tmp_path: Path) -> None:
    data = np.ones(TEST_SHAPE, dtype="float32")
    out = tmp_path / "a" / "b" / "map.png"
    save_raster_map(data, _make_profile(), out, title="Nested")
    assert out.exists()


def test_save_raster_map_returns_path(tmp_path: Path) -> None:
    data = np.ones(TEST_SHAPE, dtype="float32")
    out = tmp_path / "ret.png"
    result = save_raster_map(data, _make_profile(), out, title="Return test")
    assert isinstance(result, Path)


# ---------------------------------------------------------------------------
# save_scatter_plot
# ---------------------------------------------------------------------------


def _scatter_frame() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    return pd.DataFrame({"obs": rng.uniform(50, 200, 30), "pred": rng.uniform(50, 200, 30)})


def test_save_scatter_plot_creates_png(tmp_path: Path) -> None:
    out = tmp_path / "scatter.png"
    result = save_scatter_plot(
        _scatter_frame(),
        x_column="obs",
        y_column="pred",
        output_path=out,
        title="Scatter",
        x_label="Observed",
        y_label="Predicted",
    )
    assert result == out
    assert out.exists()


def test_save_scatter_plot_handles_nan_rows(tmp_path: Path) -> None:
    frame = _scatter_frame()
    frame.loc[0, "obs"] = float("nan")
    out = tmp_path / "nan_scatter.png"
    save_scatter_plot(
        frame,
        x_column="obs",
        y_column="pred",
        output_path=out,
        title="NaN scatter",
        x_label="Observed",
        y_label="Predicted",
    )
    assert out.exists()


# ---------------------------------------------------------------------------
# save_line_plot
# ---------------------------------------------------------------------------


def test_save_line_plot_creates_png(tmp_path: Path) -> None:
    frame = pd.DataFrame({"year": list(range(2014, 2025)), "npp": list(range(11))})
    out = tmp_path / "line.png"
    result = save_line_plot(
        frame,
        x_column="year",
        y_column="npp",
        output_path=out,
        title="NPP trend",
        x_label="Year",
        y_label="NPP",
    )
    assert result == out
    assert out.exists()
