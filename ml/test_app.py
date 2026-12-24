import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from ml.app import create_app
from ml.app import model_card as serialize_model_card


class FakeBundle:
    stations = [{"id": "101", "name": "North Park"}]
    metrics = {"modelMae": 2.5, "baselineMae": 3.0, "rmse": 4.0, "maeChangePercent": 16.7}
    sample_count = 500
    data_month = "202611"
    data_range = {"start": "2026-11-01T00:00:00", "end": "2026-11-30T23:00:00"}
    train_range = {"start": "2026-11-01T00:00:00", "end": "2026-11-23T23:00:00"}
    test_range = {"start": "2026-11-24T00:00:00", "end": "2026-11-30T23:00:00"}


def fake_forecast(bundle, station_id, weekday):
    return [
        {"hour": hour, "model": float(hour + 10), "baseline": float(hour + 8)}
        for hour in range(24)
    ]


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(lambda: FakeBundle()))

    def test_model_card_returns_data_scope_and_metrics(self):
        with patch("ml.app.model_card", side_effect=serialize_model_card):
            response = self.client.get("/model-card")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["dataMonth"], "202611")
        self.assertEqual(response.json()["metrics"]["modelMae"], 2.5)

    def test_forecast_endpoint_validates_inputs_and_returns_hourly_series(self):
        with patch("ml.app.forecast_series", side_effect=fake_forecast):
            response = self.client.post(
                "/forecast",
                json={"stationId": "101", "weekday": 2},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["series"]), 24)
        self.assertEqual(response.json()["series"][8]["model"], 18)

        invalid = self.client.post("/forecast", json={"stationId": "", "weekday": 8})
        self.assertEqual(invalid.status_code, 422)
