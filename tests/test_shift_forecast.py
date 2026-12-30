import pandas as pd
import pytest

from models.shift_forecast import (
    add_prediction_intervals,
    aggregate_four_hour_shifts,
    calculate_interval_coverage,
    calibrate_interval_width,
)


def sample_hourly_data():
    return pd.DataFrame({
        "forecast_hour": pd.date_range(
            "2025-01-01 00:00:00",
            periods=8,
            freq="h",
        ),
        "zone_id": [1] * 8,
        "actual": [10, 12, 11, 13, 20, 22, 21, 23],
        "prediction": [9, 11, 10, 12, 18, 20, 19, 21],
    })


def test_four_hour_aggregation():
    result = aggregate_four_hour_shifts(
        sample_hourly_data()
    )

    assert len(result) == 2
    assert result.iloc[0]["actual"] == 46
    assert result.iloc[0]["prediction"] == 42
    assert result.iloc[1]["actual"] == 86
    assert result.iloc[1]["prediction"] == 78


def test_prediction_interval_bounds():
    data = sample_hourly_data()

    result = add_prediction_intervals(
        data,
        residual_quantile=5,
    )

    assert (
        result["lower_bound"] <= result["prediction"]
    ).all()

    assert (
        result["upper_bound"] >= result["prediction"]
    ).all()


def test_interval_coverage():
    data = pd.DataFrame({
        "actual": [10, 20, 30, 40],
        "lower_bound": [8, 18, 32, 35],
        "upper_bound": [12, 22, 35, 45],
    })

    coverage = calculate_interval_coverage(data)

    assert coverage == pytest.approx(0.75)

def test_interval_width_calibration():
    residuals = [1, -2, 3, -4, 5, -6, 7, -8, 9, -10]

    width = calibrate_interval_width(
        residuals,
        confidence_level=0.95,
    )

    assert width >= 0
    assert width <= 10