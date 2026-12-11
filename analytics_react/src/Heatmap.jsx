import React from "react";
// Heatmap of win rate (or hit rate) for SMA state (rows) x RSI zone (columns). Recharts has no heatmap, so this is a CSS grid.
export default function Heatmap({ data, minN = 20, onCell }) {
  if (!data || !data.rows.length) return <div style={{ color: "#8ea0b5" }}>No data yet</div>;
  const color = (rate, n) => {
    if (rate == null) return "#1a2838";
    const t = Math.min(1, Math.abs(rate - 50) / 40), rgb = rate >= 50 ? "52,178,123" : "229,86,91";
    return `rgba(${rgb},${(0.15 + t * 0.7) * (n < minN ? 0.5 : 1)})`;
  };
  return (
    <div style={{ display: "grid", gridTemplateColumns: `170px repeat(${data.cols.length}, 1fr)`, gap: 3, color: "#e6ecf3", fontSize: 13 }}>
      <div />
      {data.cols.map((c) => <div key={c} style={{ textAlign: "center", color: "#8ea0b5" }}>RSI {c}</div>)}
      {data.rows.map((r, i) => (
        <React.Fragment key={r}>
          <div style={{ alignSelf: "center" }}>{r}</div>
          {data.cells[i].map((cell, j) => (
            <div key={j} onClick={() => onCell && onCell(r, data.cols[j], cell)} title={cell.rate == null ? "no trades" : `${cell.rate}% of ${cell.n} trades`}
              style={{ background: color(cell.rate, cell.n), border: cell.n < minN ? "1px dashed #8ea0b5" : "1px solid transparent", borderRadius: 6, padding: "8px 10px", cursor: "pointer", minHeight: 40 }}>
              {cell.rate == null ? <span style={{ color: "#8ea0b5" }}>no trades</span> : <><b>{cell.rate}%</b><div style={{ fontSize: 11, color: "#8ea0b5" }}>n={cell.n}{cell.n < minN ? " (low)" : ""}</div></>}
            </div>
          ))}
        </React.Fragment>
      ))}
    </div>
  );
}
