"""Pipeline orchestration — stage selection, preflight validation, and execution.

Typical usage::

    from forest_carbon.config import load_config
    from forest_carbon.pipeline_runner import run_pipeline

    config = load_config("config/scenarios.yaml")
    context = run_pipeline(config, stages=["agb_projection", "bgb_estimation"])
"""

from __future__ import annotations

import logging
from pathlib import Path

from .checks import run_preflight
from .config import AppConfig
from .constants import PIPELINE_STAGES
from .pipelines import (
    agb_projection,
    bgb_estimation,
    carbon_stock,
    climate_projection,
    disturbance,
    ensemble_agb,
    figures,
    npp_trends,
    soc_modeling,
    uncertainty,
    validation,
)
from .runtime import RunContext, create_run_context

LOGGER = logging.getLogger(__name__)

STAGE_FUNCTIONS = {
    "agb_projection": agb_projection.run,
    "bgb_estimation": bgb_estimation.run,
    "ensemble_agb": ensemble_agb.run,
    "carbon_stock": carbon_stock.run,
    "npp_trends": npp_trends.run,
    "validation": validation.run,
    "soc_modeling": soc_modeling.run,
    "disturbance": disturbance.run,
    "climate_projection": climate_projection.run,
    "uncertainty": uncertainty.run,
    "figures": figures.run,
}

# Canonical upstream dependencies for each stage.  Stages with no entry have
# no required predecessors.  These are checked at runtime and a warning is
# emitted when a dependency is absent from the selected stage list, because
# some stages can fall back to on-disk files from a previous run.
STAGE_DEPENDENCIES: dict[str, list[str]] = {
    "bgb_estimation": ["agb_projection"],
    "carbon_stock": ["bgb_estimation"],
    "soc_modeling": ["carbon_stock"],
    "climate_projection": ["carbon_stock"],
    "uncertainty": ["carbon_stock"],
    "validation": ["bgb_estimation"],
    "figures": ["uncertainty", "disturbance", "climate_projection", "validation", "npp_trends"],
}


def normalize_stages(stages: list[str] | None) -> list[str]:
    """Validate and normalise a stage list.

    Parameters
    ----------
    stages:
        Explicit list of stage names to run, or ``None`` to run the full
        default pipeline in canonical order.

    Returns
    -------
    list[str]
        Validated stage list in the order provided (or the full canonical order
        when *stages* is ``None``).

    Raises
    ------
    ValueError
        If any name in *stages* is not a known pipeline stage.
    """
    if not stages:
        return list(PIPELINE_STAGES)
    invalid = [stage for stage in stages if stage not in STAGE_FUNCTIONS]
    if invalid:
        joined = ", ".join(invalid)
        raise ValueError(f"Unknown stages requested: {joined}")
    stage_set = set(stages)
    for stage in stages:
        for dep in STAGE_DEPENDENCIES.get(stage, []):
            if dep not in stage_set:
                LOGGER.warning(
                    "Stage '%s' depends on '%s' which is not in the selected stages. "
                    "The pipeline will proceed but may fail if '%s' outputs are not "
                    "already present on disk from a previous run.",
                    stage,
                    dep,
                    dep,
                )
    return stages


def run_pipeline(
    config: AppConfig,
    *,
    stages: list[str] | None = None,
    skip_preflight: bool = False,
) -> RunContext:
    """Run one or more pipeline stages sequentially.

    Parameters
    ----------
    config:
        Resolved application configuration.
    stages:
        Names of stages to execute, or ``None`` for the full pipeline.
        Stages run in the order given, not necessarily in canonical order.
    skip_preflight:
        When ``True``, bypass file-existence checks.  Useful for running
        individual stages during development when inputs are partial.

    Returns
    -------
    RunContext
        The finalized run context, including all registered artifacts.

    Raises
    ------
    RuntimeError
        If preflight validation reports any errors and *skip_preflight* is
        ``False``.
    """
    selected_stages = normalize_stages(stages)
    if not skip_preflight:
        report = run_preflight(config, selected_stages)
        if not report.ok:
            message = "\n".join(report.errors)
            raise RuntimeError(f"Preflight failed:\n{message}")

    context = create_run_context(config)
    state: dict[str, Path] = {}
    succeeded = False
    try:
        for stage in selected_stages:
            LOGGER.info("Starting stage: %s", stage)
            STAGE_FUNCTIONS[stage](config, context, state)
            LOGGER.info("Completed stage: %s", stage)
        succeeded = True
    finally:
        context.finalize(success=succeeded)
    return context
