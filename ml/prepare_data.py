from __future__ import annotations

import argparse
import json
import re
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
BUCKET_URL = "https://s3.amazonaws.com/tripdata/"
DATA_URL_TEMPLATE = BUCKET_URL + "{month}-citibike-tripdata.zip"
TOP_STATIONS = 30
CHUNK_SIZE = 200_000
SOURCE_COLUMNS = ["started_at", "start_station_id", "start_station_name"]


def latest_available_month(now: datetime | None = None) -> str:
    current = now or datetime.now()
    current_month = current.strftime("%Y%m")
    for year in range(current.year, current.year - 3, -1):
        with urllib.request.urlopen(f"{BUCKET_URL}?prefix={year}", timeout=30) as query:
            root = ElementTree.fromstring(query.read())
        months = []
        for key in root.findall(".//{*}Key"):
            match = re.fullmatch(r"(\d{6})-citibike-tripdata\.zip", key.text or "")
            if match and match.group(1) <= current_month:
                months.append(match.group(1))
        if months:
            return max(months)
    raise RuntimeError("Could not find a recent monthly archive in the official Citi Bike bucket.")


def download_archive(month: str, archive_path: Path) -> None:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        DATA_URL_TEMPLATE.format(month=month),
        headers={"User-Agent": "CityPulse/1.0 (public research demo)"},
    )
    with urllib.request.urlopen(request, timeout=60) as response, archive_path.open("wb") as target:
        while chunk := response.read(1024 * 1024):
            target.write(chunk)


def aggregate_archive(archive_path: Path) -> tuple[pd.DataFrame, str]:
    ride_counts: Counter[tuple[str, pd.Timestamp]] = Counter()
    station_names: Counter[tuple[str, str]] = Counter()
    minimum_hour: pd.Timestamp | None = None
    maximum_hour: pd.Timestamp | None = None

    with zipfile.ZipFile(archive_path) as archive:
        csv_files = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_files:
            raise ValueError("The Citi Bike archive does not contain a CSV file.")
        for filename in csv_files:
            with archive.open(filename) as source:
                for chunk in pd.read_csv(
                    source,
                    usecols=SOURCE_COLUMNS,
                    dtype={"start_station_id": "string", "start_station_name": "string"},
                    chunksize=CHUNK_SIZE,
                    low_memory=False,
                ):
                    chunk["started_at"] = pd.to_datetime(chunk["started_at"], errors="coerce")
                    chunk = chunk.dropna(subset=SOURCE_COLUMNS)
                    chunk["start_station_id"] = chunk["start_station_id"].astype(str)
                    chunk["start_station_name"] = chunk["start_station_name"].str.strip()
                    chunk = chunk.loc[
                        (chunk["start_station_id"] != "")
                        & (chunk["start_station_name"] != "")
                    ]
                    if chunk.empty:
                        continue
                    chunk["hour_start"] = chunk["started_at"].dt.floor("h")
                    chunk = chunk.dropna(subset=["hour_start"])
                    minimum_hour = min(minimum_hour, chunk["hour_start"].min()) if minimum_hour is not None else chunk["hour_start"].min()
                    maximum_hour = max(maximum_hour, chunk["hour_start"].max()) if maximum_hour is not None else chunk["hour_start"].max()
                    grouped = chunk.groupby(["start_station_id", "hour_start"], observed=True).size()
                    ride_counts.update(
                        {
                            (str(station_id), hour_start): int(count)
                            for (station_id, hour_start), count in grouped.items()
                        }
                    )
                    station_names.update(
                        {
                            (str(station_id), str(station_name)): int(count)
                            for (station_id, station_name), count in chunk.groupby(
                                ["start_station_id", "start_station_name"],
                                observed=True,
                            ).size().items()
                        }
                    )

    if not ride_counts or minimum_hour is None or maximum_hour is None:
        raise ValueError("The Citi Bike archive contains no usable station pickup records.")

    station_totals: Counter[str] = Counter()
    for (station_id, _), count in ride_counts.items():
        station_totals[station_id] += count
    selected_ids = [
        station_id
        for station_id, _ in station_totals.most_common(TOP_STATIONS)
    ]
    chosen_names: dict[str, str] = {}
    for station_id in selected_ids:
        candidates = [
            (count, name)
            for (candidate_id, name), count in station_names.items()
            if candidate_id == station_id
        ]
        chosen_names[station_id] = max(candidates)[1]

    hours = pd.date_range(minimum_hour, maximum_hour, freq="h")
    rows = [
        {
            "station_id": station_id,
            "station_name": chosen_names[station_id],
            "hour_start": hour.isoformat(),
            "rides": ride_counts.get((station_id, hour), 0),
        }
        for station_id in selected_ids
        for hour in hours
    ]
    frame = pd.DataFrame(rows)
    month = minimum_hour.strftime("%Y%m")
    return frame, month


def prepare_data(
    month: str,
    output_path: Path,
    archive_path: Path | None = None,
) -> dict:
    if month == "latest":
        month = latest_available_month()
    if not re.fullmatch(r"\d{6}", month):
        raise ValueError("Month must be YYYYMM or 'latest'.")
    archive = archive_path or ROOT / "data" / "raw" / f"{month}-citibike-tripdata.zip"
    if not archive.is_file():
        download_archive(month, archive)
    frame, data_month = aggregate_archive(archive)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False)
    source = {
        "provider": "Citi Bike System Data",
        "datasetUrl": "https://citibikenyc.com/system-data",
        "dataUrl": DATA_URL_TEMPLATE.format(month=data_month),
        "month": data_month,
        "preparedAtUtc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "stationCount": int(frame["station_id"].nunique()),
        "hourlyRows": int(len(frame)),
        "aggregatedRideCount": int(frame["rides"].sum()),
        "aggregation": "Top 30 origin stations, hourly pickup counts; no trip-level records retained.",
    }
    source_path = output_path.parent / "source.json"
    source_path.write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate a public monthly Citi Bike trip archive.")
    parser.add_argument("--month", default="latest", help="Archive month in YYYYMM or latest.")
    parser.add_argument(
        "--archive",
        type=Path,
        help="Use an already downloaded archive instead of downloading it.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data" / "hourly_demand.csv",
        help="Path for the station-hour aggregate CSV.",
    )
    arguments = parser.parse_args()
    result = prepare_data(arguments.month, arguments.output, arguments.archive)
    print(json.dumps(result, indent=2))
