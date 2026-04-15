"""Shared plotting helpers for map and diagnostic figures.

All functions save figures to disk and return the output :class:`pathlib.Path`.
``matplotlib`` is configured to use the non-interactive ``Agg`` backend so that
plots can be generated in headless CI/server environments without a display.

Typical usage::

    from forest_carbon.plots import save_raster_map, save_scatter_plot
    save_raster_map(agb_array, raster_profile, "outputs/AGB_map.png",
                    title="AGB 2024", cmap="viridis", colorbar_label="t/ha")
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm


def _extent_from_profile(profile: dict) -> tuple[float, float, float, float]:
    transform = profile["transform"]
    width = profile["width"]
    height = profile["height"]
    left = transform.c
    top = transform.f
    right = left + (transform.a * width)
    bottom = top + (transform.e * height)
    return (left, right, bottom, top)


def save_raster_map(
    data: np.ndarray,
    profile: dict,
    output_path: str | Path,
    *,
    title: str,
    cmap: str = "viridis",
    colorbar_label: str = "",
    midpoint: float | None = None,
) -> Path:
    """Save a 2-D raster array as a georeferenced PNG map.

    Parameters
    ----------
    data:
        2-D float array to visualise.
    profile:
        rasterio profile containing the affine ``"transform"`` for setting
        geographic extent on the plot axes.
    output_path:
        Destination PNG file path.  Parent directories are created as needed.
    title:
        Figure title string.
    cmap:
        Matplotlib colour map name (default: ``"viridis"``).
    colorbar_label:
        Label for the colour bar (e.g. ``"AGB (t/ha)"``).
    midpoint:
        When provided, a diverging ``TwoSlopeNorm`` is applied so that this
        value maps to the centre of the colour map.  Useful for change/trend
        maps where zero is a meaningful boundary.

    Returns
    -------
    Path
        Resolved path of the saved PNG.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    figure, axis = plt.subplots(figsize=(10, 8))
    extent = _extent_from_profile(profile)
    norm = TwoSlopeNorm(vcenter=midpoint) if midpoint is not None else None
    image = axis.imshow(data, cmap=cmap, extent=extent, norm=norm)
    axis.set_title(title)
    axis.set_xlabel("Easting")
    axis.set_ylabel("Northing")
    colorbar = figure.colorbar(image, ax=axis, shrink=0.8)
    if colorbar_label:
        colorbar.set_label(colorbar_label)
    figure.tight_layout()
    try:
        figure.savefig(output, dpi=300)
    finally:
        plt.close(figure)
    return output


def save_scatter_plot(
    frame: pd.DataFrame,
    *,
    x_column: str,
    y_column: str,
    output_path: str | Path,
    title: str,
    x_label: str,
    y_label: str,
) -> Path:
    """Save an observed-vs-predicted scatter plot with a 1:1 reference line.

    NaN rows are dropped before plotting.  A linear trend line is overlaid
    when at least two finite points are present.

    Parameters
    ----------
    frame:
        DataFrame containing the x and y columns.
    x_column:
        Column name for the X axis (typically observed values).
    y_column:
        Column name for the Y axis (typically predicted values).
    output_path:
        Destination PNG file path.
    title:
        Figure title.
    x_label / y_label:
        Axis labels including units.

    Returns
    -------
    Path
        Resolved path of the saved PNG.
    """
    clean = frame[[x_column, y_column]].dropna()
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    figure, axis = plt.subplots(figsize=(7, 7))
    axis.scatter(clean[x_column], clean[y_column], alpha=0.6, color="#006837")
    lower = float(min(clean[x_column].min(), clean[y_column].min()))
    upper = float(max(clean[x_column].max(), clean[y_column].max()))
    axis.plot([lower, upper], [lower, upper], linestyle="--", color="red", linewidth=1)
    if len(clean) >= 2:
        coefficients = np.polyfit(clean[x_column], clean[y_column], 1)
        trend_line = np.poly1d(coefficients)
        axis.plot(clean[x_column], trend_line(clean[x_column]), color="black", linewidth=1)
    axis.set_title(title)
    axis.set_xlabel(x_label)
    axis.set_ylabel(y_label)
    padding = max((upper - lower) * 0.05, 1.0)
    axis.set_xlim(lower - padding, upper + padding)
    axis.set_ylim(lower - padding, upper + padding)
    axis.set_aspect("equal", adjustable="box")
    figure.tight_layout()
    try:
        figure.savefig(output, dpi=300)
    finally:
        plt.close(figure)
    return output


def save_line_plot(
    frame: pd.DataFrame,
    *,
    x_column: str,
    y_column: str,
    output_path: str | Path,
    title: str,
    x_label: str,
    y_label: str,
) -> Path:
    """Save a time-series line plot with an optional linear trend overlay.

    A dashed linear trend line is drawn when the frame contains at least
    two rows.

    Parameters
    ----------
    frame:
        DataFrame with the time-series data.
    x_column:
        Column name for the X axis (typically year integers).
    y_column:
        Column name for the Y axis (typically a mean productivity value).
    output_path:
        Destination PNG file path.
    title:
        Figure title.
    x_label / y_label:
        Axis labels including units.

    Returns
    -------
    Path
        Resolved path of the saved PNG.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    figure, axis = plt.subplots(figsize=(10, 5))
    axis.plot(frame[x_column], frame[y_column], marker="o", linewidth=2, color="darkgreen")
    if len(frame) >= 2:
        coefficients = np.polyfit(frame[x_column], frame[y_column], 1)
        trend_line = np.poly1d(coefficients)
        axis.plot(frame[x_column], trend_line(frame[x_column]), linestyle="--", color="black")
    axis.set_title(title)
    axis.set_xlabel(x_label)
    axis.set_ylabel(y_label)
    figure.tight_layout()
    try:
        figure.savefig(output, dpi=300)
    finally:
        plt.close(figure)
    return output
