# Prepared data

`hourly_demand.csv` is a compact aggregate of official Citi Bike trip records, not trip-level data. It contains hourly origin pickups for the 30 busiest stations in the November 2026 archive. Missing station-hour combinations within the month are represented as zero.

The source archive is published at [Citi Bike System Data](https://citibikenyc.com/system-data) and is intentionally not committed because the compressed month is over 200 MB. `source.json` records the source month and preparation details.

To refresh the local aggregate from the latest published month, run `python -m ml.prepare_data --month latest` from the project root.
