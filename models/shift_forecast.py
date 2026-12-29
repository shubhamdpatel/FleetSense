"""Four-hour shift forecasts and prediction intervals for CR-2."""

import numpy as np
import pandas as pd


def aggregate_four_hour_shifts(data):
    """Aggregate hourly actuals and predictions into four-hour shifts."""

    required = {
        "forecast_hour",
        "zone_id",
        "actual",
        "prediction",
    }

    missing = required - set(data.columns)
    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    result = data.copy()
    result["forecast_hour"] = pd.to_datetime(
        result["forecast_hour"]
    )

    result["shift_start"] = (
        result["forecast_hour"].dt.floor("4h")
    )

    grouped = (
        result.groupby(
            ["zone_id", "shift_start"],
            as_index=False,
        )
        .agg(
            actual=("actual", "sum"),
            prediction=("prediction", "sum"),
            hours=("forecast_hour", "nunique"),
        )
    )

    # Only complete four-hour shifts are valid.
    grouped = grouped[grouped["hours"] == 4].copy()

    if grouped.empty:
        raise ValueError("No complete four-hour shifts found.")

    return grouped.reset_index(drop=True)


def add_prediction_intervals(data, residual_quantile):
    """Add symmetric prediction intervals using a calibrated error width."""

    if residual_quantile < 0:
        raise ValueError("Residual quantile cannot be negative.")

    result = data.copy()

    if "prediction" not in result.columns:
        raise ValueError("Missing prediction column.")

    result["lower_bound"] = np.maximum(
        0,
        result["prediction"] - residual_quantile,
    )

    result["upper_bound"] = (
        result["prediction"] + residual_quantile
    )

    return result


def calculate_interval_coverage(data):
    """Calculate the fraction of actual values inside prediction intervals."""

    required = {
        "actual",
        "lower_bound",
        "upper_bound",
    }

    missing = required - set(data.columns)
    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    if data.empty:
        raise ValueError("Cannot calculate coverage on empty data.")

    covered = (
        (data["actual"] >= data["lower_bound"])
        & (data["actual"] <= data["upper_bound"])
    )

    return float(covered.mean())
def calibrate_interval_width(
    residuals,
    confidence_level=0.95,
):
    """Estimate interval width from historical training residuals."""

    residuals = np.asarray(residuals, dtype=float)
    residuals = residuals[np.isfinite(residuals)]

    if residuals.size == 0:
        raise ValueError("No valid residuals available.")

    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be between 0 and 1.")

    absolute_errors = np.abs(residuals)

    quantile = np.quantile(
        absolute_errors,
        confidence_level,
    )

    return float(quantile)