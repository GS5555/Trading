import React, { useEffect, useMemo, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell, LabelList } from "recharts";
import Heatmap from "./Heatmap.jsx";

// "Analytics & Probabilities" tab. Talks to GET /api/analytics2 (Pandas engine in app/analytics.py).
const PAL = ["#5aa9e6", "#34b27b", "#f0a030", "#e5565b", "#c77dff"];
const card = { background: "#131e2c", border: "1px solid #26384d", borderRadius: 10, padding: 14, marginBottom: 14, color: "#e6ecf3" };
const inp = { background: "#1a2838", border: "1px solid #26384d", borderRadius: 7, padding: "6px 9px", color: "#e6ecf3" };
const lab = { color: "#8ea0b5", fontSize: 12.5, display: "block", marginBottom: 3 };

export default function AnalyticsTab({ apiBase = "" }) {
  const [q, setQ] = useState({ source: "sim", symbols: "NIFTY:CUR", side: "BOTH", unit: "points", targets: "20,50,100,200", min_n: 20, thr: 65, hold_hours: 6.25, metric: "win" });
  const [r, setR] = useState(null), [busy, setBusy] = useState(false), [err, setErr] = useState(""), [cell, setCell] = useState("");
  const set = (k) => (e) => setQ({ ...q, [k]: e.target.value });

  const run = async (override) => {
    setBusy(true); setErr("");
    try {
      const res = await fetch(`${apiBase}/api/analytics2?` + new URLSearchParams({ ...q, ...override }));
      if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
      setR(await res.json());
    } catch (e) { setErr(String(e.message || e)); }
    setBusy(false);
  };
  useEffect(() => { run(); /* eslint-disable-next-line */ }, []);

  const unit = r && r.unit === "percent" ? "%" : " pts";
  // Recharts wants one object per category: { cond: "Price > 9 SMA", "+20 pts": 81, ... }
  const barData = useMemo(() => !r ? [] : r.bar.labels.map((c, i) => ({ cond: c, n: r.bar.series[0].ns[i], ...Object.fromEntries(r.bar.series.map((s) => [s.name, s.values[i]])) })), [r]);
  const pieData = (p) => [{ name: "Wins", value: p.wins }, { name: "Losses", value: p.losses }];

  return (
    <div style={{ padding: 16, fontFamily: "Segoe UI, system-ui, sans-serif" }}>
      <h2 style={{ color: "#e6ecf3", marginTop: 0 }}>Analytics &amp; Probabilities</h2>
      <div style={{ ...card, display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-end" }}>
        <div><label style={lab}>Data source</label><select style={inp} value={q.source} onChange={set("source")}><option value="sim">Historical simulation</option><option value="logged">My logged trades</option><option value="both">Both</option></select></div>
        <div><label style={lab}>Symbols</label><input style={{ ...inp, width: 190 }} value={q.symbols} onChange={set("symbols")} /></div>
        <div><label style={lab}>Side</label><select style={inp} value={q.side} onChange={set("side")}><option>BOTH</option><option>LONG</option><option>SHORT</option></select></div>
        <div><label style={lab}>Targets in</label><select style={inp} value={q.unit} onChange={(e) => setQ({ ...q, unit: e.target.value, targets: e.target.value === "percent" ? "0.1,0.25,0.5,1" : "20,50,100,200" })}><option value="points">Points</option><option value="percent">Percent</option></select></div>
        <div><label style={lab}>Profit targets</label><input style={{ ...inp, width: 130 }} value={q.targets} onChange={set("targets")} /></div>
        <div><label style={lab}>Min trades</label><input style={{ ...inp, width: 70 }} type="number" value={q.min_n} onChange={set("min_n")} /></div>
        <div><label style={lab}>Hit-rate threshold %</label><input style={{ ...inp, width: 70 }} type="number" value={q.thr} onChange={set("thr")} /></div>
        <button style={{ ...inp, background: "#f0a030", color: "#1a1204", fontWeight: 700, cursor: "pointer" }} onClick={() => run()} disabled={busy}>{busy ? "Calculating..." : "Run analysis"}</button>
      </div>
      {err && <div style={{ ...card, borderColor: "#e5565b" }}>{err}</div>}
      {r && <>
        <div style={{ ...card, borderColor: "#f0a030" }}><b>{r.n}</b> trades analysed. {r.notes.map((n, i) => <div key={i} style={{ color: "#8ea0b5" }}>{n}</div>)}</div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Recommended algo rules</h3>
          {r.rules.length === 0 && <div style={{ color: "#8ea0b5" }}>No rule qualifies with the current thresholds.</div>}
          {r.rules.map((x, i) => (
            <div key={i} style={{ border: "1px solid #26384d", borderRadius: 9, padding: 10, marginBottom: 8, background: "#1a2838" }}>
              <b>#{i + 1}</b> &nbsp;<span style={{ color: "#34b27b" }}>TP {x.target}{unit}</span> · <span style={{ color: "#e5565b" }}>SL {x.stop}{unit}</span> · hit {x.hit_rate}% (n={x.n}, lower bound {x.lb}%) · {x.stable ? "stable" : "unstable"}
              <p style={{ margin: "6px 0" }}>{x.text}</p>
              <button style={{ ...inp, cursor: "pointer" }} onClick={() => navigator.clipboard.writeText(x.text)}>Copy rule</button>
            </div>
          ))}
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(420px,1fr))", gap: 14 }}>
          <div style={card}>
            <h3 style={{ marginTop: 0 }}>Profit target hit rates by indicator condition</h3>
            <ResponsiveContainer width="100%" height={380}>
              <BarChart data={barData} margin={{ top: 10, right: 10, left: 0, bottom: 70 }}>
                <CartesianGrid stroke="#26384d" strokeDasharray="3 3" />
                <XAxis dataKey="cond" interval={0} angle={-30} textAnchor="end" tick={{ fill: "#e6ecf3", fontSize: 11 }} height={90} />
                <YAxis domain={[0, 100]} unit="%" tick={{ fill: "#8ea0b5" }} />
                <Tooltip contentStyle={{ background: "#1a2838", border: "1px solid #26384d" }} formatter={(v) => `${v}%`} />
                <Legend verticalAlign="top" />
                {r.bar.series.map((s, i) => <Bar key={s.name} dataKey={s.name} fill={PAL[i % 5]}><LabelList dataKey={s.name} position="top" fill="#e6ecf3" fontSize={10} formatter={(v) => Math.round(v)} /></Bar>)}
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div style={card}>
            <h3 style={{ marginTop: 0 }}>Win / loss: RSI above 50 vs below 50</h3>
            <div style={{ display: "flex", flexWrap: "wrap" }}>
              {r.pie.map((p) => (
                <div key={p.name} style={{ flex: 1, minWidth: 200, textAlign: "center" }}>
                  <div>{p.name}: <b>{p.win_rate}%</b> wins (n={p.n})</div>
                  <ResponsiveContainer width="100%" height={260}>
                    <PieChart>
                      <Pie data={pieData(p)} dataKey="value" nameKey="name" outerRadius={85} label={({ name, value }) => `${name} ${value}`}>
                        <Cell fill="#34b27b" /><Cell fill="#e5565b" />
                      </Pie>
                      <Tooltip contentStyle={{ background: "#1a2838", border: "1px solid #26384d" }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div style={card}>
          <h3 style={{ marginTop: 0 }}>Heatmap: SMA state x RSI zone</h3>
          <div style={{ marginBottom: 8 }}>
            <label style={{ ...lab, display: "inline", marginRight: 8 }}>Cell value</label>
            <select style={inp} value={q.metric} onChange={(e) => { setQ({ ...q, metric: e.target.value }); run({ metric: e.target.value }); }}>
              <option value="win">Win rate</option>{r.targets.map((t) => <option key={t} value={`hit:${t}`}>Hit rate +{t}{unit}</option>)}
            </select>
          </div>
          <Heatmap data={r.heatmap} minN={Number(q.min_n)} onCell={(row, col, c) => setCell(c.rate == null ? "No trades in that cell." : `${row} with RSI ${col}: ${c.rate}% over ${c.n} trades.`)} />
          <div style={{ color: "#8ea0b5", marginTop: 6 }}>{cell}</div>
        </div>
      </>}
    </div>
  );
}
