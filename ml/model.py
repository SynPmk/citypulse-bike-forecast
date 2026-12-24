from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = Path(os.environ.get("CITYPULSE_DATA", ROOT / "data" / "hourly_demand.csv"))
SOURCE_PATH = ROOT / "data" / "source.json"
TEST_DAYS = 7
TOP_STATIONS = 20
TIME_FEATURES = ("hour_sin", "hour_cos", "weekday_sin", "weekday_cos", "is_weekend")


@dataclass
class ModelBundle:
    estimator: GradientBoostingRegressor
    stations: list[dict[str, str]]
    feature_names: list[str]
    metrics: dict[str, float | int]
    baseline: dict[str, float]
    data_month: str
    data_range: dict[str, str]
    train_range: dict[str, str]
    test_range: dict[str, str]
    sample_count: int


def load_hourly_data(path: Path = DATA_PATH) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(
            f"Hourly demand data not found at {path}. Run ml/prepare_data.py first."
        )
    frame = pd.read_csv(
        path,
        dtype={"station_id": "string", "station_name": "string"},
        parse_dates=["hour_start"],
    )
    required = {"station_id", "station_name", "hour_start", "rides"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Hourly demand data is missing columns: {', '.join(sorted(missing))}")
    frame = frame.dropna(subset=["station_id", "station_name", "hour_start", "rides"]).copy()
    frame["station_id"] = frame["station_id"].astype(str)
    frame["hour_start"] = pd.to_datetime(frame["hour_start"], errors="coerce")
    frame["rides"] = pd.to_numeric(frame["rides"], errors="coerce")
    frame = frame.dropna(subset=["hour_start", "rides"])
    frame["rides"] = frame["rides"].clip(lower=0).astype(float)
    frame["hour"] = frame["hour_start"].dt.hour
    frame["weekday"] = frame["hour_start"].dt.dayofweek
    if frame.empty:
        raise ValueError("Hourly demand data has no usable rows.")
    if frame.duplicated(["station_id", "hour_start"]).any():
        raise ValueError("Hourly demand data must have one row per station and hour.")
    return frame.sort_values("hour_start").reset_index(drop=True)


def build_feature_matrix(frame: pd.DataFrame, station_ids: list[str]) -> tuple[np.ndarray, list[str]]:
    if not station_ids:
        raise ValueError("At least one station is required.")
    station_positions = {station_id: index for index, station_id in enumerate(station_ids)}
    unknown = set(frame["station_id"].astype(str)).difference(station_positions)
    if unknown:
        raise ValueError(f"Unknown station IDs: {', '.join(sorted(unknown))}")

    hours = frame["hour"].to_numpy(dtype=float)
    weekdays = frame["weekday"].to_numpy(dtype=float)
    station_columns = np.zeros((len(frame), len(station_ids)), dtype=float)
    for row_index, station_id in enumerate(frame["station_id"].astype(str)):
        station_columns[row_index, station_positions[station_id]] = 1.0
    time_columns = np.column_stack(
        (
            np.sin(2 * np.pi * hours / 24),
            np.cos(2 * np.pi * hours / 24),
            np.sin(2 * np.pi * weekdays / 7),
            np.cos(2 * np.pi * weekdays / 7),
            (weekdays >= 5).astype(float),
        )
    )
    names = [f"station_{index}" for index in range(len(station_ids))]
    names.extend(TIME_FEATURES)
    return np.column_stack((station_columns, time_columns)), names


def split_by_time(frame: pd.DataFrame, test_days: int = TEST_DAYS) -> tuple[pd.DataFrame, pd.DataFrame]:
    days = pd.Index(frame["hour_start"].dt.normalize().unique()).sort_values()
    if len(days) <= test_days:
        raise ValueError(f"Need more than {test_days} distinct days for a time-based holdout.")
    test_start = days[-test_days]
    train = frame.loc[frame["hour_start"] < test_start].copy()
    test = frame.loc[frame["hour_start"] >= test_start].copy()
    if train.empty or test.empty or train["hour_start"].max() >= test["hour_start"].min():
        raise ValueError("The chronological train/test split is invalid.")
    return train, test


def _baseline_table(train: pd.DataFrame) -> dict[str, float]:
    grouped = train.groupby(["station_id", "weekday", "hour"], observed=True)["rides"].mean()
    baseline = {
        f"{station_id}|{weekday}|{hour}": float(value)
        for (station_id, weekday, hour), value in grouped.items()
    }
    station_means = train.groupby("station_id", observed=True)["rides"].mean()
    baseline.update(
        {f"{station_id}|*|*": float(value) for station_id, value in station_means.items()}
    )
    weekday_hour_means = train.groupby(["weekday", "hour"], observed=True)["rides"].mean()
    baseline.update(
        {f"*|{weekday}|{hour}": float(value) for (weekday, hour), value in weekday_hour_means.items()}
    )
    baseline["*|*|*"] = float(train["rides"].mean())
    return baseline


def predict_baseline(frame: pd.DataFrame, baseline: dict[str, float], fallback: float = 0.0) -> np.ndarray:
    return np.asarray(
        [
            baseline.get(
                f"{station_id}|{weekday}|{hour}",
                baseline.get(
                    f"{station_id}|*|*",
                    baseline.get(
                        f"*|{weekday}|{hour}",
                        baseline.get("*|*|*", fallback),
                    ),
                ),
            )
            for station_id, weekday, hour in zip(
                frame["station_id"].astype(str),
                frame["weekday"],
                frame["hour"],
                strict=True,
            )
        ],
        dtype=float,
    )


def train_evaluate(frame: pd.DataFrame, data_month: str = "unknown") -> ModelBundle:
    train, test = split_by_time(frame)
    station_totals = (
        train.groupby(["station_id", "station_name"], observed=True)["rides"]
        .sum()
        .reset_index()
        .sort_values(["rides", "station_id"], ascending=[False, True])
    )
    station_rows = station_totals.drop_duplicates("station_id").head(TOP_STATIONS)
    station_ids = station_rows["station_id"].astype(str).tolist()
    stations = [
        {"id": str(row.station_id), "name": str(row.station_name)}
        for row in station_rows.itertuples(index=False)
    ]
    train = train.loc[train["station_id"].isin(station_ids)].copy()
    test = test.loc[test["station_id"].isin(station_ids)].copy()
    if len(stations) < 2 or train.empty or test.empty:
        raise ValueError("The selected time window must contain at least two active stations.")

    x_train, feature_names = build_feature_matrix(train, station_ids)
    x_test, _ = build_feature_matrix(test, station_ids)
    y_train = train["rides"].to_numpy(dtype=float)
    y_test = test["rides"].to_numpy(dtype=float)
    estimator = GradientBoostingRegressor(
        loss="huber",
        learning_rate=0.05,
        n_estimators=100,
        max_depth=2,
        min_samples_leaf=8,
        random_state=42,
    )
    estimator.fit(x_train, y_train)
    predictions = np.maximum(estimator.predict(x_test), 0)

    baseline = _baseline_table(train)
    fallback = float(train["rides"].mean())
    baseline_predictions = predict_baseline(test, baseline, fallback)
    model_mae = float(mean_absolute_error(y_test, predictions))
    baseline_mae = float(mean_absolute_error(y_test, baseline_predictions))
    rmse = float(np.sqrt(mean_squared_error(y_test, predictions)))
    metrics = {
        "modelMae": round(model_mae, 3),
        "baselineMae": round(baseline_mae, 3),
        "rmse": round(rmse, 3),
        "maeChangePercent": round(
            ((baseline_mae - model_mae) / baseline_mae * 100) if baseline_mae else 0.0,
            2,
        ),
        "trainSamples": int(len(train)),
        "testSamples": int(len(test)),
    }
    source = json.loads(SOURCE_PATH.read_text(encoding="utf-8")) if SOURCE_PATH.is_file() else {}
    data_min = frame["hour_start"].min()
    data_max = frame["hour_start"].max()
    train_min = train["hour_start"].min()
    train_max = train["hour_start"].max()
    test_min = test["hour_start"].min()
    test_max = test["hour_start"].max()
    return ModelBundle(
        estimator=estimator,
        stations=stations,
        feature_names=feature_names,
        metrics=metrics,
        baseline=baseline,
        data_month=data_month if data_month != "unknown" else str(source.get("month", "unknown")),
        data_range={"start": data_min.isoformat(), "end": data_max.isoformat()},
        train_range={"start": train_min.isoformat(), "end": train_max.isoformat()},
        test_range={"start": test_min.isoformat(), "end": test_max.isoformat()},
        sample_count=int(len(frame)),
    )


@lru_cache(maxsize=1)
def load_model_bundle() -> ModelBundle:
    frame = load_hourly_data()
    return train_evaluate(frame)


def forecast_series(bundle: ModelBundle, station_id: str, weekday: int) -> list[dict[str, float | int]]:
    if not any(station["id"] == station_id for station in bundle.stations):
        raise KeyError(f"Unknown station: {station_id}")
    hourly = pd.DataFrame(
        {
            "station_id": [station_id] * 24,
            "hour": list(range(24)),
            "weekday": [weekday] * 24,
        }
    )
    x_values, _ = build_feature_matrix(hourly, [station["id"] for station in bundle.stations])
    predictions = np.maximum(bundle.estimator.predict(x_values), 0)
    baselines = predict_baseline(hourly, bundle.baseline)
    return [
        {
            "hour": hour,
            "model": round(float(predictions[hour]), 2),
            "baseline": round(float(baselines[hour]), 2),
        }
        for hour in range(24)
    ]
