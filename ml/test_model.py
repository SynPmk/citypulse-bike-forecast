from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from ml.export_model import build_static_model
from ml.model import build_feature_matrix, split_by_time, train_evaluate


class ForecastModelTests(unittest.TestCase):
    def synthetic_hourly(self) -> pd.DataFrame:
        hours = pd.date_range("2026-10-01", periods=24 * 21, freq="h")
        rows = []
        for station_index, (station_id, station_name, offset) in enumerate(
            [("101", "North Park", 0), ("202", "River Walk", 5)]
        ):
            for timestamp in hours:
                morning_peak = 12 if 7 <= timestamp.hour <= 9 else 0
                evening_peak = 16 if 16 <= timestamp.hour <= 18 else 0
                weekend_factor = 4 if timestamp.day_of_week >= 5 else 0
                rows.append(
                    {
                        "station_id": station_id,
                        "station_name": station_name,
                        "hour_start": timestamp,
                        "hour": timestamp.hour,
                        "weekday": timestamp.day_of_week,
                        "rides": max(0, 10 + offset + morning_peak + evening_peak + weekend_factor + station_index),
                    }
                )
        return pd.DataFrame(rows)

    def test_split_is_chronological_and_seven_days_long(self):
        frame = self.synthetic_hourly()
        train, test = split_by_time(frame)
        self.assertLess(train["hour_start"].max(), test["hour_start"].min())
        self.assertEqual(test["hour_start"].dt.normalize().nunique(), 7)

    def test_estimator_and_baseline_produce_valid_metrics_and_forecasts(self):
        bundle = train_evaluate(self.synthetic_hourly(), data_month="202610")
        self.assertGreater(bundle.metrics["testSamples"], 0)
        self.assertGreaterEqual(bundle.metrics["modelMae"], 0)
        self.assertGreaterEqual(bundle.metrics["baselineMae"], 0)
        self.assertEqual(len(bundle.stations), 2)

    def test_browser_tree_export_reproduces_sklearn_prediction(self):
        frame = self.synthetic_hourly()
        bundle = train_evaluate(frame, data_month="202610")
        artifact = build_static_model(bundle)
        row = frame.iloc[0:1]
        x_values, _ = build_feature_matrix(row, [station["id"] for station in bundle.stations])
        expected = bundle.estimator.predict(x_values)[0]

        model = artifact
        vector = x_values[0]
        actual = model["initialPrediction"]
        for tree in model["trees"]:
            node = 0
            while tree["left"][node] != -1:
                feature = tree["feature"][node]
                node = (
                    tree["left"][node]
                    if vector[feature] <= tree["threshold"][node]
                    else tree["right"][node]
                )
            actual += model["learningRate"] * tree["value"][node]
        self.assertAlmostEqual(actual, expected, places=10)

    def test_export_contains_parameters_not_trip_rows(self):
        artifact = build_static_model(train_evaluate(self.synthetic_hourly(), data_month="202610"))
        self.assertIn("trees", artifact)
        self.assertEqual(artifact["dataMonth"], "202610")
        self.assertNotIn("hourlyRows", artifact)
        self.assertNotIn("rides", artifact)
        self.assertTrue(all(len(station) == 2 for station in artifact["stations"]))


if __name__ == "__main__":
    unittest.main()
