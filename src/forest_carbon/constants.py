"""Project-wide constants.

Centralising constants here avoids magic numbers scattered throughout the code
and makes them easy to audit against published references.

``PIPELINE_STAGES``
    Canonical order of the six computational stages.  The order matters —
    each stage may consume outputs produced by a preceding stage.

``DEFAULT_WORLD_COVER_TILES``
    ESA WorldCover 3°×3° tile identifiers required to cover Bhutan.

``DEFAULT_NPP_YEARS``
    Inclusive range 2014–2024 used for the NPP trend time series.

``ALLOWED_CO2_FACTORS``
    Scientifically valid CO₂ conversion factors: ``3.67`` (44/12, exact
    ratio of molecular weights CO₂/C) and ``44/12`` as a float.
"""

from __future__ import annotations

PIPELINE_STAGES = (
    "agb_projection",
    "bgb_estimation",
    "ensemble_agb",
    "carbon_stock",
    "npp_trends",
    "validation",
    "soc_modeling",
    "disturbance",
    "climate_projection",
    "uncertainty",
    "figures",
)

DEFAULT_WORLD_COVER_TILES = (
    "N24E087",
    "N24E090",
    "N27E087",
    "N27E090",
)

DEFAULT_NPP_YEARS = tuple(range(2014, 2025))

ALLOWED_CO2_FACTORS = (3.67, 44.0 / 12.0)
