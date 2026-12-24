from __future__ import annotations

import argparse
import json
from pathlib import Path

from ml.model import load_model_bundle


MODEL_ID = "citypulse-gradient-boosting-v1"


def build_static_model(bundle) -> dict:
    estimator = bundle.estimator
    trees = []
    for fitted_tree in estimator.estimators_[:, 0]:
        tree = fitted_tree.tree_
        trees.append(
            {
                "left": tree.children_left.tolist(),
                "right": tree.children_right.tolist(),
                "feature": tree.feature.tolist(),
                "threshold": tree.threshold.tolist(),
                "value": tree.value[:, 0, 0].tolist(),
            }
        )
    initial = float(estimator.init_.constant_.reshape(-1)[0])
    return {
        "modelId": MODEL_ID,
        "modelName": "Gradient-boosted regression trees",
        "source": "Citi Bike System Data",
        "sourceUrl": "https://citibikenyc.com/system-data",
        "dataMonth": bundle.data_month,
        "limitations": [
            "One month of historical trips; this is a pattern explorer, not a live operational forecast.",
            "Only the 20 busiest origin stations in the training period are included.",
            "Weather, station capacity, closures, and real-time events are not modeled.",
        ],
        "stations": bundle.stations,
        "featureNames": bundle.feature_names,
        "initialPrediction": initial,
        "learningRate": float(estimator.learning_rate),
        "trees": trees,
        "baseline": bundle.baseline,
        "metrics": bundle.metrics,
        "sampleCount": bundle.sample_count,
        "dataRange": bundle.data_range,
        "trainRange": bundle.train_range,
        "testRange": bundle.test_range,
    }


def write_static_model(output_path: Path) -> dict:
    payload = build_static_model(load_model_bundle())
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export a browser-safe CityPulse model.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("client/public/model.json"),
        help="Output JSON path (default: client/public/model.json)",
    )
    args = parser.parse_args()
    model = write_static_model(args.output)
    print(
        f"Exported {model['modelId']} with {len(model['stations'])} stations and "
        f"{len(model['trees'])} trees."
    )
