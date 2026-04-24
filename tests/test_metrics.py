"""Tests for metrics.py — statistical helper functions."""

from __future__ import annotations

import math

import numpy as np
import pytest

from forest_carbon.metrics import (
    coefficient_of_determination,
    correlation_r_squared,
    mae,
    mbe,
    rmse,
    summarise_cv_rows,
    summarise_predictions,
)

# ---------------------------------------------------------------------------
# Basic correctness
# ---------------------------------------------------------------------------


def test_rmse_known_value() -> None:
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    pred = np.array([1.0, 2.5, 2.5, 5.0])
    assert pytest.approx(rmse(obs, pred), rel=1e-5) == 0.612372


def test_mae_known_value() -> None:
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    pred = np.array([1.0, 2.5, 2.5, 5.0])
    assert pytest.approx(mae(obs, pred), rel=1e-5) == 0.5


def test_mbe_sign_convention() -> None:
    """MBE = mean(predicted - observed), positive when predictions are high."""
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    pred = np.array([1.0, 2.5, 2.5, 5.0])
    assert pytest.approx(mbe(obs, pred), rel=1e-5) == 0.25


def test_mbe_negative_when_underpredicting() -> None:
    obs = np.array([2.0, 3.0])
    pred = np.array([1.0, 2.0])
    assert mbe(obs, pred) < 0


def test_correlation_r_squared_perfect_relationship() -> None:
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    pred = obs * 2  # perfect correlation even though not 1:1
    assert pytest.approx(correlation_r_squared(obs, pred), abs=1e-9) == 1.0


def test_correlation_r_squared_in_unit_interval() -> None:
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    pred = np.array([1.0, 2.5, 2.5, 5.0])
    r2 = correlation_r_squared(obs, pred)
    assert 0.0 <= r2 <= 1.0


def test_correlation_r_squared_needs_two_points() -> None:
    assert math.isnan(correlation_r_squared(np.array([1.0]), np.array([1.0])))


def test_coefficient_of_determination_perfect() -> None:
    obs = np.array([1.0, 2.0, 3.0])
    assert pytest.approx(coefficient_of_determination(obs, obs), abs=1e-9) == 1.0


def test_coefficient_of_determination_single_point_is_nan() -> None:
    assert math.isnan(coefficient_of_determination(np.array([1.0]), np.array([1.0])))


# ---------------------------------------------------------------------------
# NaN handling
# ---------------------------------------------------------------------------


def test_rmse_ignores_nan_pairs() -> None:
    obs = np.array([1.0, np.nan, 3.0])
    pred = np.array([1.0, 2.0, 3.0])
    # Only (1,1) and (3,3) are used → RMSE = 0
    assert pytest.approx(rmse(obs, pred), abs=1e-9) == 0.0


def test_mae_ignores_nan_pairs() -> None:
    obs = np.array([np.nan, 2.0])
    pred = np.array([1.0, 2.0])
    assert pytest.approx(mae(obs, pred), abs=1e-9) == 0.0


def test_mbe_ignores_nan_pairs() -> None:
    obs = np.array([1.0, np.nan])
    pred = np.array([1.5, 999.0])
    assert pytest.approx(mbe(obs, pred), abs=1e-9) == 0.5


def test_metrics_handle_inf_same_as_nan() -> None:
    obs = np.array([1.0, np.inf, 3.0])
    pred = np.array([1.0, 2.0, 3.0])
    # Only finite pairs used
    assert pytest.approx(rmse(obs, pred), abs=1e-9) == 0.0


# ---------------------------------------------------------------------------
# summarise_predictions
# ---------------------------------------------------------------------------


def test_summarise_predictions_returns_expected_keys() -> None:
    keys = summarise_predictions(np.array([1.0, 2.0]), np.array([1.0, 2.0]))
    assert set(keys) == {"n", "r2", "corr_r2", "rmse", "mae", "mbe"}


def test_summarise_predictions_n_matches_clean_count() -> None:
    obs = np.array([1.0, np.nan, 3.0])
    pred = np.array([1.0, 99.0, 3.0])
    result = summarise_predictions(obs, pred)
    assert result["n"] == 2.0


def test_summarise_predictions_constant_prediction_has_nan_corr_r2() -> None:
    result = summarise_predictions(np.array([1.0, 2.0, 3.0]), np.array([5.0, 5.0, 5.0]))
    assert math.isnan(result["corr_r2"])


def test_summarise_predictions_near_constant_prediction_has_nan_corr_r2() -> None:
    pred = np.array([5.0, 5.0, 5.0 + np.finfo("float64").eps / 2])
    result = summarise_predictions(np.array([1.0, 2.0, 3.0]), pred)
    assert math.isnan(result["corr_r2"])


# ---------------------------------------------------------------------------
# summarise_cv_rows
# ---------------------------------------------------------------------------


def test_summarise_cv_rows_computes_mean_and_sd() -> None:
    rows = [{"r2": 0.8, "rmse": 10.0}, {"r2": 0.9, "rmse": 8.0}]
    summary = summarise_cv_rows(rows)
    assert pytest.approx(float(summary["r2_mean"].iloc[0]), rel=1e-5) == 0.85
    assert "r2_sd" in summary.columns


def test_summarise_cv_rows_single_row_sd_zero() -> None:
    rows = [{"r2": 0.8}]
    summary = summarise_cv_rows(rows)
    assert float(summary["r2_sd"].iloc[0]) == 0.0
