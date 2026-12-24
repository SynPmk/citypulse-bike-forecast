function linePoints(series, key, width, height, maximum) {
  const padding = { top: 16, right: 18, bottom: 30, left: 44 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  return series.map((item, index) => {
    const x = padding.left + (index / 23) * plotWidth;
    const y = padding.top + (1 - item[key] / maximum) * plotHeight;
    return `${x},${y}`;
  }).join(" ");
}

export default function ForecastChart({ series }) {
  const width = 720;
  const height = 260;
  const maximum = Math.max(
    10,
    Math.ceil(Math.max(...series.flatMap((item) => [item.model, item.baseline])) / 10) * 10,
  );
  const padding = { top: 16, right: 18, bottom: 30, left: 44 };
  const plotHeight = height - padding.top - padding.bottom;

  return (
    <div className="chart-wrap">
      <svg
        className="forecast-chart"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Hourly bike pickup estimates compared with a seasonal baseline"
      >
        {[0, 0.5, 1].map((fraction) => {
          const y = padding.top + fraction * plotHeight;
          const label = Math.round(maximum * (1 - fraction));
          return (
            <g key={fraction}>
              <line x1={padding.left} x2={width - padding.right} y1={y} y2={y} className="chart-grid" />
              <text x={padding.left - 10} y={y + 4} textAnchor="end" className="chart-label">{label}</text>
            </g>
          );
        })}
        <polyline points={linePoints(series, "baseline", width, height, maximum)} className="chart-line chart-baseline" />
        <polyline points={linePoints(series, "model", width, height, maximum)} className="chart-line chart-model" />
        {[0, 6, 12, 18, 23].map((hour) => {
          const x = padding.left + (hour / 23) * (width - padding.left - padding.right);
          return <text key={hour} x={x} y={height - 8} textAnchor="middle" className="chart-label">{String(hour).padStart(2, "0")}:00</text>;
        })}
      </svg>
      <div className="chart-legend">
        <span><i className="legend-dot legend-model" /> Gradient boosting</span>
        <span><i className="legend-dot legend-baseline" /> Weekday/hour average</span>
      </div>
    </div>
  );
}
