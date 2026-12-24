import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { createServer } from "node:http";

import { createApp } from "./app.js";

let server;
let baseUrl;
const updates = [];
const calls = [];

before(async () => {
  const app = createApp({
    fetchImpl: async (url, options = {}) => {
      calls.push({ url, options });
      if (url.endsWith("/model-card")) {
        return Response.json({
          modelId: "citypulse-gradient-boosting-v1",
          modelName: "Gradient-boosted regression trees",
          dataMonth: "202611",
        });
      }
      if (url.endsWith("/forecast")) {
        return Response.json({
          stationId: "station-1",
          weekday: 0,
          series: [{ hour: 0, model: 4, baseline: 3 }],
        });
      }
      return Response.json({ status: "ok" });
    },
    modelCardStore: {
      findOneAndUpdate: async (...args) => { updates.push(args); },
    },
  });
  server = createServer(app);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  baseUrl = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
});

test("model-card endpoint persists metadata only", async () => {
  const response = await fetch(`${baseUrl}/api/model-card`);
  assert.equal(response.status, 200);
  assert.equal((await response.json()).dataMonth, "202611");
  assert.equal(updates.length, 1);
  assert.equal(updates[0][0].modelId, "citypulse-gradient-boosting-v1");
});

test("forecast validates inputs and forwards valid selections without persistence", async () => {
  const beforeUpdates = updates.length;
  const invalid = await fetch(`${baseUrl}/api/forecast`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ stationId: "", weekday: 7 }),
  });
  assert.equal(invalid.status, 400);
  const callsBeforeValid = calls.length;

  const response = await fetch(`${baseUrl}/api/forecast`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ stationId: "station-1", weekday: 0 }),
  });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).series[0].model, 4);
  assert.equal(calls.length, callsBeforeValid + 1);
  assert.equal(updates.length, beforeUpdates);
});
