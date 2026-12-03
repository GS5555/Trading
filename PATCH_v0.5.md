# Patch v0.5 (changes only)

Install: double-click `apply_patch_v0.5.bat` inside the `algo_command_center` folder, then `restart.bat`. No new software, so `setup.bat` is not needed again.

Manual placement: each block below gives the file, the line to find, and the lines to put there.

## `app/eia.py`  (1 change block(s))

### `app/eia.py` block 1
Find the line starting: `def tankertrackers(hist):`
Remove the 6 line(s) after it, starting: `"""Latest 2 TankerTrackers results (estimate of the coming EIA crude change)."""`
Put these 10 line(s) there:
```
    """Latest 2 TankerTrackers results. Each carries its own sentiment sign from comparing the reading with the EIA forecast and with the previous reading."""
    seq = []
    for h in hist[-3:]:
        d = dt.date.fromisoformat(h["date"]); c = h["items"]["Crude Oil"]; seq.append((h, d, round(c["actual"] + _rng("tt", d).gauss(0, 1.4), 1)))
    for k in (2, 1):
        h, d, est = seq[k]; prev = seq[k - 1][2]; c = h["items"]["Crude Oil"]; sur, chg = est - c["forecast"], est - prev
        z = (0.7 * sur + 0.3 * chg) / 2.6; lv = level(z)
        out.append(dict(week=h["date"], published=str(d - dt.timedelta(days=1)), estimate=est, eia_forecast=c["forecast"], vs_forecast=round(sur, 1), eia_actual=c["actual"], previous_estimate=prev, vs_previous=round(chg, 1),
                        read="Tanker data points to a bigger draw than expected" if est < c["forecast"] - .7 else "Tanker data points to a bigger build than expected" if est > c["forecast"] + .7 else "Tanker data roughly in line with forecast",
                        signal=dict(level=lv, z=round(z, 2), text=f"Estimate {est:+.1f}M vs forecast {c['forecast']:+.1f}M ({sur:+.1f}M) and vs previous reading {prev:+.1f}M ({chg:+.1f}M)")))
```

## `app/agents.py`  (1 change block(s))

### `app/agents.py` block 1
Find the line starting: `sk = "custom:" + c["id"]; st = brain.status.get(sk, dict(ok=None, msg="not run yet", last="")); act = brain.ac`
Remove the 2 line(s) after it, starting: `out.append(dict(key=sk, name=c["name"] + " (custom)", tier=c.get("tier", 3), ok=st.get("ok`
Put these 4 line(s) there:
```
        out.append(dict(key=sk, name=c["name"] + " (custom)", tier=c.get("tier", 3), ok=st.get("ok") if c.get("enabled") else None, last=st.get("last", ""), msg=st.get("msg", "") if c.get("enabled") else "Disabled", latest=act[0]["msg"] if act else "",
                        goal=c.get("goal", ""), tasks=c.get("tasks", []), runs=len(act), enabled=bool(c.get("enabled", True))))
        act = brain.activity[d["sk"]]; c = brain.kit.get(k) or {}
        out.append(dict(key=k, name=d["name"], tier=d["tier"], ok=st.get("ok"), last=st.get("last", ""), msg=st.get("msg", ""), latest=act[0]["msg"] if act else "", goal=c.get("goal", d["purpose"]), tasks=c.get("tasks", []), runs=len(act), enabled=bool(c.get("enabled", True))))
```

## `frontend/index.html`  (17 change block(s))

### `frontend/index.html` block 1
Find the line starting: `.mdb h2{font-size:18px;margin:14px 0 6px}.mdb h3{font-size:15px;margin:12px 0 4px}.mdb p,.mdb li{color:var(--t`
Remove nothing.
Put these 10 line(s) there:
```
.slidetab{position:absolute;top:8px;right:-13px;width:22px;height:46px;border-radius:9px;border:0;background:var(--text);color:var(--bg);font-size:18px;line-height:1;cursor:pointer;z-index:6;box-shadow:0 2px 8px rgba(0,0,0,.4)}
.slidetab.slim{right:2px}
#cws:fullscreen{background:var(--bg);padding:12px;overflow:auto}
.agrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
@media (max-width:900px){.agrid{grid-template-columns:1fr}}
.abx{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px;min-width:0}
.abx1{grid-column:1/-1;border-color:var(--acc)}
.abxh{display:flex;gap:8px;align-items:center;margin-bottom:6px}
.abxn{background:var(--raise);border-radius:8px;padding:6px 9px;font-size:13px}
.abxt{margin:6px 0 0;padding-left:18px;font-size:12.5px;color:var(--mute)}
```

