import path from "node:path";
import { fileURLToPath } from "node:url";

import mongoose from "mongoose";

import { createApp } from "./app.js";
import { ModelCard } from "./models/ModelCard.js";

const filename = fileURLToPath(import.meta.url);
const directory = path.dirname(filename);
const staticDirectory = path.resolve(directory, "../../client/dist");
const port = Number(process.env.PORT || 4000);
const mongoUri = process.env.MONGODB_URI || "mongodb://127.0.0.1:27017/citypulse";

try {
  await mongoose.connect(mongoUri, { serverSelectionTimeoutMS: 10_000 });
  const app = createApp({ modelCardStore: ModelCard, staticDirectory });
  app.listen(port, "0.0.0.0", () => {
    console.log(`CityPulse API and web app listening on port ${port}.`);
  });
} catch (error) {
  console.error("Could not start CityPulse because MongoDB is unavailable.", error);
  process.exitCode = 1;
}
