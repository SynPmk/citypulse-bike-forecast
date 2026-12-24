import express from "express";
import rateLimit from "express-rate-limit";
import { z } from "zod";

const forecastSchema = z.object({
  stationId: z.string().trim().min(1).max(100),
  weekday: z.number().int().min(0).max(6),
}).strict();

export function createApp({
  fetchImpl = fetch,
  modelCardStore = null,
  staticDirectory = null,
  mlServiceUrl = process.env.ML_SERVICE_URL || "http://127.0.0.1:8000",
} = {}) {
  const app = express();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "16kb" }));
  app.use("/api", rateLimit({
    windowMs: 60_000,
    limit: 60,
    standardHeaders: "draft-8",
    legacyHeaders: false,
    handler: (_request, response) => {
      response.status(429).json({ error: "Too many requests. Try again in a minute." });
    },
  }));

  async function callModel(path, options) {
    const response = await fetchImpl(`${mlServiceUrl}${path}`, options);
    const data = await response.json();
    if (!response.ok) {
      const error = new Error(data.detail || "The model service returned an error.");
      error.status = response.status;
      throw error;
    }
    return data;
  }

  app.get("/api/health", async (_request, response) => {
    try {
      await callModel("/health");
      response.json({ status: "ok" });
    } catch {
      response.status(503).json({ status: "unavailable", error: "The model service is unavailable." });
    }
  });

  app.get("/api/model-card", async (_request, response, next) => {
    try {
      const card = await callModel("/model-card");
      if (modelCardStore) {
        await modelCardStore.findOneAndUpdate(
          { modelId: card.modelId },
          card,
          { upsert: true, new: true, runValidators: true, setDefaultsOnInsert: true },
        );
      }
      response.json(card);
    } catch (error) {
      next(error);
    }
  });

  app.post("/api/forecast", async (request, response, next) => {
    const parsed = forecastSchema.safeParse(request.body);
    if (!parsed.success) {
      response.status(400).json({ error: "Choose a station and a weekday from the available options." });
      return;
    }
    try {
      const forecast = await callModel("/forecast", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(parsed.data),
      });
      response.json(forecast);
    } catch (error) {
      next(error);
    }
  });

  app.use("/api", (_request, response) => {
    response.status(404).json({ error: "API endpoint not found." });
  });

  if (staticDirectory) {
    app.use(express.static(staticDirectory, { index: false }));
    app.get("*", (_request, response, next) => {
      response.sendFile("index.html", { root: staticDirectory }, (error) => {
        if (error) next(error);
      });
    });
  }

  app.use((error, _request, response, _next) => {
    const status = Number.isInteger(error.status)
      ? error.status
      : error.type === "entity.parse.failed" ? 400 : 502;
    response.status(status).json({
      error: status === 400
        ? "The request body must be valid JSON."
        : status >= 500 ? "A service is temporarily unavailable." : error.message,
    });
  });
  return app;
}