### `frontend/index.html` block 2
Find the line starting: `const SER_TYPES = [["line", "Line"], ["area", "Area"], ["bars", "Bars"], ["step", "Step"]];`
Remove the 2 line(s) after it, starting: `const IND = [["Overlays", [["sma20", "SMA 20"], ["sma50", "SMA 50"], ["sma200", "SMA 200"]`
Put these 106 line(s) there:
```
const IND = [["Overlays", [["sma20", "SMA 20"], ["sma50", "SMA 50"], ["sma200", "SMA 200"], ["ema9", "EMA 9"], ["ema21", "EMA 21"], ["boll", "Bollinger Bands (20, 2)"], ["vwap", "VWAP"], ["st", "Supertrend (10, 3)"]]], ["Panes", [["vol", "Volume"], ["rsi", "RSI (14)"], ["macd", "MACD (12, 26, 9)"]]], ["Levels", [["pdl", "Previous day high / low / close"], ["pivot", "Pivot points (type below)"]]]];
// ---------- drawing tools (TradingView-style set) ----------
const TN = { // id: [name, anchors (0 = freehand, -1 = click until double-click / Enter)]
  trend: ["Trend line", 2], ray: ["Ray", 2], info: ["Info line", 2], extended: ["Extended line", 2], trendangle: ["Trend angle", 2], hline: ["Horizontal line", 1], hray: ["Horizontal ray", 1], vline: ["Vertical line", 1], cross: ["Cross line", 1], channel: ["Parallel channel", 3], regression: ["Regression trend", 2],
  pitchfork: ["Pitchfork (Andrews)", 3], schiff: ["Schiff pitchfork", 3],
  fib: ["Fib retracement", 2], fibext: ["Trend-based fib extension", 3], fibtz: ["Fib time zones", 2], fibfan: ["Fib speed resistance fan", 2], fibcirc: ["Fib circles", 2], gannfan: ["Gann fan", 2], gannbox: ["Gann box", 2], cycles: ["Cyclic lines", 2],
  abcd: ["ABCD pattern", 4], xabcd: ["XABCD pattern", 5], triangle: ["Triangle pattern", 4], threedrives: ["Three drives pattern", 7], headshoulders: ["Head and shoulders", 7], elliott: ["Elliott impulse wave (0-5)", 6], elliottc: ["Elliott correction (0-A-B-C)", 4],
  longpos: ["Long position (entry, target, stop)", 3], shortpos: ["Short position (entry, target, stop)", 3], forecast: ["Forecast", 2], barspattern: ["Bars pattern (copy and project)", 3], avwap: ["Anchored VWAP", 1], volprofile: ["Fixed range volume profile", 2], daterange: ["Date range", 2], pricerange: ["Price range", 2], measure: ["Date and price range", 2],
  brush: ["Brush", 0], highlighter: ["Highlighter", 0], rect: ["Rectangle", 2], circle: ["Circle", 2], ellipse: ["Ellipse", 2], triangleshape: ["Triangle", 3], curve: ["Curve", 3], polyline: ["Polyline / path", -1], arrow: ["Arrow", 2],
  text: ["Text", 1], note: ["Note", 1], callout: ["Callout", 2], pricelabel: ["Price label", 1], flag: ["Flag mark", 1], arrowup: ["Arrow mark up", 1], arrowdown: ["Arrow mark down", 1],
};
const TG = [["Lines", ["trend", "ray", "info", "extended", "trendangle", "hline", "hray", "vline", "cross", "channel", "regression"]], ["Pitchforks", ["pitchfork", "schiff"]], ["Fibonacci and Gann", ["fib", "fibext", "fibtz", "fibfan", "fibcirc", "gannfan", "gannbox", "cycles"]],
  ["Patterns and Elliott", ["abcd", "xabcd", "triangle", "threedrives", "headshoulders", "elliott", "elliottc"]], ["Projection, volume and measure", ["longpos", "shortpos", "forecast", "barspattern", "avwap", "volprofile", "daterange", "pricerange", "measure"]],
  ["Brushes and shapes", ["brush", "highlighter", "rect", "circle", "ellipse", "triangleshape", "curve", "polyline", "arrow"]], ["Annotations", ["text", "note", "callout", "pricelabel", "flag", "arrowup", "arrowdown"]]];
const TEXT_TOOLS = ["text", "note", "callout"];
function toolPalette() { return `<div class="pop dpal" style="left:0;right:auto;width:min(560px,92vw);max-height:60vh;overflow:auto"><div class="dtools"><button data-t="cursor" class="on" title="Cursor: drag chart to pan, click a drawing handle to select and move">Cursor (pan / select)</button></div>${TG.map(g => `<h4>${g[0]}</h4><div class="dtools" style="display:flex;flex-wrap:wrap;gap:4px">${g[1].map(id => `<button data-t="${id}" class="sm" title="${TN[id][0]}">${TN[id][0]}</button>`).join("")}</div>`).join("")}
  <h4>Options</h4><label><input type="checkbox" class="dmag"> Magnet (snap to open / high / low / close)</label><label><input type="checkbox" class="dstay"> Stay in drawing mode</label><label><input type="checkbox" class="dhide"> Hide all drawings</label>
  <div style="display:flex;gap:8px;align-items:center;margin-top:4px">Colour <input type="color" class="dcol" value="#f0a030" style="padding:0;width:34px;height:24px"> Width <select class="dwid"><option>1</option><option selected>2</option><option>3</option><option>4</option></select><button class="sm drm" title="Delete the selected drawing (or press Delete)">Delete selected</button></div></div>`; }

function pivotCalc(type, H, Lo, C, O) {
  const R = H - Lo, P0 = (H + Lo + C) / 3; let o = {};
  if (type === "Fibonacci") { const P = P0; o = { P, R1: P + .382 * R, R2: P + .618 * R, R3: P + R, S1: P - .382 * R, S2: P - .618 * R, S3: P - R }; }
  else if (type === "Woodie") { const P = (H + Lo + 2 * C) / 4; o = { P, R1: 2 * P - Lo, R2: P + R, R3: H + 2 * (P - Lo), S1: 2 * P - H, S2: P - R, S3: Lo - 2 * (H - P) }; }
  else if (type === "Classic") { const P = P0; o = { P, R1: 2 * P - Lo, R2: P + R, R3: P + 2 * R, S1: 2 * P - H, S2: P - R, S3: P - 2 * R }; }
  else if (type === "Camarilla") { const P = P0; o = { P, R1: C + R * 1.1 / 12, R2: C + R * 1.1 / 6, R3: C + R * 1.1 / 4, R4: C + R * 1.1 / 2, S1: C - R * 1.1 / 12, S2: C - R * 1.1 / 6, S3: C - R * 1.1 / 4, S4: C - R * 1.1 / 2 }; }
  else if (type === "DeMark") { const X = C < O ? H + 2 * Lo + C : C > O ? 2 * H + Lo + C : H + Lo + 2 * C; o = { P: X / 4, R1: X / 2 - Lo, S1: X / 2 - H }; }
  else { const P = P0; o = { P, R1: 2 * P - Lo, R2: P + R, R3: H + 2 * (P - Lo), S1: 2 * P - H, S2: P - R, S3: Lo - 2 * (H - P) }; }  // Standard (Traditional)
  return o;
}
function pivotSegs(p, type, period) {
  const key = x => period === "Weekly" ? (() => { const d = new Date(x.t.slice(0, 10) + "T00:00:00"), k = new Date(d); k.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return k.toISOString().slice(0, 10); })() : x.t.slice(0, 10);
  const groups = []; p.forEach((x, i) => { const k = key(x), g = groups[groups.length - 1]; if (g && g.k === k) { g.i1 = i; g.h = Math.max(g.h, x.h); g.l = Math.min(g.l, x.l); g.c = x.c; } else groups.push({ k, i0: i, i1: i, o: x.o, h: x.h, l: x.l, c: x.c }); });
  return groups.slice(1).map((g, j) => { const pr = groups[j]; return { i0: g.i0, i1: g.i1, levels: pivotCalc(type, pr.h, pr.l, pr.c, pr.o) }; });
}
const PV_COL = k => k === "P" ? "#e9c46a" : k[0] === "R" ? "#e5565b" : "#34b27b";

// each tool draws itself: c = drawing context, P = anchors in pixels, d = drawing
function drawTool(c, d, P) {
  const { g, L, T, W, R, mainH, X, Y, lo, hi } = c, k = d.k, a = P[0], b = P[1], p2 = P[2], right = W - R, bot = T + mainH;
  const ln = (x1, y1, x2, y2) => { g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke(); }, tx = (s, x, y, col) => { g.fillStyle = col || g.strokeStyle; g.fillText(s, x, y); };
  const dir = (p, q, f) => { const dx = q.x - p.x, dy = q.y - p.y, m = Math.hypot(dx, dy) || 1; return { x: p.x + dx / m * f, y: p.y + dy / m * f }; }, dot = (p) => { g.beginPath(); g.arc(p.x, p.y, 3, 0, 7); g.fill(); };
  const pc = (y) => lo + (T + mainH - y) / mainH * (hi - lo), nfp = v => nf(v, Math.abs(hi) < 100 ? 2 : 1), idx = q => c.idxOf(q.t);
  const poly = (labels, dashed) => { g.beginPath(); P.forEach((q, i) => i ? g.lineTo(q.x, q.y) : g.moveTo(q.x, q.y)); g.stroke(); P.forEach((q, i) => { dot(q); if (labels && labels[i]) tx(labels[i], q.x + 5, q.y - 6); }); if (dashed) { g.setLineDash([4, 4]); g.globalAlpha = .6; dashed.forEach(([i, j]) => P[i] && P[j] && ln(P[i].x, P[i].y, P[j].x, P[j].y)); g.setLineDash([]); g.globalAlpha = 1; } };
  const lvlLines = (levels, from, to, f) => levels.forEach((l, i) => { const y = f(l); g.strokeStyle = PIE_COL[i % 8]; g.lineWidth = 1; ln(from, y, to, y); tx(`${l} (${nfp(pc(y))})`, from + 4, y - 3, PIE_COL[i % 8]); });
  const arrow = (p, q) => { ln(p.x, p.y, q.x, q.y); const an = Math.atan2(q.y - p.y, q.x - p.x); g.beginPath(); g.moveTo(q.x, q.y); g.lineTo(q.x - 9 * Math.cos(an - .4), q.y - 9 * Math.sin(an - .4)); g.lineTo(q.x - 9 * Math.cos(an + .4), q.y - 9 * Math.sin(an + .4)); g.closePath(); g.fill(); };
  const priceOf = q => q.p, pct = (x, y) => (y / x - 1) * 100;
  switch (k) {
    case "trend": ln(a.x, a.y, b.x, b.y); dot(a); dot(b); break;
    case "ray": { const e = dir(a, b, 4000); ln(a.x, a.y, e.x, e.y); dot(a); break; }
    case "extended": { const e = dir(a, b, 4000), s = dir(b, a, 4000); ln(s.x, s.y, e.x, e.y); dot(a); dot(b); break; }
    case "info": { ln(a.x, a.y, b.x, b.y); dot(a); dot(b); const dp = d.pts[1].p - d.pts[0].p; tx(`${dp >= 0 ? "+" : ""}${nf(dp)} (${nf(pct(d.pts[0].p, d.pts[1].p))}%) · ${Math.abs(idx(d.pts[1]) - idx(d.pts[0]))} bars · ${nf(Math.atan2(a.y - b.y, Math.abs(b.x - a.x) || 1) * 180 / Math.PI, 1)} deg`, (a.x + b.x) / 2 + 6, (a.y + b.y) / 2 - 6); break; }
    case "trendangle": { ln(a.x, a.y, b.x, b.y); g.setLineDash([4, 4]); ln(a.x, a.y, Math.max(a.x, b.x), a.y); g.setLineDash([]); dot(a); dot(b); tx(nf(Math.atan2(a.y - b.y, Math.abs(b.x - a.x) || 1) * 180 / Math.PI, 1) + " deg", a.x + 8, a.y - 6); break; }
    case "hline": ln(L, a.y, right, a.y); tx(nfp(d.pts[0].p), L + 6, a.y - 4); break;
    case "hray": ln(a.x, a.y, right, a.y); dot(a); tx(nfp(d.pts[0].p), a.x + 6, a.y - 4); break;
    case "vline": ln(a.x, T, a.x, bot); tx(fmtT(d.pts[0].t, true), a.x + 4, T + 12); break;
    case "cross": ln(L, a.y, right, a.y); ln(a.x, T, a.x, bot); dot(a); break;
    case "channel": { ln(a.x, a.y, b.x, b.y); const yl = a.y + (b.y - a.y) * (p2.x - a.x) / ((b.x - a.x) || 1), off = p2.y - yl; ln(a.x, a.y + off, b.x, b.y + off); g.setLineDash([4, 4]); ln(a.x, a.y + off / 2, b.x, b.y + off / 2); g.setLineDash([]); g.globalAlpha = .12; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.lineTo(b.x, b.y + off); g.lineTo(a.x, a.y + off); g.closePath(); g.fill(); g.globalAlpha = 1; dot(a); dot(b); dot(p2); break; }
    case "regression": { const i0 = idx(d.pts[0]), i1 = idx(d.pts[1]), lo_ = Math.min(i0, i1), hi_ = Math.max(i0, i1), xs = [], ys = []; for (let i = lo_; i <= hi_; i++) { xs.push(i); ys.push(c.pts[i].c); } const n = xs.length; if (n < 3) break; const mx = xs.reduce((s, v) => s + v, 0) / n, my = ys.reduce((s, v) => s + v, 0) / n; let sxy = 0, sxx = 0; xs.forEach((x, j) => { sxy += (x - mx) * (ys[j] - my); sxx += (x - mx) ** 2; }); const sl = sxy / (sxx || 1), ic_ = my - sl * mx, sd = Math.sqrt(ys.reduce((s, v, j) => s + (v - (ic_ + sl * xs[j])) ** 2, 0) / n);
      [[0, 1], [2, .9], [-2, .9]].forEach(([m, al]) => { g.globalAlpha = al; g.setLineDash(m ? [5, 4] : []); ln(X(lo_), Y(ic_ + sl * lo_ + m * sd), X(hi_), Y(ic_ + sl * hi_ + m * sd)); }); g.setLineDash([]); g.globalAlpha = 1; tx(`slope ${nf(sl, 3)}/bar · σ ${nf(sd)}`, X(lo_) + 4, Y(ic_ + sl * lo_ + 2 * sd) - 4); break; }
    case "pitchfork": case "schiff": { const A = k === "schiff" ? { x: a.x, y: (a.y + b.y) / 2 } : a, M = { x: (b.x + p2.x) / 2, y: (b.y + p2.y) / 2 }, e = dir(A, M, 4000), v = { x: M.x - A.x, y: M.y - A.y }; ln(A.x, A.y, e.x, e.y); [b, p2].forEach(q => { const f = dir(q, { x: q.x + v.x, y: q.y + v.y }, 4000); ln(q.x, q.y, f.x, f.y); }); g.setLineDash([3, 4]); ln(b.x, b.y, p2.x, p2.y); ln(a.x, a.y, b.x, b.y); g.setLineDash([]); dot(a); dot(b); dot(p2); break; }
    case "fib": { const x0 = Math.min(a.x, b.x); lvlLines([0, .236, .382, .5, .618, .786, 1], x0, right, f => a.y + (b.y - a.y) * f); g.strokeStyle = c.acc; g.setLineDash([3, 3]); ln(a.x, a.y, b.x, b.y); g.setLineDash([]); dot(a); dot(b); break; }
    case "fibext": { const dp = d.pts[1].p - d.pts[0].p; lvlLines([0, .618, 1, 1.618, 2.618, 3.618, 4.236], p2.x, right, f => Y(d.pts[2].p + dp * f)); g.strokeStyle = c.acc; g.setLineDash([3, 3]); ln(a.x, a.y, b.x, b.y); ln(b.x, b.y, p2.x, p2.y); g.setLineDash([]); dot(a); dot(b); dot(p2); break; }
    case "fibtz": { const u = Math.max(1, Math.abs(idx(d.pts[1]) - idx(d.pts[0]))), i0 = idx(d.pts[0]); [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89].forEach((n, j) => { const x = X(i0 + n * u); g.strokeStyle = PIE_COL[j % 8]; g.lineWidth = 1; ln(x, T, x, bot); tx(String(n), x + 3, T + 12, PIE_COL[j % 8]); }); break; }
    case "fibfan": { [.382, .5, .618, 1].forEach((f, j) => { const q = { x: b.x, y: a.y + (b.y - a.y) * f }, e = dir(a, q, 4000); g.strokeStyle = PIE_COL[j % 8]; g.lineWidth = 1; ln(a.x, a.y, e.x, e.y); tx(String(f), q.x + 4, q.y, PIE_COL[j % 8]); }); dot(a); dot(b); break; }
    case "fibcirc": { const r = Math.hypot(b.x - a.x, b.y - a.y); [.382, .5, .618, 1, 1.618].forEach((f, j) => { g.strokeStyle = PIE_COL[j % 8]; g.lineWidth = 1; g.beginPath(); g.arc(a.x, a.y, r * f, 0, 7); g.stroke(); tx(String(f), a.x + r * f + 3, a.y, PIE_COL[j % 8]); }); dot(a); dot(b); break; }
    case "gannfan": { const dx = b.x - a.x || 1, dy = b.y - a.y; [[8, "1x8"], [4, "1x4"], [3, "1x3"], [2, "1x2"], [1, "1x1"], [.5, "2x1"], [1 / 3, "3x1"], [.25, "4x1"], [.125, "8x1"]].forEach(([m, nm], j) => { const q = { x: b.x, y: a.y + dy * m }, e = dir(a, q, 4000); g.strokeStyle = m === 1 ? c.acc : PIE_COL[j % 8]; g.lineWidth = m === 1 ? 2 : 1; ln(a.x, a.y, e.x, e.y); tx(nm, Math.min(right - 30, b.x + 6), q.y, g.strokeStyle); }); dot(a); break; }
    case "gannbox": { const x0 = Math.min(a.x, b.x), y0 = Math.min(a.y, b.y), w = Math.abs(b.x - a.x), h = Math.abs(b.y - a.y); g.globalAlpha = .1; g.fillRect(x0, y0, w, h); g.globalAlpha = 1; g.strokeRect(x0, y0, w, h); [.25, .382, .5, .618, .75].forEach((f, j) => { g.strokeStyle = PIE_COL[j % 8]; g.lineWidth = 1; ln(x0, y0 + h * f, x0 + w, y0 + h * f); ln(x0 + w * f, y0, x0 + w * f, y0 + h); }); g.strokeStyle = c.acc; ln(x0, y0, x0 + w, y0 + h); ln(x0, y0 + h, x0 + w, y0); break; }
    case "cycles": { const u = Math.max(1, Math.abs(idx(d.pts[1]) - idx(d.pts[0]))), i0 = idx(d.pts[0]); for (let n = -60; n < 60; n++) { const x = X(i0 + n * u); if (x < L - 5 || x > right + 5) continue; g.globalAlpha = n === 0 ? 1 : .6; g.setLineDash([4, 4]); ln(x, T, x, bot); } g.setLineDash([]); g.globalAlpha = 1; break; }
    case "abcd": poly(["A", "B", "C", "D"], [[0, 2], [1, 3]]); break;
    case "xabcd": poly(["X", "A", "B", "C", "D"], [[0, 2], [1, 3], [2, 4], [0, 4]]); break;
    case "triangle": { poly(["", "", "", ""]); const e1 = dir(P[0], P[2], 4000), e2 = dir(P[1], P[3], 4000); g.setLineDash([4, 4]); ln(P[0].x, P[0].y, e1.x, e1.y); ln(P[1].x, P[1].y, e2.x, e2.y); g.setLineDash([]); break; }
    case "threedrives": poly(["0", "1", "2", "3", "4", "5", "6"]); break;
    case "headshoulders": { poly(["", "LS", "", "Head", "", "RS", ""]); const e = dir(P[2], P[4], 4000); g.setLineDash([5, 4]); ln(P[2].x, P[2].y, e.x, e.y); g.setLineDash([]); tx("neckline", P[4].x + 6, P[4].y + 12); break; }
    case "elliott": poly(["0", "1", "2", "3", "4", "5"]); break;
    case "elliottc": poly(["0", "A", "B", "C"]); break;
    case "longpos": case "shortpos": { const e = d.pts[0].p, tg = d.pts[1].p, st = d.pts[2].p, x1 = a.x, x2 = Math.max(a.x + 120, Math.min(right, b.x > a.x + 40 ? b.x : a.x + 160)), rew = k === "longpos" ? tg - e : e - tg, rsk = k === "longpos" ? e - st : st - e;
      g.globalAlpha = .2; g.fillStyle = c.up; g.fillRect(x1, Math.min(a.y, b.y), x2 - x1, Math.abs(b.y - a.y)); g.fillStyle = c.dn; g.fillRect(x1, Math.min(a.y, p2.y), x2 - x1, Math.abs(p2.y - a.y)); g.globalAlpha = 1;
      g.strokeStyle = c.up; ln(x1, b.y, x2, b.y); g.strokeStyle = c.dn; ln(x1, p2.y, x2, p2.y); g.strokeStyle = c.text; ln(x1, a.y, x2, a.y);
      tx(`Target ${nfp(tg)} (${rew >= 0 ? "+" : ""}${nf(rew)} / ${nf(rew / e * 100)}%)`, x1 + 6, b.y + (b.y < a.y ? -4 : 12), c.up); tx(`Stop ${nfp(st)} (${rsk >= 0 ? "-" : "+"}${nf(Math.abs(rsk))} / ${nf(Math.abs(rsk) / e * 100)}%)`, x1 + 6, p2.y + (p2.y > a.y ? 12 : -4), c.dn);
      tx(`${k === "longpos" ? "LONG" : "SHORT"} entry ${nfp(e)} · reward:risk ${rsk > 0 ? nf(rew / rsk, 2) : "-"}`, x1 + 6, a.y - 4, c.text); break; }
    case "forecast": { arrow(a, b); dot(a); tx(`${nf(pct(d.pts[0].p, d.pts[1].p))}% to ${nfp(d.pts[1].p)}`, b.x + 6, b.y - 6); break; }
    case "barspattern": { const i0 = idx(d.pts[0]), i1 = idx(d.pts[1]), ic0 = idx(d.pts[2]), sh = d.pts[2].p - c.pts[Math.min(i0, i1)].c, lo_ = Math.min(i0, i1), hi_ = Math.max(i0, i1); for (let i = lo_; i <= Math.min(hi_, lo_ + 250); i++) { const q = c.pts[i], x = X(ic0 + i - lo_); g.strokeStyle = q.c >= q.o ? c.up : c.dn; g.globalAlpha = .75; ln(x, Y(q.h + sh), x, Y(q.l + sh)); const y1 = Y(Math.max(q.o, q.c) + sh), y2 = Y(Math.min(q.o, q.c) + sh); g.fillStyle = g.strokeStyle; g.fillRect(x - c.step * .3, y1, c.step * .6, Math.max(1, y2 - y1)); } g.globalAlpha = 1; break; }
    case "avwap": { const i0 = idx(d.pts[0]); let pv = 0, vv = 0; g.beginPath(); let st = false; for (let i = i0; i < c.pts.length; i++) { const q = c.pts[i], tp = (q.h + q.l + q.c) / 3; pv += tp * (q.v || 1); vv += q.v || 1; const x = X(i), y = Y(pv / vv); st ? g.lineTo(x, y) : g.moveTo(x, y); st = true; } g.stroke(); dot(a); tx("AVWAP", a.x + 6, a.y - 6); break; }
    case "volprofile": { const i0 = Math.min(idx(d.pts[0]), idx(d.pts[1])), i1 = Math.max(idx(d.pts[0]), idx(d.pts[1])), bins = 24; let mn = Infinity, mxp = -Infinity; for (let i = i0; i <= i1; i++) { mn = Math.min(mn, c.pts[i].l); mxp = Math.max(mxp, c.pts[i].h); } const bw = (mxp - mn) / bins || 1, vol = Array(bins).fill(0); for (let i = i0; i <= i1; i++) { const q = c.pts[i], bi = Math.min(bins - 1, Math.floor(((q.h + q.l + q.c) / 3 - mn) / bw)); vol[bi] += q.v || 0; } const mv = Math.max(...vol, 1), W0 = Math.min(220, (X(i1) - X(i0)) * .9 + 40), poc = vol.indexOf(mv); g.globalAlpha = .45;
      vol.forEach((v, bi) => { const y1 = Y(mn + (bi + 1) * bw), y2 = Y(mn + bi * bw); g.fillStyle = bi === poc ? "#e9c46a" : c.acc; g.fillRect(X(i0), y1 + 1, v / mv * W0, Math.max(1, y2 - y1 - 1)); }); g.globalAlpha = 1; g.strokeStyle = "#e9c46a"; ln(X(i0), Y(mn + (poc + .5) * bw), X(i1), Y(mn + (poc + .5) * bw)); tx(`POC ${nfp(mn + (poc + .5) * bw)}`, X(i0) + 4, Y(mn + (poc + .5) * bw) - 3, "#e9c46a"); g.strokeStyle = c.acc; g.strokeRect(X(i0), Y(mxp), X(i1) - X(i0), Y(mn) - Y(mxp)); break; }
    case "daterange": { g.globalAlpha = .12; g.fillRect(Math.min(a.x, b.x), T, Math.abs(b.x - a.x), mainH); g.globalAlpha = 1; const y = (a.y + b.y) / 2; ln(a.x, y, b.x, y); ln(a.x, T, a.x, bot); ln(b.x, T, b.x, bot); tx(`${Math.abs(idx(d.pts[1]) - idx(d.pts[0]))} bars · ${d.pts[0].t.slice(5, 16).replace("T", " ")} to ${d.pts[1].t.slice(5, 16).replace("T", " ")}`, Math.min(a.x, b.x) + 4, y - 6); break; }
    case "pricerange": { g.globalAlpha = .12; g.fillRect(L, Math.min(a.y, b.y), right - L, Math.abs(b.y - a.y)); g.globalAlpha = 1; const x = (a.x + b.x) / 2; ln(x, a.y, x, b.y); ln(L, a.y, right, a.y); ln(L, b.y, right, b.y); const dp = d.pts[1].p - d.pts[0].p; tx(`${dp >= 0 ? "+" : ""}${nf(dp)} (${nf(pct(d.pts[0].p, d.pts[1].p))}%)`, x + 6, (a.y + b.y) / 2, dp >= 0 ? c.up : c.dn); break; }
    case "measure": { const dp = d.pts[1].p - d.pts[0].p, bars = Math.abs(idx(d.pts[1]) - idx(d.pts[0])); g.globalAlpha = .12; g.fillStyle = dp >= 0 ? c.up : c.dn; g.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); g.globalAlpha = 1; g.strokeStyle = dp >= 0 ? c.up : c.dn; ln(a.x, a.y, b.x, b.y); const lab = `${dp >= 0 ? "+" : ""}${nf(dp)} (${nf(pct(d.pts[0].p, d.pts[1].p))}%) · ${bars} bars`, tw = g.measureText(lab).width + 10; g.fillStyle = dp >= 0 ? c.up : c.dn; g.fillRect((a.x + b.x) / 2 - tw / 2, (a.y + b.y) / 2 - 10, tw, 18); g.fillStyle = "#fff"; g.fillText(lab, (a.x + b.x) / 2 - tw / 2 + 5, (a.y + b.y) / 2 + 3); break; }
    case "brush": case "highlighter": { if (k === "highlighter") { g.globalAlpha = .3; g.lineWidth = 12; } g.beginPath(); P.forEach((q, i) => i ? g.lineTo(q.x, q.y) : g.moveTo(q.x, q.y)); g.stroke(); g.globalAlpha = 1; break; }
    case "rect": g.globalAlpha = .13; g.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); g.globalAlpha = 1; g.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); break;
    case "circle": { const r = Math.hypot(b.x - a.x, b.y - a.y); g.beginPath(); g.arc(a.x, a.y, r, 0, 7); g.globalAlpha = .13; g.fill(); g.globalAlpha = 1; g.stroke(); dot(a); break; }
    case "ellipse": { g.beginPath(); g.ellipse((a.x + b.x) / 2, (a.y + b.y) / 2, Math.abs(b.x - a.x) / 2 || 1, Math.abs(b.y - a.y) / 2 || 1, 0, 0, 7); g.globalAlpha = .13; g.fill(); g.globalAlpha = 1; g.stroke(); break; }
    case "triangleshape": g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.lineTo(p2.x, p2.y); g.closePath(); g.globalAlpha = .13; g.fill(); g.globalAlpha = 1; g.stroke(); break;
    case "curve": g.beginPath(); g.moveTo(a.x, a.y); g.quadraticCurveTo(b.x, b.y, p2.x, p2.y); g.stroke(); dot(a); dot(p2); break;
    case "polyline": g.beginPath(); P.forEach((q, i) => i ? g.lineTo(q.x, q.y) : g.moveTo(q.x, q.y)); g.stroke(); P.forEach(dot); break;
    case "arrow": arrow(a, b); break;
    case "text": g.font = "bold 13px Segoe UI, sans-serif"; tx(d.text || "Text", a.x, a.y); g.font = "11.5px Segoe UI, sans-serif"; break;
    case "note": { const s = d.text || "Note", w = g.measureText(s).width + 14; g.globalAlpha = .9; g.fillStyle = "#f6e58d"; g.fillRect(a.x, a.y - 18, w, 22); g.globalAlpha = 1; g.fillStyle = "#222"; g.fillText(s, a.x + 7, a.y - 3); dot(a); break; }
    case "callout": { ln(a.x, a.y, b.x, b.y); dot(a); const s = d.text || "Callout", w = g.measureText(s).width + 14; g.fillStyle = c.acc; g.fillRect(b.x, b.y - 18, w, 22); g.fillStyle = "#1a1204"; g.fillText(s, b.x + 7, b.y - 3); break; }
    case "pricelabel": { const s = nfp(d.pts[0].p), w = g.measureText(s).width + 14; g.fillStyle = c.acc; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(a.x + 8, a.y - 11); g.lineTo(a.x + w + 8, a.y - 11); g.lineTo(a.x + w + 8, a.y + 11); g.lineTo(a.x + 8, a.y + 11); g.closePath(); g.fill(); g.fillStyle = "#1a1204"; g.fillText(s, a.x + 12, a.y + 4); break; }
    case "flag": ln(a.x, a.y, a.x, a.y - 24); g.beginPath(); g.moveTo(a.x, a.y - 24); g.lineTo(a.x + 16, a.y - 19); g.lineTo(a.x, a.y - 14); g.closePath(); g.fill(); break;
    case "arrowup": g.fillStyle = c.up; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(a.x - 8, a.y + 14); g.lineTo(a.x - 3, a.y + 14); g.lineTo(a.x - 3, a.y + 24); g.lineTo(a.x + 3, a.y + 24); g.lineTo(a.x + 3, a.y + 14); g.lineTo(a.x + 8, a.y + 14); g.closePath(); g.fill(); break;
    case "arrowdown": g.fillStyle = c.dn; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(a.x - 8, a.y - 14); g.lineTo(a.x - 3, a.y - 14); g.lineTo(a.x - 3, a.y - 24); g.lineTo(a.x + 3, a.y - 24); g.lineTo(a.x + 3, a.y - 14); g.lineTo(a.x + 8, a.y - 14); g.closePath(); g.fill(); break;
  }
}

```

