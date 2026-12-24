# CityPulse — Citi Bike Demand Explorer

CityPulse looks at pickup patterns at busy New York Citi Bike stations. Choose a station and weekday to compare a gradient-boosting estimate with a simple historical average. The public demo runs the model in your browser.

**[Open the live demo](https://synpmk.github.io/citypulse-bike-forecast/)** · [Source data](https://citibikenyc.com/system-data)

This is a portfolio and learning project, not a live operations system. It uses one month of historical trips; it does not account for weather, station capacity, closures, or current events.

## What the model does

- Groups public trip records into hourly pickups for the 30 busiest origin stations.
- Uses the 20 busiest stations in the training period for the model.
- Trains gradient-boosted regression trees on station, hour, and weekday patterns.
- Holds out the last seven days of the month for testing and compares mean absolute error (MAE) against a weekday-and-hour average.
- Exports only model parameters, station names, and evaluation metadata for browser inference. Raw trip records are not included in the repository or model artifact.

### Current evaluation

The checked-in aggregate uses November 2026 trips. On the final seven days, the model's MAE was **7.888 rides per station-hour**, compared with **8.079** for the baseline (a **2.37% lower MAE** on this split). The test set contains 3,360 station-hours. This is a modest improvement on one month, not evidence that the model will perform similarly in other months or cities.

The aggregate covers 30 stations and 21,600 station-hour rows. Training uses the first 23 days; testing uses the last 7. The public page shows the split dates and metrics so the comparison can be checked.

## Run it locally

The quickest option is Docker Compose:

```sh
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080). The app includes a React interface, Express API, MongoDB model-card store, and a FastAPI/scikit-learn service. Stop the services with `Ctrl+C`; use `docker compose down` to stop and remove the containers. MongoDB data stays in a local named volume.

For frontend/API development, start the MongoDB and model services with `docker compose up --build mongo ml`, then run:

```sh
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The API expects MongoDB at `127.0.0.1:27017` and the model service at `127.0.0.1:8000`.

## Tests and model refresh

Use Node.js 20.19 or newer and Python 3.12.

```sh
npm test
npm run build
python -m pip install -r ml/requirements-test.txt
python -m unittest discover -s ml -p "test_*.py"
```

To prepare a newer monthly dataset and rebuild the browser model:

```sh
python -m pip install -r ml/requirements.txt
python -m ml.prepare_data --month latest
python -m ml.export_model --output client/public/model.json
```

The public workflow refreshes from the latest available monthly archive on its scheduled run. It also deploys after a successful push to `main`. The local aggregate is kept small and does not contain trip-level records.

## Project layout

- `client/`: React + Vite dashboard and browser-side model evaluator.
- `server/`: Express API, request validation, rate limiting, and model-card persistence.
- `ml/`: station-hour aggregation, chronological evaluation, FastAPI service, and model export.
- `data/hourly_demand.csv`: prepared public aggregate used for reproducible local runs.
- `compose.yaml`: local MongoDB, API, and model services.

The public page sends no station/day selections to a prediction API; it evaluates the downloaded model in the browser. The local Compose app sends the selected station and weekday to the model service and stores only public model-card metadata, not forecast requests.
