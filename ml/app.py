from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ml.model import ModelBundle, forecast_series, load_model_bundle


class ForecastRequest(BaseModel):
    station_id: str = Field(alias="stationId", min_length=1, max_length=100)
    weekday: int = Field(ge=0, le=6)


def model_card(bundle: ModelBundle) -> dict:
    return {
        "modelId": "citypulse-gradient-boosting-v1",
        "modelName": "Gradient-boosted regression trees",
        "sourceUrl": "https://citibikenyc.com/system-data",
        "stations": bundle.stations,
        "metrics": bundle.metrics,
        "sampleCount": bundle.sample_count,
        "dataMonth": bundle.data_month,
        "dataRange": bundle.data_range,
        "trainRange": bundle.train_range,
        "testRange": bundle.test_range,
        "limitations": [
            "One month of historical trips; this is a pattern explorer, not a live operational forecast.",
            "Only the 20 busiest origin stations in the training period are included.",
            "Weather, station capacity, closures, and real-time events are not modeled.",
        ],
    }


def create_app(bundle_provider=load_model_bundle) -> FastAPI:
    app = FastAPI(title="CityPulse Forecast API", version="1.0.0")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/model-card")
    def get_model_card() -> dict:
        return model_card(bundle_provider())

    @app.post("/forecast")
    def create_forecast(request: ForecastRequest) -> dict:
        bundle = bundle_provider()
        try:
            series = forecast_series(bundle, request.station_id, request.weekday)
        except KeyError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return {
            "stationId": request.station_id,
            "weekday": request.weekday,
            "series": series,
        }

    return app


app = create_app()
