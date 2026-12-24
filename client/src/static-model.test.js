import assert from "node:assert/strict";
import test from "node:test";

import { predictCityPulse } from "./static-model.js";

const model = {
  stations: [{ id: "101", name: "North Park" }, { id: "202", name: "River Walk" }],
  featureNames: [
    "station_0", "station_1", "hour_sin", "hour_cos",
    "weekday_sin", "weekday_cos", "is_weekend",
  ],
  initialPrediction: 10,
  learningRate: 0.5,
  trees: [{
    left: [1, -1, -1],
    right: [2, -1, -1],
    feature: [2, -2, -2],
    threshold: [0, -2, -2],
    value: [0, 2, 6],
  }],
  baseline: {
    "101|0|0": 8,
    "101|*|*": 7,
    "*|0|1": 6,
    "*|*|*": 5,
  },
};

test("evaluates exported trees and returns a full hourly series", () => {
  const result = predictCityPulse(model, "101", 0);
  assert.equal(result.length, 24);
  assert.equal(result[0].model, 11);
  assert.equal(result[0].baseline, 8);
  assert.equal(result[1].baseline, 7);
});

test("rejects unknown stations, invalid weekdays, and malformed tree arrays", () => {
  assert.throws(() => predictCityPulse(model, "missing", 0), /station/i);
  assert.throws(() => predictCityPulse(model, "101", 7), /day of the week/i);
  const malformed = {
    ...model,
    trees: [{ ...model.trees[0], left: [1] }],
  };
  assert.throws(() => predictCityPulse(malformed, "101", 0), /invalid/i);
});
