"""BGB estimation stage — derive belowground biomass from AGB via root-to-shoot ratios.

Algorithm
---------
Belowground biomass (BGB) is estimated by multiplying aboveground biomass (AGB)
by a forest-type-specific root-to-shoot ratio (R/S):

    BGB = AGB × R/S

The R/S ratios are sourced from the IPCC 2006 Guidelines for National Greenhouse
Gas Inventories (Table 4.4) and are configured per forest type in
``config.science.root_shoot_ratios``.

The forest type map (``config.vectors.forest_type``) is rasterized to the AGB
grid resolution using ``rasterio.features.rasterize``.  Pixels whose forest
type is not in the lookup table receive a ratio of 0.0, resulting in BGB = 0.

Inputs
------
* AGB 2024 raster (from stage state or ``config.rasters.agb_2024_projected``).
* AGB 2014 and 2020 rasters for BGB back-casting.
* ``config.vectors.forest_type`` — forest type polygon shapefile.

Outputs
-------
``BGB_2014_500m.tif``, ``BGB_2020_500m.tif``, ``BGB_2024_500m.tif``
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import geopandas as gpd
import numpy as np
from rasterio.features import rasterize

from ..config import AppConfig
from ..plots import save_raster_map
from ..raster_utils import align_raster_to_reference, open_raster, write_raster
from ..runtime import RunContext
from ..vector_utils import map_categories
from .common import state_or_config_path

LOGGER = logging.getLogger(__name__)


def _ratio_raster(config: AppConfig, reference_raster, *, stage: str) -> np.ndarray:
    forest_types = gpd.read_file(config.resolve_path(config.vectors.forest_type))
    if config.vectors.forest_type_column not in forest_types.columns:
        raise KeyError(
            f"Missing forest type column '{config.vectors.forest_type_column}' in {config.vectors.forest_type}."
        )

    forest_types["rs_ratio"] = map_categories(
        forest_types[config.vectors.forest_type_column],
        config.science.root_shoot_ratios,
        default=0.0,
    )
    if config.vectors.forest_mask_column in forest_types.columns:
        mask_values = set(config.vectors.forest_mask_values)
        forest_mask = forest_types[config.vectors.forest_mask_column].isin(mask_values)
        forest_types.loc[~forest_mask, "rs_ratio"] = 0.0

    forest_types = forest_types.to_crs(reference_raster.crs)
    shapes = (
        (geometry, value)
        for geometry, value in zip(forest_types.geometry, forest_types["rs_ratio"], strict=False)
        if geometry is not None
    )
    ratio = rasterize(
        shapes=shapes,
        out_shape=(reference_raster.height, reference_raster.width),
        transform=reference_raster.transform,
        fill=0.0,
        dtype="float32",
    )
    LOGGER.info("%s generated ratio raster from %s", stage, config.vectors.forest_type)
    return np.asarray(ratio, dtype="float32")


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the BGB estimation stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"bgb_2014"``, ``"bgb_2020"``,
        and ``"bgb_2024"`` on success.

    Returns
    -------
    dict[str, Path]
        Mapping of ``{"bgb_2014": …, "bgb_2020": …, "bgb_2024": …}``.
    """
    stage = "bgb_estimation"
    LOGGER.info("Running %s", stage)

    agb_2024_path = state_or_config_path(
        state,
        "agb_2024_projected",
        config,
        config.rasters.agb_2024_projected,
    )
    agb_2024 = open_raster(agb_2024_path)
    agb_2014 = align_raster_to_reference(config.resolve_path(config.rasters.agb_2014), agb_2024)
    agb_2020 = align_raster_to_reference(config.resolve_path(config.rasters.agb_2020), agb_2024)

    ratio = _ratio_raster(config, agb_2024, stage=stage)
    bgb_2014 = (agb_2014.data[0] * ratio).astype("float32")
    bgb_2020 = (agb_2020.data[0] * ratio).astype("float32")
    bgb_2024 = (agb_2024.data[0] * ratio).astype("float32")

    bgb_2014_path = write_raster(
        context.rasters_dir / "BGB_2014_500m.tif",
        bgb_2014,
        agb_2024.profile,
        band_names=["BGB_2014_t_ha"],
    )
    bgb_2020_path = write_raster(
        context.rasters_dir / "BGB_2020_500m.tif",
        bgb_2020,
        agb_2024.profile,
        band_names=["BGB_2020_t_ha"],
    )
    bgb_2024_path = write_raster(
        context.rasters_dir / "BGB_2024_500m.tif",
        bgb_2024,
        agb_2024.profile,
        band_names=["BGB_2024_t_ha"],
    )
    # Publish BGB rasters to canonical config paths so that checks.py and
    # standalone downstream stages (carbon_stock) can find them when
    # version_outputs is enabled.
    for _versioned, _config_key in (
        (bgb_2014_path, config.rasters.bgb_2014),
        (bgb_2020_path, config.rasters.bgb_2020),
        (bgb_2024_path, config.rasters.bgb_2024),
    ):
        _canon = config.resolve_path(_config_key)
        if _canon != _versioned:
            _canon.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(_versioned, _canon)

    map_path = save_raster_map(
        bgb_2024,
        agb_2024.profile,
        context.maps_dir / "BGB_2024_Map.png",
        title="Estimated Belowground Biomass (BGB) for 2024 in Bhutan",
        cmap="YlOrBr",
        colorbar_label="BGB (t/ha)",
    )

    for name, path in (
        ("bgb_2014", bgb_2014_path),
        ("bgb_2020", bgb_2020_path),
        ("bgb_2024", bgb_2024_path),
    ):
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type="raster",
            units="t/ha",
            description=f"{name.replace('_', ' ').upper()} raster.",
        )
    context.register_artifact(
        name="bgb_2024_map",
        path=map_path,
        stage=stage,
        artifact_type="figure",
        description="Rendered BGB 2024 map.",
    )

    state.update({"bgb_2014": bgb_2014_path, "bgb_2020": bgb_2020_path, "bgb_2024": bgb_2024_path})
    return {"bgb_2014": bgb_2014_path, "bgb_2020": bgb_2020_path, "bgb_2024": bgb_2024_path}
