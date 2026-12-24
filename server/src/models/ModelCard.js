import mongoose from "mongoose";

const stationSchema = new mongoose.Schema(
  {
    id: { type: String, required: true },
    name: { type: String, required: true },
  },
  { _id: false },
);

const dateRangeSchema = new mongoose.Schema(
  {
    start: { type: String, required: true },
    end: { type: String, required: true },
  },
  { _id: false },
);

const modelCardSchema = new mongoose.Schema(
  {
    modelId: { type: String, required: true, unique: true },
    modelName: { type: String, required: true },
    sourceUrl: { type: String, required: true },
    stations: { type: [stationSchema], required: true },
    metrics: {
      modelMae: { type: Number, required: true },
      baselineMae: { type: Number, required: true },
      rmse: { type: Number, required: true },
      maeChangePercent: { type: Number, required: true },
      trainSamples: { type: Number, required: true },
      testSamples: { type: Number, required: true },
    },
    sampleCount: { type: Number, required: true },
    dataMonth: { type: String, required: true },
    dataRange: { type: dateRangeSchema, required: true },
    trainRange: { type: dateRangeSchema, required: true },
    testRange: { type: dateRangeSchema, required: true },
    limitations: { type: [String], required: true },
  },
  { timestamps: true, strict: "throw" },
);

export const ModelCard = mongoose.models.ModelCard
  || mongoose.model("ModelCard", modelCardSchema);