### `frontend/index.html` block 3
Find the line starting: `host.innerHTML = `<div class="ctool"><label style="margin:0">Chart type</label><select class="ctype">${types.m`
Remove the 4 line(s) after it, starting: `${kind === "ohlc" ? `<span style="position:relative"><button class="sm cind">Indicators</b`
Put these 4 line(s) there:
```
    ${kind === "ohlc" ? `<span style="position:relative"><button class="sm cind">Indicators</button><div class="pop">${IND.map(g => `<h4>${g[0]}</h4>` + g[1].map(i => `<label><input type="checkbox" data-i="${i[0]}" ${on.has(i[0]) ? "checked" : ""}> ${i[1]}</label>`).join("")).join("")}<h4>Pivot points</h4><div style="display:flex;gap:6px"><select class="pvt">${["Standard", "Fibonacci", "Woodie", "Classic", "Camarilla", "DeMark"].map(x => `<option>${x}</option>`).join("")}</select><select class="pvp"><option>Daily</option><option>Weekly</option></select></div></div></span>
    <span style="position:relative"><button class="sm cdraw" title="All drawing tools">Drawing tools: <b class="ctoolname">Cursor</b></button>${toolPalette()}</span><button class="sm cundo" title="Remove the last drawing">Undo</button><button class="sm cclr">Clear drawings</button><button class="sm crst" title="Show the latest bars again">Reset view</button>` : ""}
  let data = [], hover = -1, ic = {}, oi = null, oiT = 0, vs = 0, vc = 0, stick = true, mouse = null, tool = "cursor", pend = null, drag = null, draws = [], G = null, inside = false, selD = -1, magnet = false, stay = false, hideDraw = false, dcol = null, dwid = 2, free = null;
      if (sym !== undefined && sym !== self.sym) { self.sym = sym; oi = null; vc = 0; stick = true; draws = loadDraws(); pend = null; }
```

### `frontend/index.html` block 4
Find the line starting: `}`
Remove the 1 line(s) after it, starting: `function setTool(t) { tool = t; pend = null; $$(".dtools button", host).forEach(b => b.cla`
Put these 6 line(s) there:
```
  function loadDraws() { try { return JSON.parse(localStorage.getItem(dkey()) || "[]").map(d => d.pts ? d : { k: d.k, pts: [d.a, d.b].filter(Boolean) }); } catch (e) { return []; } }
  function addDraw(d) {
    if (TEXT_TOOLS.includes(d.k)) { const t = window.prompt("Text", d.k === "note" ? "Note" : "Text"); if (t === null) { pend = null; return; } d.text = t; }
    d.col = dcol; d.w = dwid; draws.push(d); selD = draws.length - 1; saveDraws(); pend = null; if (!stay) setTool("cursor"); draw();
  }
  function setTool(t) { tool = t; pend = null; free = null; $$(".dtools button", host).forEach(b => b.classList.toggle("on", b.dataset.t === t)); const nm = $(".ctoolname", host); if (nm) nm.textContent = t === "cursor" ? "Cursor" : TN[t][0]; cv.style.cursor = t === "cursor" ? "default" : "crosshair"; draw(); }
```

### `frontend/index.html` block 5
Find the line starting: `$(".coi", host).onchange = e => { if (e.target.checked) loadOI(); else draw(); };`
Remove the 2 line(s) after it, starting: `$$(".dtools button", host).forEach(b => b.onclick = () => setTool(b.dataset.t));`
Put these 8 line(s) there:
```
    $$(".dtools button", host).forEach(b => b.onclick = () => { setTool(b.dataset.t); $(".dpal", host).classList.remove("on"); });
    const dp = $(".dpal", host); $(".cdraw", host).onclick = e => { e.stopPropagation(); dp.classList.toggle("on"); }; dp.onclick = e => e.stopPropagation(); document.addEventListener("click", () => dp.classList.remove("on"));
    $(".dmag", host).onchange = e => magnet = e.target.checked; $(".dstay", host).onchange = e => stay = e.target.checked; $(".dhide", host).onchange = e => { hideDraw = e.target.checked; draw(); };
    $(".dcol", host).onchange = e => { dcol = e.target.value; if (selD >= 0 && draws[selD]) { draws[selD].col = dcol; saveDraws(); draw(); } }; $(".dwid", host).onchange = e => { dwid = +e.target.value; if (selD >= 0 && draws[selD]) { draws[selD].w = dwid; saveDraws(); draw(); } };
    $(".drm", host).onclick = () => { if (selD >= 0) { draws.splice(selD, 1); selD = -1; saveDraws(); draw(); } };
    $(".pvt", host).onchange = $(".pvp", host).onchange = () => { prep(); draw(); };
    document.addEventListener("keydown", e => { if (inside && e.key === "Escape") { pend = null; setTool("cursor"); } if (inside && e.key === "Enter" && pend && TN[pend.k][1] === -1 && pend.pts.length >= 2) addDraw({ k: pend.k, pts: pend.pts });
      if (inside && (e.key === "Delete" || (e.key === "z" && (e.ctrlKey || e.metaKey)))) { if (e.key === "Delete" && selD >= 0) { draws.splice(selD, 1); selD = -1; } else draws.pop(); saveDraws(); draw(); } });
```

### `frontend/index.html` block 6
Find the line starting: `if (on.has("st")) ic.st = supertrend(p); if (on.has("rsi")) ic.rsi = rsi(c); if (on.has("macd")) ic.macd = mac`
Remove nothing.
Put these 1 line(s) there:
```
    if (on.has("pivot")) ic.pivot = pivotSegs(p, $(".pvt", host).value, $(".pvp", host).value);
```

### `frontend/index.html` block 7
Find the line starting: `const pos = e => { const r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top `
Remove the 7 line(s) after it, starting: `function pt(p) { const n = nOf(); const i = Math.max(0, Math.min(n - 1, vs + Math.floor((p`
Put these 16 line(s) there:
```
  function pt(p) { const n = nOf(); const i = Math.max(0, Math.min(n - 1, vs + Math.floor((p.x - G.L) / G.step))); let price = G.lo + (G.T + G.mainH - p.y) / G.mainH * (G.hi - G.lo);
    if (magnet) { const b = data[0].pts[i], cand = [b.o, b.h, b.l, b.c].filter(v => v != null); price = cand.reduce((m, v) => Math.abs(v - price) < Math.abs(m - price) ? v : m, cand[0]); } return { t: data[0].pts[i].t, p: price }; }
  const px = q => ({ x: G.L + G.step * (idxOf(q.t) - vs + .5), y: G.T + G.mainH - (q.p - G.lo) / (G.hi - G.lo) * G.mainH });
    if (kind !== "ohlc" || !G || !nOf()) return; const p = pos(e); view();
    if (tool !== "cursor") {
      const q = pt(p), n = TN[tool][1];
      if (n === 0) { free = { k: tool, pts: [q] }; return; }
      if (n === 1) { addDraw({ k: tool, pts: [q] }); return; }
      if (!pend) pend = { k: tool, pts: [q], cur: q }; else { pend.pts.push(q); if (n > 0 && pend.pts.length >= n) addDraw({ k: pend.k, pts: pend.pts }); }
      draw(); return;
    }
    for (let di = draws.length - 1; di >= 0; di--) for (let pi = 0; pi < draws[di].pts.length; pi++) { const a = px(draws[di].pts[pi]); if (Math.hypot(a.x - p.x, a.y - p.y) <= 9) { selD = di; drag = { di, pi }; draw(); return; } }
    selD = -1; drag = { x: p.x, vs }; cv.style.cursor = "grabbing"; draw();
    if (drag && drag.di != null) { draws[drag.di].pts[drag.pi] = pt(p); } else if (free) { if (free.pts.length < 600) free.pts.push(pt(p)); } else if (drag) { const n = nOf(); vs = Math.max(0, Math.min(n - vc, Math.round(drag.vs - (p.x - drag.x) / G.step))); stick = vs + vc >= n; }
  cv.onmouseup = () => { if (drag && drag.di != null) saveDraws(); if (free) { if (free.pts.length > 2) addDraw({ k: free.k, pts: free.pts.filter((_, i) => i % 2 === 0 || i === free.pts.length - 1) }); free = null; } drag = null; cv.style.cursor = tool === "cursor" ? "default" : "crosshair"; };
  cv.ondblclick = () => { if (pend && TN[pend.k][1] === -1 && pend.pts.length >= 2) { addDraw({ k: pend.k, pts: pend.pts }); return; } if (kind === "ohlc" && tool === "cursor") { vc = 0; stick = true; draw(); } };
```

### `frontend/index.html` block 8
Find the line starting: `if (ic.pdl) { [["PDH", ic.pdl.h, "#e9c46a"], ["PDL", ic.pdl.l, "#e9c46a"], ["PDC", ic.pdl.c, "#8ea0b5"]].forEa`
Remove nothing.
Put these 6 line(s) there:
```
    if (ohlc && ic.pivot) {
      g.save(); g.beginPath(); g.rect(L, T, pw, mainH); g.clip(); g.font = "10.5px Segoe UI, sans-serif";
      ic.pivot.forEach((sg_, si) => { if (sg_.i1 < i0 || sg_.i0 > i1) return; const xa = X(Math.max(sg_.i0, i0) - .5), xb = X(Math.min(sg_.i1, i1) + .5), lastSeg = si === ic.pivot.length - 1 || ic.pivot[si + 1].i0 > i1;
        Object.entries(sg_.levels).forEach(([nm, v]) => { if (v < lo || v > hi) return; g.strokeStyle = PV_COL(nm); g.lineWidth = nm === "P" ? 1.6 : 1.1; g.setLineDash(nm === "P" ? [] : [5, 3]); g.beginPath(); g.moveTo(xa, Y(v)); g.lineTo(xb, Y(v)); g.stroke(); if (lastSeg) { g.fillStyle = PV_COL(nm); g.fillText(`${nm} ${nf(v, Math.abs(hi) < 100 ? 2 : 1)}`, Math.max(L + 4, xb - 78), Y(v) - 3); } }); });
      g.setLineDash([]); g.restore(); g.font = "11.5px Segoe UI, sans-serif";
    }
```

### `frontend/index.html` block 9
Find the line starting: `// drawings (clipped to the main pane)`
Remove the 12 line(s) after it, starting: `if (ohlc) {`
Put these 10 line(s) there:
```
    if (ohlc && !hideDraw) {
      const all = draws.map((d, i) => ({ d, i })).concat(pend ? [{ d: { k: pend.k, pts: pend.pts.concat([pend.cur]) }, tmp: 1 }] : []).concat(free ? [{ d: { k: free.k, pts: free.pts }, tmp: 1 }] : []);
      g.save(); g.beginPath(); g.rect(L, T, pw, mainH); g.clip(); const cx = { g, L, R, T, W, H, mainH, pw, step, X, Y, lo, hi, up, dn, text, bg, acc, idxOf, pts: s0.pts };
      all.forEach(({ d, i, tmp }) => {
        try {
          const need = Math.abs(TN[d.k][1]); const P = d.pts.map(q => ({ x: X(idxOf(q.t)), y: Y(q.p) }));
          g.strokeStyle = d.col || acc; g.fillStyle = d.col || acc; g.lineWidth = d.w || 2; g.setLineDash(tmp ? [4, 4] : []);
          if (TN[d.k][1] > 0 && P.length < need) { g.beginPath(); P.forEach((q, k2) => k2 ? g.lineTo(q.x, q.y) : g.moveTo(q.x, q.y)); g.stroke(); } else drawTool(cx, d, P);
          g.setLineDash([]); if (i === selD) { g.fillStyle = "#fff"; g.strokeStyle = acc; g.lineWidth = 1.5; P.forEach(q => { g.fillRect(q.x - 4, q.y - 4, 8, 8); g.strokeRect(q.x - 4, q.y - 4, 8, 8); }); }
        } catch (e) { (window.__dtErr = window.__dtErr || []).push(d.k + ": " + e.message); }
```

### `frontend/index.html` block 10
Find the line starting: `fillLists() { const d = this.d; $("#wsel").innerHTML = `<optgroup label="My lists">${Object.keys(d.custom).map`
Remove the 2 line(s) after it, starting: `sync() { const mine = this.cur in this.d.custom; $("#wedit").style.display = mine ? "block`
Put these 2 line(s) there:
```
  sync() { const mine = this.cur in this.d.custom, hide = !!localStorage.getItem("acc-hide-symbox"); $("#wedit").style.display = mine && !hide ? "block" : "none"; $("#wtog").textContent = hide ? "Show symbol box" : "Hide symbol box"; if (mine) $("#wsyms").value = this.d.custom[this.cur].join(", "); },
    <div class="row"><button id="wnew" class="sm">New list</button><button id="wsave" class="sm">Save symbols</button><button id="wdel" class="sm">Delete</button><button id="wimpf" class="sm">Import file</button><button id="wimpa" class="sm pri">Import symbols from API</button><button id="wtog" class="sm" title="Hide or show the box where you type symbols"></button><input type="file" id="wfile" accept=".csv,.txt,.xlsx,.xlsm" style="display:none"></div>
```

### `frontend/index.html` block 11
Find the line starting: `$("#wimpa").onclick = () => this.importDlg();`
Remove nothing.
Put these 1 line(s) there:
```
    $("#wtog").onclick = () => { if (localStorage.getItem("acc-hide-symbox")) localStorage.removeItem("acc-hide-symbox"); else localStorage.setItem("acc-hide-symbox", "1"); this.sync(); };
```

### `frontend/index.html` block 12
Find the line starting: `async init(el) {`
Remove the 6 line(s) after it, starting: `const sv = JSON.parse(localStorage.getItem("acc-studio") || "{}"); this.n = sv.n || 1; thi`
Put these 12 line(s) there:
```
    const sv = JSON.parse(localStorage.getItem("acc-studio") || "{}"); this.n = sv.n || 1; this.syms = sv.syms || ["NIFTY", "BANKNIFTY", "RELIANCE", "SBIN", "CRUDEOIL:CUR", "GOLD:CUR", "USDINR:CUR", "TCS"]; this.tfs = sv.tfs || []; this.sidebar = sv.side !== false; this.slim = !!localStorage.getItem("acc-studio-slim");
    el.innerHTML = `<h2>Chart studio</h2><div class="sub">Scroll to zoom, drag to pan, crosshair like TradingView. Drawing tools: open "Drawing tools" on a chart. Click a chart to make it active; click a watchlist symbol to load it there.</div>
    <div id="cws"><div class="row" id="ctoolbar"><div><label>Screens (1 to 8 charts)</label><select id="clay">${[1, 2, 3, 4, 5, 6, 7, 8].map(k => `<option value="${k}" ${k === this.n ? "selected" : ""}>${k} chart${k > 1 ? "s" : ""}</option>`).join("")}</select></div>
    <div id="cwsin"><div id="csidewrap" style="position:relative"><div id="csidebar" class="card"><label>Watchlist</label><select id="cwl" style="width:100%"></select><div id="cwlt" style="margin-top:6px"></div></div><button id="cslide" class="slidetab" title="Slide the watchlist in or out"></button></div><div><div id="cgrid"></div><div id="cins"></div></div></div></div>`;
    $("#cwsin").style.cssText = "display:grid;gap:10px;align-items:start;transition:grid-template-columns .18s"; this.applySide();
    $("#cside").onchange = () => { this.sidebar = $("#cside").checked; this.save(); this.applySide(); };
    $("#cslide").onclick = () => { this.slim = !this.slim; if (this.slim) localStorage.setItem("acc-studio-slim", "1"); else localStorage.removeItem("acc-studio-slim"); this.applySide(); };
  },
  applySide() {
    const on = this.sidebar, slim = this.slim && on; $("#csidewrap").style.display = on ? "" : "none"; $("#csidebar").style.display = slim ? "none" : "";
    $("#cwsin").style.gridTemplateColumns = !on ? "1fr" : slim ? "26px 1fr" : "250px 1fr"; const b = $("#cslide"); b.innerHTML = slim ? "&#8250;" : "&#8249;"; b.className = "slidetab" + (slim ? " slim" : "");
    setTimeout(() => window.dispatchEvent(new Event("resize")), 220);
```

### `frontend/index.html` block 13
Find the line starting: `<div class="card" style="margin-top:14px"><div class="row"><h3 style="margin:0 12px 0 0">Actual vs forecast</h`
Remove the 1 line(s) after it, starting: `<div class="grid g2" style="margin-top:14px"><div class="card"><h3>TankerTrackers (latest `
Put these 1 line(s) there:
```
    <div class="grid g2" style="margin-top:14px"><div class="card"><h3>TankerTrackers (latest 2 results)</h3><div id="ettsig"></div><div id="ett"></div></div><div class="card"><h3>Kayrros crude storage reports</h3><div id="ekay"></div></div></div>
```

### `frontend/index.html` block 14
Find the line starting: `this.draw();`
Remove the 1 line(s) after it, starting: `$("#ett").innerHTML = table(["Week", "Published", "TankerTrackers est.", "EIA forecast", "`
Put these 2 line(s) there:
```
    const ts0 = e.tankertrackers[0].signal; $("#ettsig").innerHTML = `<div style="margin:4px 0 8px">Latest reading vs previous reading: ${lvTag(ts0.level, true)} <div class="hint">${esc(ts0.text)}</div></div>`;
    $("#ett").innerHTML = table(["Week", "Published", "TankerTrackers est.", "Previous est.", "EIA forecast", "Est. vs forecast", "Sign", "EIA actual", "Read"], e.tankertrackers.map(t => `<tr><td>${t.week}</td><td>${t.published}</td><td class="${col(t.estimate)}">${sg(t.estimate, 1)}M</td><td>${sg(t.previous_estimate, 1)}M</td><td>${sg(t.eia_forecast, 1)}M</td><td class="${col(t.vs_forecast)}">${sg(t.vs_forecast, 1)}M</td><td>${lvTag(t.signal.level)}</td><td class="${col(t.eia_actual)}">${sg(t.eia_actual, 1)}M</td><td class="wrap">${esc(t.read)}</td></tr>`), { noscroll: 1, title: "TankerTrackers" }) + `<div style="margin-top:6px"><a href="${e.tankertrackers_link}" target="_blank" rel="noopener" style="color:var(--info);font-weight:600">TankerTrackers</a> <span class="hint">(opens tankertrackers.com/report/eia)</span></div>`;
```

### `frontend/index.html` block 15
Find the line starting: `Pages.agents = { label: "AI Team", sel: "ceo", sym: "NIFTY",`
Remove the 4 line(s) after it, starting: `el.innerHTML = `<h2>AI team: one page per agent</h2><div class="sub">Pick any agent on the`
Put these 18 line(s) there:
```
  mode: "boxes",
    el.innerHTML = `<h2>AI team</h2><div class="sub">Every agent has its own box showing what it is doing right now. Boxes refresh automatically. Open an agent for its full page.</div>
    <div class="tabs" id="amode"><button data-m="boxes">Agent boxes (live tasks)</button><button data-m="detail">Detailed pages</button></div><div id="abox"></div>
    <div class="agl" id="adetwrap"><div class="card" id="adir"></div><div id="adet"></div></div>`; this.built = null; this.dir = null;
    $$("#amode button").forEach(x => x.onclick = () => { this.mode = x.dataset.m; this.built = null; this.refresh(); });
    const dir = await api("/api/agents/directory"); this.dir = dir; $$("#amode button").forEach(x => x.classList.toggle("on", x.dataset.m === this.mode));
    $("#abox").style.display = this.mode === "boxes" ? "" : "none"; $("#adetwrap").style.display = this.mode === "boxes" ? "none" : "";
    if (this.mode === "boxes") return this.drawBoxes();
    this.drawDir(); if (this.built !== this.sel) this.buildDetail(); await this.fillDetail();
  },
  drawBoxes() {
    const T = { 1: "Tier 1 - CEO Decision-Maker", 2: "Tier 2 - Department heads", 3: "Tier 3 - Specialist bots" }, ago = s => s ? s.slice(11) : "-";
    $("#abox").innerHTML = [1, 2, 3].map(t => `<h3 style="margin:16px 0 8px">${T[t]}</h3><div class="agrid">${this.dir.filter(d => d.tier === t).map(d => {
      const col = d.enabled === false ? "var(--mute)" : d.ok === true ? "var(--up)" : d.ok === false ? "var(--down)" : "var(--mute)", doing = d.enabled === false ? "Switched off" : (d.latest || (d.key === "ceo" ? "Standing by: decides when you press Analyse or when autopilot picks a candidate" : d.msg) || "Starting up...");
      return `<div class="abx ${t === 1 ? "abx1" : ""}"><div class="abxh"><span class="dot" style="background:${col}"></span><b>${esc(d.name)}</b><span class="hint" style="margin-left:auto">last run ${ago(d.last)} · ${d.runs || 0} runs</span></div>
      <div class="abxn"><span class="mute">Doing now:</span> ${esc(doing)}</div><div class="hint" style="margin:4px 0"><b>Goal:</b> ${esc(d.goal || "")}</div>
      <ul class="abxt">${(d.tasks || []).slice(0, 4).map(x => `<li>${esc(x)}</li>`).join("")}</ul><div class="row" style="margin:6px 0 0"><button class="sm abo" data-k="${esc(d.key)}">Open details</button></div></div>`; }).join("")}</div>`).join("");
    $$(".abo").forEach(x => x.onclick = () => { this.sel = x.dataset.k; this.mode = "detail"; this.built = null; this.refresh(); });
```

### `frontend/index.html` block 16
Find the line starting: `<div class="card"><h3>Event calendar (India and global)</h3><div class="row"><div><label>Severity</label><sele`
Remove the 1 line(s) after it, starting: `<div class="card" style="margin-top:14px"><h3>X sentiment monitor</h3><div class="hint" id`
Put these 1 line(s) there:
```
    <div class="card" style="margin-top:14px"><h3>X sentiment monitor</h3><div class="hint" id="xnote"></div><div id="xsum"></div><div class="row" style="margin:8px 0"><div style="flex:1;min-width:260px"><label>Analyse any post (paste text)</label><input id="xtxt" style="width:100%" placeholder="e.g. New tariffs announced on imports..."></div><button id="xan" class="sm">Analyse</button></div><div id="xres"></div><div id="xfeed"></div><div class="row" style="margin:6px 0 0"><button class="sm pri" onclick="show('xmon')">Add / remove handles (X Monitor menu)</button><span class="hint">Default monitor: @realDonaldTrump</span></div></div>
```

### `frontend/index.html` block 17
Find the line starting: ``
Remove the 1 line(s) after it, starting: `const ORDER = ["dashboard", "watch", "charts", "spread", "options", "agents", "news", "glo`
Put these 15 line(s) there:
```
// ================= X Monitor (add / remove handles) =================
Pages.xmon = { label: "X Monitor", xh: [],
  init(el) {
    el.innerHTML = `<h2>X (Twitter) monitor</h2><div class="sub">@realDonaldTrump is the default handle and stays on the list. Add, edit, switch off or remove any other handle, then press Save handles.</div>
    <div class="card"><h3>Handles being monitored</h3><div id="xset"></div><div class="row" style="margin-top:8px"><button id="xadd" class="sm">Add handle</button><button id="xsave" class="pri sm">Save handles</button></div></div>
    <div class="card" style="margin-top:14px"><h3>Sentiment and live feed</h3><div class="hint" id="xnote"></div><div id="xsum"></div><div id="xfeed"></div></div>`; this.xset();
  },
  xset: Pages.settings.xset, xdraw: Pages.settings.xdraw,
  async refresh() {
    const xs = await api("/api/x"); $("#xnote").textContent = "Source: " + xs.status.note + " · last poll " + (xs.status.last || "-");
    $("#xsum").innerHTML = `<div class="row" style="margin:0 0 6px"><b>Overall</b> ${lvTag(xs.overall.level, true)}${Object.entries(xs.assets).map(([k, v]) => `<span class="tag">${esc(k)}: ${lvTag(v.level)}</span>`).join("")}</div>`;
    $("#xfeed").innerHTML = table(["Time", "Handle", "Post", "Impact", "Equities", "Crude", "Gold", "USD", "Keywords"], xs.feed.slice(0, 20).map(p => `<tr><td>${p.time}</td><td>@${esc(p.handle)}</td><td class="wrap">${esc(p.text)}</td><td>${p.analysis.impact}</td>${p.analysis.impacts.map(i => `<td>${lvTag(i.level)}</td>`).join("")}<td class="wrap">${esc(p.analysis.tags.join(", "))}</td></tr>`), { title: "X monitor feed" });
  } };

const ORDER = ["dashboard", "watch", "charts", "spread", "options", "agents", "news", "xmon", "global", "eia", "|", "strategy", "orders", "copy", "reports", "journal", "|", "settings"];
```
