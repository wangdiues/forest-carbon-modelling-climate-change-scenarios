"""Statistical helpers for model evaluation.

All public functions silently discard non-finite (NaN / ±Inf) observation–
prediction pairs before computing the metric, matching the behaviour expected
by forest-inventory validation where sensors occasionally return fill values.

Typical usage::

    from forest_carbon.metrics import summarise_predictions
    metrics = summarise_predictions(observed_agb, predicted_agb)
    print(f"RMSE = {metrics['rmse']:.1f} t/ha")
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def _has_variation(values: np.ndarray) -> bool:
    """Return ``True`` when *values* contain more than numerical noise."""
    std = float(np.nanstd(values))
    return np.isfinite(std) and std > np.finfo("float64").eps


def _valid_pairs(observed: np.ndarray, predicted: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return only the finite (observed, predicted) pairs from two arrays.

    Parameters
    ----------
    observed:
        1-D array of reference values.
    predicted:
        1-D array of model predictions, same length as *observed*.

    Returns
    -------
    tuple[np.ndarray, np.ndarray]
        Both arrays cast to float64 with NaN / Inf rows removed.
    """
    observed_array = np.asarray(observed, dtype="float64")
    predicted_array = np.asarray(predicted, dtype="float64")
    mask = np.isfinite(observed_array) & np.isfinite(predicted_array)
    return observed_array[mask], predicted_array[mask]


def rmse(observed: np.ndarray, predicted: np.ndarray) -> float:
    """Root Mean Squared Error between *observed* and *predicted*.

    Non-finite pairs are excluded before calculation.
    """
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    return float(np.sqrt(mean_squared_error(clean_observed, clean_predicted)))


def mae(observed: np.ndarray, predicted: np.ndarray) -> float:
    """Mean Absolute Error between *observed* and *predicted*.

    Non-finite pairs are excluded before calculation.
    """
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    return float(mean_absolute_error(clean_observed, clean_predicted))


def mbe(observed: np.ndarray, predicted: np.ndarray) -> float:
    """Mean Bias Error (mean of predicted − observed).

    A positive MBE indicates systematic over-prediction.
    Non-finite pairs are excluded before calculation.
    """
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    return float(np.mean(clean_predicted - clean_observed))


def correlation_r_squared(observed: np.ndarray, predicted: np.ndarray) -> float:
    """Pearson correlation coefficient squared (r²).

    Unlike the coefficient of determination (R²), this is always in [0, 1]
    and measures linear association rather than explained variance.
    Returns NaN when fewer than two finite pairs are available.
    """
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    if clean_observed.size < 2:
        return float("nan")
    if not _has_variation(clean_observed) or not _has_variation(clean_predicted):
        return float("nan")
    correlation = np.corrcoef(clean_observed, clean_predicted)[0, 1]
    return float(correlation**2)


def coefficient_of_determination(observed: np.ndarray, predicted: np.ndarray) -> float:
    """Coefficient of determination (R²) using sklearn's r2_score.

    Can be negative when the model is worse than a horizontal mean line.
    Non-finite pairs are excluded before calculation.
    """
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    if clean_observed.size < 2:
        return float("nan")
    return float(r2_score(clean_observed, clean_predicted))


def summarise_predictions(observed: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """Return a dictionary of all standard evaluation metrics.

    Keys returned: ``n``, ``r2``, ``corr_r2``, ``rmse``, ``mae``, ``mbe``.
    The count ``n`` reflects only the finite pairs used in all calculations.
    Non-finite pairs are filtered once and reused for all metrics.
    """
    clean_obs, clean_pred = _valid_pairs(observed, predicted)
    n = clean_obs.size
    if n < 2:
        nan = float("nan")
        return {"n": float(n), "r2": nan, "corr_r2": nan, "rmse": nan, "mae": nan, "mbe": nan}
    r2_val = float(r2_score(clean_obs, clean_pred))
    if not _has_variation(clean_obs) or not _has_variation(clean_pred):
        corr_r2_val = float("nan")
    else:
        corr = np.corrcoef(clean_obs, clean_pred)[0, 1]
        corr_r2_val = float(corr**2)
    rmse_val = float(np.sqrt(mean_squared_error(clean_obs, clean_pred)))
    mae_val = float(mean_absolute_error(clean_obs, clean_pred))
    mbe_val = float(np.mean(clean_pred - clean_obs))
    return {
        "n": float(n),
        "r2": r2_val,
        "corr_r2": corr_r2_val,
        "rmse": rmse_val,
        "mae": mae_val,
        "mbe": mbe_val,
    }


def summarise_cv_rows(rows: list[dict[str, float]]) -> pd.DataFrame:
    """Aggregate per-fold cross-validation metrics into mean ± standard deviation.

    Parameters
    ----------
    rows:
        List of metric dictionaries, one per CV fold (e.g. from KFold iteration).

    Returns
    -------
    pd.DataFrame
        Single-row DataFrame with ``<metric>_mean`` and ``<metric>_sd`` columns
        for every metric key found in *rows*.
    """
    frame = pd.DataFrame(rows)
    summary = {}
    for column in frame.columns:
        summary[f"{column}_mean"] = float(frame[column].mean())
        summary[f"{column}_sd"] = float(frame[column].std(ddof=1)) if len(frame) > 1 else 0.0
    return pd.DataFrame([summary])
