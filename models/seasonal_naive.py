import json
from pathlib import Path

import duckdb
import mlflow
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "warehouse"
    / "fleetsense_clean_2025.duckdb"
)

OUTPUT_DIR = PROJECT_ROOT / "reports"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = "2025-01-01"
END_DATE = "2026-01-01"

LAG_HOURS = 168
FORECAST_HOURS = 168

SEED = 42

FOLD_ORIGINS = [
    "2025-09-01",
    "2025-10-01",
    "2025-11-01",
]


# ==================================================
# 2. LOAD DATA FROM EXISTING TEAM DATABASE
# ==================================================

def load_hourly_net_flow():

    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    con = duckdb.connect(
        str(DB_PATH),
        read_only=True
    )

    try:
        query = """
        SELECT
            DATE_TRUNC('hour', pickup_datetime) AS forecast_hour,
            pickup_location_id AS zone_id,
            COUNT(*) AS net_flow
        FROM clean_trips
        WHERE pickup_datetime >= TIMESTAMP '2025-01-01 00:00:00'
          AND pickup_datetime < TIMESTAMP '2026-01-01 00:00:00'
          AND pickup_location_id IS NOT NULL
        GROUP BY 1, 2
        ORDER BY 2, 1
        """

        data = con.execute(query).df()

    finally:
        con.close()

    if data.empty:
        raise ValueError("No 2025 data found.")

    data["forecast_hour"] = pd.to_datetime(
        data["forecast_hour"]
    )

    print("Hourly pickup demand loaded successfully.")

    return data


# ==================================================
# 3. CREATE COMPLETE HOURLY GRID
# ==================================================

def create_hourly_grid(data):

    zones = sorted(data["zone_id"].unique())

    hours = pd.date_range(
        start=START_DATE,
        end="2025-12-31 23:00:00",
        freq="h"
    )

    grid = pd.MultiIndex.from_product(
        [zones, hours],
        names=["zone_id", "forecast_hour"]
    ).to_frame(index=False)

    hourly = grid.merge(
        data,
        on=["zone_id", "forecast_hour"],
        how="left"
    )

    hourly["net_flow"] = (
        hourly["net_flow"].fillna(0)
    )

    hourly = hourly.sort_values(
        ["zone_id", "forecast_hour"]
    ).reset_index(drop=True)

    return hourly


# ==================================================
# 4. SEASONAL NAIVE FORECAST
# ==================================================

def create_forecast(hourly):

    hourly["prediction"] = (
        hourly.groupby("zone_id")["net_flow"]
        .shift(LAG_HOURS)
    )

    return hourly


# ==================================================
# 5. ROLLING ORIGIN EVALUATION
# ==================================================

def evaluate_folds(hourly):

    results = []
    prediction_frames = []

    for fold_number, origin in enumerate(
        FOLD_ORIGINS,
        start=1
    ):

        origin = pd.Timestamp(origin)

        end = origin + pd.Timedelta(
            hours=FORECAST_HOURS
        )

        test = hourly[
            (hourly["forecast_hour"] >= origin)
            & (hourly["forecast_hour"] < end)
        ].copy()

        test = test.dropna(
            subset=["prediction"]
        )

        if test.empty:
            raise ValueError(
                f"No predictions for fold {fold_number}"
            )

        actual = test["net_flow"]
        predicted = test["prediction"]

        mae = mean_absolute_error(
            actual,
            predicted
        )

        rmse = np.sqrt(
            mean_squared_error(
                actual,
                predicted
            )
        )

        total_actual = actual.abs().sum()

        wape = (
            (actual - predicted).abs().sum()
            / total_actual
            if total_actual > 0
            else np.nan
        )

        results.append({

            "fold": fold_number,
            "origin": str(origin.date()),
            "MAE": float(mae),
            "RMSE": float(rmse),
            "WAPE": float(wape),
            "records": len(test)

        })

        test["fold"] = fold_number

        prediction_frames.append(test)

        print(
            f"Fold {fold_number} completed | "
            f"MAE: {mae:.4f} | "
            f"RMSE: {rmse:.4f}"
        )

    scores = pd.DataFrame(results)

    predictions = pd.concat(
        prediction_frames,
        ignore_index=True
    )

    return scores, predictions


# ==================================================
# 6. MLflow TRACKING
# ==================================================

