# FleetSense Phase 2 – PRD Summary

## 1. Project Objective
The objective of Phase 2 is to develop a forecasting system that predicts hourly taxi demand for the next seven days across different NYC taxi zones.

## 2. Data Sources
- NYC TLC monthly trip records (Parquet files).
- Official NYC TLC data dictionary.
- Taxi zone lookup table.

## 3. Main Requirements
- Collect and prepare historical taxi trip data.
- Perform data cleaning and feature engineering.
- Build a seasonal-naive baseline model.
- Develop at least two forecasting model families.
- Evaluate models using rolling-origin backtesting with at least three folds.
- Track experiments using MLflow.
- Build a prediction API using FastAPI.
- Prepare a model card.

## 4. CR-2 Requirement
The system must also provide four-hour shift-level forecasts with prediction intervals and interval coverage evaluation.

## 5. Technology Stack
Python, Pandas/Polars, DuckDB, Scikit-learn, LightGBM, Statsmodels, MLflow, FastAPI, Streamlit, Docker and GitHub Actions.

## 6. Expected Outcome
A reliable taxi-demand forecasting system that helps MetroCab understand future demand and plan its fleet operations.

## 7. Important Note
The team's specific business question in the Team Workspace must also be included when finalising the project requirements.
