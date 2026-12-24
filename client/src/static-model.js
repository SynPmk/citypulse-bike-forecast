function assertFiniteArray(name, values, expectedLength) {
  if (
    !Array.isArray(values)
    || values.length !== expectedLength
    || !values.every((value) => Number.isFinite(value))
  ) {
    throw new Error(`The downloaded model has invalid ${name}.`);
  }
}

function buildFeatures(stationIndex, hour, weekday, stationCount) {
  const stationValues = Array(stationCount).fill(0);
  stationValues[stationIndex] = 1;
  const hourAngle = (2 * Math.PI * hour) / 24;
  const weekdayAngle = (2 * Math.PI * weekday) / 7;
  return [
    ...stationValues,
    Math.sin(hourAngle),
    Math.cos(hourAngle),
    Math.sin(weekdayAngle),
    Math.cos(weekdayAngle),
    Number(weekday >= 5),
  ];
}

function predictTree(tree, features) {
  const length = tree?.left?.length;
  assertFiniteArray("tree thresholds", tree?.threshold, length);
  assertFiniteArray("tree values", tree?.value, length);
  if (
    !Array.isArray(tree.right)
    || !Array.isArray(tree.feature)
    || tree.right.length !== length
    || tree.feature.length !== length
  ) {
    throw new Error("The downloaded model has invalid tree branches.");
  }

  let node = 0;
  for (let step = 0; step < length; step += 1) {
    if (tree.left[node] === -1 && tree.right[node] === -1) return tree.value[node];
    const featureIndex = tree.feature[node];
    if (
      !Number.isInteger(featureIndex)
      || featureIndex < 0
      || featureIndex >= features.length
      || !Number.isInteger(tree.left[node])
      || !Number.isInteger(tree.right[node])
      || tree.left[node] < 0
      || tree.right[node] < 0
      || tree.left[node] >= length
      || tree.right[node] >= length
    ) {
      throw new Error("The downloaded model has invalid tree nodes.");
    }
    node = features[featureIndex] <= tree.threshold[node]
      ? tree.left[node]
      : tree.right[node];
  }
  throw new Error("The downloaded model contains a cyclic tree.");
}

export function predictCityPulse(model, stationId, weekday) {
  if (!Array.isArray(model?.stations) || model.stations.length < 2) {
    throw new Error("The downloaded model has an invalid station list.");
  }
  if (!Number.isInteger(weekday) || weekday < 0 || weekday > 6) {
    throw new Error("Choose a valid day of the week.");
  }
  const stationIndex = model.stations.findIndex((station) => station.id === stationId);
  if (stationIndex < 0) throw new Error("Choose a station from the list.");
  if (
    !Number.isFinite(model.initialPrediction)
    || !Number.isFinite(model.learningRate)
    || !Array.isArray(model.trees)
    || model.trees.length === 0
  ) {
    throw new Error("The downloaded model has invalid parameters.");
  }

  return Array.from({ length: 24 }, (_, hour) => {
    const features = buildFeatures(stationIndex, hour, weekday, model.stations.length);
    if (model.featureNames?.length !== features.length) {
      throw new Error("The downloaded model has an invalid feature list.");
    }
    const prediction = model.trees.reduce(
      (total, tree) => total + predictTree(tree, features) * model.learningRate,
      model.initialPrediction,
    );
    const baselineKey = `${stationId}|${weekday}|${hour}`;
    const fallbackKey = `${stationId}|*|*`;
    const groupFallbackKey = `*|${weekday}|${hour}`;
    const baseline = model.baseline?.[baselineKey]
      ?? model.baseline?.[fallbackKey]
      ?? model.baseline?.[groupFallbackKey]
      ?? model.baseline?.["*|*|*"];
    if (!Number.isFinite(prediction) || !Number.isFinite(baseline)) {
      throw new Error("The downloaded model returned an invalid hourly estimate.");
    }
    return {
      hour,
      model: Number(Math.max(0, prediction).toFixed(2)),
      baseline: Number(baseline.toFixed(2)),
    };
  });
}