def log_mlflow(scores):

    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    
    mlflow.set_experiment(
        "FleetSense-Seasonal-Naive"
    )

    with mlflow.start_run(
        run_name="seasonal-naive-168-hour"
    ):

        mlflow.log_param(
            "model",
            "seasonal_naive"
        )

        mlflow.log_param(
            "lag_hours",
            LAG_HOURS
        )

        mlflow.log_param(
            "forecast_hours",
            FORECAST_HOURS
        )

        mlflow.log_param(
            "data_version",
            "2025-yellow-taxi"
        )

        mlflow.log_param(
            "seed",
            SEED
        )

        mlflow.log_param(
            "database",
            DB_PATH.name
        )

        for _, row in scores.iterrows():

            fold = int(row["fold"])

            mlflow.log_metric(
                f"fold_{fold}_MAE",
                float(row["MAE"])
            )

            mlflow.log_metric(
                f"fold_{fold}_RMSE",
                float(row["RMSE"])
            )

            if not np.isnan(row["WAPE"]):

                mlflow.log_metric(
                    f"fold_{fold}_WAPE",
                    float(row["WAPE"])
                )

        mlflow.log_metric(
            "mean_MAE",
            float(scores["MAE"].mean())
        )

        mlflow.log_metric(
            "mean_RMSE",
            float(scores["RMSE"].mean())
        )

        score_file = (
            OUTPUT_DIR
            / "seasonal_naive_scores.csv"
        )

        scores.to_csv(
            score_file,
            index=False
        )

        mlflow.log_artifact(
            str(score_file)
        )
        config = {
            "model_name": "seasonal_naive",
            "method": "same_hour_last_week",
            "lag_hours": LAG_HOURS,
            "forecast_hours": FORECAST_HOURS,
            "data_version": "2025-yellow-taxi",
            "seed": SEED
        }

        config_file = OUTPUT_DIR / "seasonal_naive_config.json"

        with open(config_file, "w") as f:
            json.dump(config, f, indent=4)

        mlflow.log_artifact(
            str(config_file),
            artifact_path="model"
        )


# ==================================================
# 7. MAIN FUNCTION
# ==================================================
def evaluate_by_zone_and_hour_band(predictions):

    data = predictions.copy()

    # Hour-wise grouping
    data["hour"] = data["forecast_hour"].dt.hour

    data["hour_band"] = pd.cut(
        data["hour"],
        bins=[-1, 5, 11, 17, 23],
        labels=[
            "Overnight",
            "Morning",
            "Afternoon",
            "Evening"
        ]
    )

    def calculate_metrics(group):

        actual = group["net_flow"]
        predicted = group["prediction"]

        mae = mean_absolute_error(actual, predicted)

        rmse = np.sqrt(
            mean_squared_error(actual, predicted)
        )

        denominator = actual.abs().sum()

        wape = (
            (actual - predicted).abs().sum() / denominator
            if denominator > 0 else np.nan
        )

        return pd.Series({
            "MAE": mae,
            "RMSE": rmse,
            "WAPE": wape,
            "records": len(group)
        })

    zone_scores = (
        data.groupby("zone_id", observed=True)
        .apply(calculate_metrics)
        .reset_index()
    )

    hour_scores = (
        data.groupby("hour_band", observed=True)
        .apply(calculate_metrics)
        .reset_index()
    )

    zone_scores.to_csv(
        OUTPUT_DIR / "seasonal_naive_zone_scores.csv",
        index=False
    )

    hour_scores.to_csv(
        OUTPUT_DIR / "seasonal_naive_hour_band_scores.csv",
        index=False
    )

    print("\nZONE-WISE RESULTS")
    print(zone_scores.to_string(index=False))

    print("\nHOUR-BAND RESULTS")
    print(hour_scores.to_string(index=False))
def main():

    print("=" * 50)
    print("FLEETSENSE SEASONAL NAIVE BASELINE")
    print("=" * 50)

    print("\nDatabase:", DB_PATH)

    print("\nLoading 2025 team data...")

    data = load_hourly_net_flow()

    print("\nCreating hourly zone grid...")

    hourly = create_hourly_grid(data)

    print("Total zones:", hourly["zone_id"].nunique())

    print(
        "First hour:",
        hourly["forecast_hour"].min()
    )

    print(
        "Last hour:",
        hourly["forecast_hour"].max()
    )

    print("\nGenerating seasonal naive forecast...")

    hourly = create_forecast(hourly)

    print("\nRunning rolling-origin evaluation...")

    scores, predictions = evaluate_folds(hourly)
    evaluate_by_zone_and_hour_band(predictions)

    print("\nBASELINE RESULTS")

    print(
        scores.to_string(index=False)
    )

    prediction_file = (
        OUTPUT_DIR
        / "seasonal_naive_predictions.csv"
    )

    predictions.to_csv(
        prediction_file,
        index=False
    )

    print("\nLogging metrics to MLflow...")

    log_mlflow(scores)

    print("\nSeasonal Naive baseline completed.")

    print("Results folder:", OUTPUT_DIR)


if __name__ == "__main__":

    main()