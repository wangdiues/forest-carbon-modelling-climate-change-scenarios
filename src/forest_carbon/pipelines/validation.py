"""Validation stage — accuracy assessment against National Forest Inventory plots.

Algorithm
---------
Predicted AGB and BGB values are extracted from the final model rasters at the
locations of the 2nd National Forest Inventory (NFI, 2021–2022) plot centres
using bilinear sampling.

Accuracy metrics computed for each biomass pool × forest type stratum:

* **R²** (Pearson correlation squared) — linear association between predictions
  and observations.
* **RMSE** — root mean squared error (t/ha).
* **MAE** — mean absolute error (t/ha).
* **MBE** — mean bias error; positive values indicate systematic over-prediction.

Stratification by forest type (``config.columns.nfi.forest_type``) produces
per-stratum metrics in addition to the overall national assessment.

Inputs
------
* ``config.tables.nfi_csv`` — NFI plot CSV with observed AGB and BGB columns.
* Best available AGB raster (ensemble > projected).
* Best available BGB raster (ensemble > final BGB > stage BGB).

Outputs
-------
``validation_metrics_summary.csv``, scatter plots (observed vs. predicted).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from ..config import AppConfig
from ..metrics import coefficient_of_determination, mae, mbe, rmse
from ..plots import save_scatter_plot
from ..raster_utils import sample_rasters
from ..runtime import RunContext
from ..vector_utils import load_points_table
from .common import first_existing_path

LOGGER = logging.getLogger(__name__)


def _metric_row(
    pool: str, stratum: str, observed: pd.Series, predicted: pd.Series
) -> dict[str, float | str]:
    return {
        "Pool": pool,
        "Forest_Type": stratum,
        "n_plots": int(observed.dropna().shape[0]),
        "R2": coefficient_of_determination(observed.to_numpy(), predicted.to_numpy()),
        "RMSE": rmse(observed.to_numpy(), predicted.to_numpy()),
        "MAE": mae(observed.to_numpy(), predicted.to_numpy()),
        "MBE": mbe(observed.to_numpy(), predicted.to_numpy()),
    }


def run(config: AppConfig, context: RunContext, state: dict[str, Path]) -> dict[str, Path]:
    """Execute the validation stage.

    Parameters
    ----------
    config:
        Resolved application configuration.
    context:
        Active run context (output directories, artifact registry).
    state:
        Shared pipeline state; updated with ``"validation_summary"`` on success.

    Returns
    -------
    dict[str, Path]
        ``{"validation_summary": <path to metrics CSV>}``

    Raises
    ------
    FileNotFoundError
        If neither an ensemble nor a projected AGB/BGB raster is available.
    """
    stage = "validation"
    LOGGER.info("Running %s", stage)

    predicted_agb_path = first_existing_path(
        state,
        [
            ("agb_ensemble", config.rasters.agb_ensemble_100m),
            ("agb_2024_projected", config.rasters.agb_2024_projected),
        ],
        config,
    )
    predicted_bgb_path = first_existing_path(
        state,
        [
            ("bgb_ensemble", config.rasters.bgb_ensemble_100m),
            ("bgb_2024_final", config.rasters.bgb_2024),
            ("bgb_2024", config.rasters.bgb_2024),
        ],
        config,
    )
    if predicted_agb_path is None or predicted_bgb_path is None:
        raise FileNotFoundError("Validation requires final AGB and BGB rasters.")

    nfi = load_points_table(
        config.resolve_path(config.tables.nfi_csv),
        longitude_column=config.columns.nfi.longitude,
        latitude_column=config.columns.nfi.latitude,
    )
    samples = sample_rasters(
        {
            "AGB_predicted": predicted_agb_path,
            "BGB_predicted": predicted_bgb_path,
        },
        nfi,
    )
    validation = pd.concat([nfi.drop(columns="geometry"), samples], axis=1).dropna(
        subset=["AGB_predicted", "BGB_predicted"]
    )
    if validation.empty:
        raise ValueError(
            "No NFI plots overlap with the predicted AGB/BGB rasters. "
            "Check that NFI plot coordinates and raster extents share the same region."
        )
    LOGGER.info("Validation: %d NFI plots with valid predictions.", len(validation))

    rows = [
        _metric_row(
            "AGB",
            "Overall",
            validation[config.columns.nfi.agb_observed],
            validation["AGB_predicted"],
        ),
        _metric_row(
            "BGB",
            "Overall",
            validation[config.columns.nfi.bgb_observed],
            validation["BGB_predicted"],
        ),
    ]
    forest_type_column = config.columns.nfi.forest_type
    if forest_type_column in validation.columns:
        for forest_type, subset in validation.groupby(forest_type_column):
            rows.append(
                _metric_row(
                    "AGB",
                    str(forest_type),
                    subset[config.columns.nfi.agb_observed],
                    subset["AGB_predicted"],
                )
            )
            rows.append(
                _metric_row(
                    "BGB",
                    str(forest_type),
                    subset[config.columns.nfi.bgb_observed],
                    subset["BGB_predicted"],
                )
            )

    summary = pd.DataFrame(rows)
    summary_path = context.tables_dir / "validation_metrics_summary.csv"
    summary.to_csv(summary_path, index=False)
    extracted_path = context.tables_dir / "validation_points_with_predictions.csv"
    validation.to_csv(extracted_path, index=False)

    # Elevation-band stratified validation: sample DEM at NFI plot locations and
    # compute per-band accuracy metrics.  Wrapped in try/except so a missing DEM
    # does not abort the full validation stage.
    elev_summary_path: Path | None = None
    try:
        dem_path = config.resolve_path(config.rasters.dem)
        elev_samples = sample_rasters({"elevation": dem_path}, nfi)
        validation_with_elev = validation.copy()
        validation_with_elev["elevation"] = elev_samples["elevation"].reindex(validation.index)
        elevation_bands = [
            (0, 1000, "0-1000m"),
            (1000, 2000, "1000-2000m"),
            (2000, 3000, "2000-3000m"),
            (3000, 4000, "3000-4000m"),
            (4000, 10_000, ">4000m"),
        ]
        elev_rows = []
        for lo, hi, label in elevation_bands:
            band_subset = validation_with_elev[
                validation_with_elev["elevation"].between(lo, hi, inclusive="left")
            ]
            if len(band_subset) < 2:
                continue
            for pool, obs_col, pred_col in (
                ("AGB", config.columns.nfi.agb_observed, "AGB_predicted"),
                ("BGB", config.columns.nfi.bgb_observed, "BGB_predicted"),
            ):
                obs = band_subset[obs_col].dropna()
                pred = band_subset[pred_col].reindex(obs.index)
                if len(obs) < 2:
                    continue
                elev_rows.append(
                    {
                        "Pool": pool,
                        "Elevation_Band": label,
                        "n_plots": int(len(obs)),
                        "R2": coefficient_of_determination(obs.to_numpy(), pred.to_numpy()),
                        "RMSE": rmse(obs.to_numpy(), pred.to_numpy()),
                        "MAE": mae(obs.to_numpy(), pred.to_numpy()),
                        "MBE": mbe(obs.to_numpy(), pred.to_numpy()),
                    }
                )
        if elev_rows:
            elev_df = pd.DataFrame(elev_rows)
            elev_summary_path = context.tables_dir / "validation_by_elevation_band.csv"
            elev_df.to_csv(elev_summary_path, index=False)
            LOGGER.info("Elevation-band validation written to %s", elev_summary_path)
    except Exception as exc:
        LOGGER.warning("Elevation-band validation skipped: %s", exc)

    agb_plot = save_scatter_plot(
        validation.rename(columns={config.columns.nfi.agb_observed: "AGB_observed"}),
        x_column="AGB_observed",
        y_column="AGB_predicted",
        output_path=context.figures_dir / "AGB_Validation_Scatter.png",
        title="AGB Validation: Predicted vs Observed",
        x_label="Observed Biomass (t/ha)",
        y_label="Predicted Biomass (t/ha)",
    )
    bgb_plot = save_scatter_plot(
        validation.rename(columns={config.columns.nfi.bgb_observed: "BGB_observed"}),
        x_column="BGB_observed",
        y_column="BGB_predicted",
        output_path=context.figures_dir / "BGB_Validation_Scatter.png",
        title="BGB Validation: Predicted vs Observed",
        x_label="Observed Biomass (t/ha)",
        y_label="Predicted Biomass (t/ha)",
    )

    artifact_list = [
        ("validation_metrics_summary", summary_path, "table", "Validation metrics summary."),
        (
            "validation_points_with_predictions",
            extracted_path,
            "table",
            "Observed and predicted biomass values at NFI plot locations.",
        ),
        ("agb_validation_scatter", agb_plot, "figure", "AGB predicted vs observed scatter plot."),
        ("bgb_validation_scatter", bgb_plot, "figure", "BGB predicted vs observed scatter plot."),
    ]
    if elev_summary_path is not None:
        artifact_list.append(
            (
                "validation_by_elevation_band",
                elev_summary_path,
                "table",
                "Validation metrics stratified by elevation band.",
            )
        )
    for name, path, artifact_type, description in artifact_list:
        context.register_artifact(
            name=name,
            path=path,
            stage=stage,
            artifact_type=artifact_type,
            description=description,
        )

    state["validation_summary"] = summary_path
    return {"validation_summary": summary_path}
