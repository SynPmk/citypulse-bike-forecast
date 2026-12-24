import { useEffect, useMemo, useState } from "react";

import ForecastChart from "./ForecastChart.jsx";
import { predictCityPulse } from "./static-model.js";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function formatMonth(month) {
  if (!/^\d{6}$/.test(month ?? "")) return "—";
  return new Date(Number(month.slice(0, 4)), Number(month.slice(4, 6)) - 1)
    .toLocaleDateString("en-US", { month: "long", year: "numeric" });
}

function formatHour(hour) {
  return `${String(hour).padStart(2, "0")}:00`;
}

function App() {
  const isStaticDemo = import.meta.env.VITE_STATIC_MODEL === "true";
  const [modelCard, setModelCard] = useState(null);
  const [staticModel, setStaticModel] = useState(null);
  const [stationId, setStationId] = useState("");
  const [weekday, setWeekday] = useState("0");
  const [series, setSeries] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [loadingCard, setLoadingCard] = useState(true);

  useEffect(() => {
    let active = true;
    const url = isStaticDemo
      ? `${import.meta.env.BASE_URL}model.json`
      : "/api/model-card";
    fetch(url, {
      cache: isStaticDemo ? "no-cache" : "default",
      signal: AbortSignal.timeout(15_000),
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || data.error || "Could not load the model details.");
        if (active) {
          setModelCard(data);
          if (isStaticDemo) setStaticModel(data);
        }
      })
      .catch((requestError) => {
        if (active) setError(requestError.message || "Could not load the model details.");
      })
      .finally(() => {
        if (active) setLoadingCard(false);
      });
    return () => { active = false; };
  }, [isStaticDemo]);

  useEffect(() => {
    if (!stationId && modelCard?.stations?.length) {
      setStationId(modelCard.stations[0].id);
    }
  }, [modelCard, stationId]);

  const selectedStation = useMemo(
    () => modelCard?.stations?.find((station) => station.id === stationId),
    [modelCard, stationId],
  );
  const peak = useMemo(
    () => series?.reduce((highest, point) => point.model > highest.model ? point : highest, series[0]),
    [series],
  );

  async function submitForecast(event) {
    event.preventDefault();
    setError("");
    setSeries(null);
    if (!stationId || !Number.isInteger(Number(weekday))) {
      setError("Choose a station and day to see the hourly pattern.");
      return;
    }
    setLoading(true);
    try {
      if (isStaticDemo) {
        if (!staticModel) throw new Error("The model is still loading. Try again in a moment.");
        setSeries(predictCityPulse(staticModel, stationId, Number(weekday)));
      } else {
        const response = await fetch("/api/forecast", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ stationId, weekday: Number(weekday) }),
          signal: AbortSignal.timeout(20_000),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || data.detail || "The forecast service is unavailable.");
        setSeries(data.series);
      }
    } catch (requestError) {
      setError(requestError.message || "Could not calculate the hourly pattern.");
    } finally {
      setLoading(false);
    }
  }

  const metrics = modelCard?.metrics;
  const modelMonth = formatMonth(modelCard?.dataMonth);
  const comparison = typeof metrics?.maeChangePercent === "number"
    ? `${Math.abs(metrics.maeChangePercent).toFixed(1)}% ${metrics.maeChangePercent >= 0 ? "lower" : "higher"} error than baseline`
    : "Comparison unavailable";

  return (
    <div className="page-shell">
      <header className="topbar">
        <a className="wordmark" href={import.meta.env.BASE_URL} aria-label="CityPulse home">
          <span className="mark" aria-hidden="true"><i /><i /><i /><i /></span>
          <span>citypulse<span className="wordmark-dot">.</span></span>
        </a>
        <div className="topbar-right">
          <span className="demo-label"><span className="live-dot" /> {isStaticDemo ? "PUBLIC DEMO" : "LOCAL APP"}</span>
          <a href="https://github.com/SynPmk/citypulse-bike-forecast" target="_blank" rel="noreferrer">Source code <span aria-hidden="true">↗</span></a>
        </div>
      </header>

      <main>
        <section className="intro">
          <div className="eyebrow"><span /> NEW YORK CITY · BIKE SHARE</div>
          <h1>When does your<br /><em>station get busy?</em></h1>
          <p>Pick a Citi Bike station and a day of the week to explore its typical hourly pickup pattern. The model learns from a month of public trip data.</p>
        </section>

        <section className="notice" role="note">
          <span className="notice-icon" aria-hidden="true">i</span>
          <p><strong>A historical pattern, not a live forecast.</strong> The model uses {modelMonth === "—" ? "a month of historical trips" : `${modelMonth} trips`}. It doesn’t account for weather, service changes, station capacity, or current events.</p>
        </section>

        <div className="content-grid">
          <section className="panel explorer">
            <div className="panel-header">
              <div>
                <span className="section-label">DEMAND EXPLORER</span>
                <h2>Choose a station</h2>
              </div>
              <span className="station-count">{modelCard?.stations?.length ?? "—"} stations</span>
            </div>
            <p className="panel-description">Compare the model with a simple average for the same station, weekday, and hour.</p>

            {loadingCard ? (
              <div className="loading-state">Loading station and model details…</div>
            ) : modelCard?.stations?.length ? (
              <form className="controls" onSubmit={submitForecast}>
                <label>
                  <span>Bike station</span>
                  <select value={stationId} onChange={(event) => { setStationId(event.target.value); setSeries(null); }}>
                    {modelCard.stations.map((station) => (
                      <option key={station.id} value={station.id}>{station.name}</option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Day of the week</span>
                  <select value={weekday} onChange={(event) => { setWeekday(event.target.value); setSeries(null); }}>
                    {DAYS.map((day, index) => <option key={day} value={index}>{day}</option>)}
                  </select>
                </label>
                <button className="submit-button" type="submit" disabled={loading}>
                  {loading ? "Calculating…" : "Show hourly pattern"}
                  {!loading && <span aria-hidden="true">→</span>}
                </button>
              </form>
            ) : (
              <div className="error-box" role="alert">{error || "Station information is unavailable right now."}</div>
            )}

            {error && modelCard?.stations?.length > 0 && <div className="error-box" role="alert">{error}</div>}

            {series && (
              <section className="forecast-result" aria-live="polite">
                <div className="result-heading">
                  <div>
                    <span className="section-label">ESTIMATED PICKUPS PER HOUR</span>
                    <h3>{selectedStation?.name} <span>·</span> {DAYS[Number(weekday)]}</h3>
                  </div>
                  {peak && (
                    <div className="peak-stat">
                      <strong>{formatHour(peak.hour)}</strong>
                      <span>busier hour</span>
                    </div>
                  )}
                </div>
                <ForecastChart series={series} />
                <p className="chart-caption">The curve shows a typical pattern learned from the historical month—not a count of bikes available now.</p>
              </section>
            )}
          </section>

          <aside className="side-column">
            <section className="panel model-card">
              <div className="panel-title"><span className="panel-icon">↗</span><h2>How it performed</h2></div>
              <p className="panel-description">A test on the last seven days of the month, kept separate from training.</p>
              {metrics ? (
                <>
                  <div className="metric-grid">
                    <div><span>Model MAE</span><strong>{metrics.modelMae.toFixed(1)}</strong><small>rides per hour</small></div>
                    <div><span>Baseline MAE</span><strong>{metrics.baselineMae.toFixed(1)}</strong><small>rides per hour</small></div>
                  </div>
                  <div className={`comparison ${metrics.maeChangePercent >= 0 ? "comparison-better" : "comparison-worse"}`}>
                    {comparison}
                  </div>
                  <div className="test-meta">
                    <span>{metrics.testSamples.toLocaleString()} held-out station-hours</span>
                    <span>Test period: {modelCard.testRange?.start?.slice(0, 10)} to {modelCard.testRange?.end?.slice(0, 10)}</span>
                  </div>
                </>
              ) : (
                <div className="loading-state">{error || "Model metrics are unavailable."}</div>
              )}
              <a className="source-link" href={modelCard?.sourceUrl || "https://citibikenyc.com/system-data"} target="_blank" rel="noreferrer">
                Citi Bike System Data <span aria-hidden="true">↗</span>
              </a>
            </section>

            <section className="panel method-card">
              <div className="panel-title"><span className="panel-icon">∿</span><h2>What’s under the hood</h2></div>
              <div className="method-row"><span>01</span><p>Official trip records are grouped into hourly pickups for the 30 busiest origin stations.</p></div>
              <div className="method-row"><span>02</span><p>A gradient-boosted model learns station, hour, and weekday patterns.</p></div>
              <div className="method-row"><span>03</span><p>Its mean absolute error is compared with a weekday-and-hour average.</p></div>
            </section>

            <section className="privacy-card">
              <span aria-hidden="true">⌁</span>
              <p><strong>{isStaticDemo ? "Your choices stay on this device." : "Inputs aren’t saved."}</strong> {isStaticDemo ? "The public page runs the model in your browser; your selections aren’t sent to a server." : "The local API uses your station and day only to calculate a result."}</p>
            </section>
          </aside>
        </div>

        <section className="limitations">
          <span className="section-label">A NOTE ON THE DATA</span>
          <p>This demo uses one month of historical NYC Citi Bike trips and focuses on the stations with the most departures. It is not a real-time operations tool; the test results may not carry over to another month, station, or unusual event.</p>
        </section>
      </main>

      <footer>
        <span>CITYPULSE <i>/</i> BIKE SHARE DEMAND</span>
        <span>Model data: {modelMonth} · Public Citi Bike trip records</span>
      </footer>
    </div>
  );
}

export default App;
