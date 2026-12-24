import tempfile
import unittest
import zipfile
from pathlib import Path

from ml.prepare_data import aggregate_archive


class PrepareDataTests(unittest.TestCase):
    def test_aggregates_station_hour_counts_and_fills_empty_hours(self):
        csv_text = "\n".join(
            [
                "ride_id,started_at,start_station_id,start_station_name",
                "r1,2026-01-01 10:05:00,101,North Park",
                "r2,2026-01-01 10:48:00,101,North Park",
                "r3,2026-01-01 12:02:00,101,North Park",
                "r4,2026-01-01 10:20:00,202,River Walk",
            ]
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            archive_path = Path(temporary_directory) / "sample.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("trips.csv", csv_text)
            frame, month = aggregate_archive(archive_path)

        self.assertEqual(month, "202601")
        self.assertEqual(len(frame), 6)
        station = frame.loc[frame["station_id"] == "101"].set_index("hour_start")
        self.assertEqual(station["rides"].tolist(), [2, 0, 1])
        self.assertEqual(frame["rides"].sum(), 4)


if __name__ == "__main__":
    unittest.main()
