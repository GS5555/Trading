<script>
"use strict";
// ---------- helpers ----------
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const nf = (x, d = 2) => x == null || isNaN(x) ? "-" : Number(x).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
const ni = x => nf(x, 0);
const cl = v => v > 0 ? "up" : v < 0 ? "down" : "";
const sg = (v, d = 2) => (v > 0 ? "+" : "") + nf(v, d);
const inr = v => (typeof v === "string" ? v : (v < 0 ? "-" : "") + "Rs " + nf(Math.abs(v), 0));
const ICON = {
  chart: '<svg viewBox="0 0 24 24"><path d="M3 20h18M6 16l4-5 3 3 5-7"/></svg>',
  depth: '<svg viewBox="0 0 24 24"><path d="M4 6h10M4 12h16M4 18h8"/></svg>',
  buy: '<svg viewBox="0 0 24 24"><path d="M12 19V5M6 11l6-6 6 6"/></svg>', sell: '<svg viewBox="0 0 24 24"><path d="M12 5v14M6 13l6 6 6-6"/></svg>',
};
function toast(msg, err) { const d = document.createElement("div"); d.className = "toast" + (err ? " err" : ""); d.textContent = msg; $("#toastHost").appendChild(d); setTimeout(() => d.remove(), err ? 6000 : 3200); }
async function api(path, opt) {
  try {
    const o = opt ? { method: opt.method || "POST", headers: { "Content-Type": "application/json" }, body: opt.body !== undefined ? JSON.stringify(opt.body) : undefined } : {};
    const r = await fetch(path, o);
    if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
    return await r.json();
  } catch (e) { if (e.message !== "Failed to fetch") toast(e.message, true); else toast("Cannot reach the program. Is it still running?", true); throw e; }
}
const quiet = p => p.catch(() => null);
function table(heads, rows, opt = {}) {
  return `<div class="tblwrap" data-title="${esc(opt.title || "")}"><div class="dlbar"><select class="dlsel" title="Download this table" aria-label="Download table"><option value="">Download...</option><option value="xlsx">Excel (.xlsx)</option><option value="pdf">PDF</option><option value="txt">Text (.txt)</option><option value="csv">CSV</option></select></div><div class="${opt.noscroll ? "" : "scroll" + (opt.tall ? " tall" : "")}"><table class="${opt.cls || ""}"><thead><tr>${heads.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.join("") || `<tr><td colspan="${heads.length}" class="mute l">${opt.empty || "Nothing here yet."}</td></tr>`}</tbody></table></div></div>`;
}
document.addEventListener("change", async e => {
  const sel = e.target.closest(".dlsel"); if (!sel || !sel.value) return;
  const w = sel.closest(".tblwrap"), fmt = sel.value; sel.value = "";
  const heads = $$("thead th", w).map(t => t.textContent.trim()), rows = $$("tbody tr", w).map(tr => $$("td", tr).map(td => td.textContent.trim().replace(/\s+/g, " "))).filter(r => r.length === heads.length);
  const title = w.dataset.title || (w.closest(".card")?.querySelector("h3,h2")?.textContent) || "table";
  const r = await api("/api/export/table", { body: { title, headers: heads, rows, fmt } }); const a = document.createElement("a"); a.href = r.url; a.download = r.file; a.click(); toast("Downloaded " + r.file);
});
async function downloadOhlc(symbols, tf, fmt = "xlsx", days = null) {
  const r = await api("/api/export/ohlc", { body: { symbols, tf, fmt, days } }); const a = document.createElement("a"); a.href = r.url; a.download = r.file; a.click(); toast("OHLC file ready: " + r.file);
}
const sev = c => `<span class="sev" style="background:${c}"></span>`;
function modal(html) { const h = $("#modalHost"); h.innerHTML = `<div class="modal-bg"><div class="modal" role="dialog">${html}</div></div>`; $(".modal-bg", h).onclick = e => { if (e.target.classList.contains("modal-bg")) closeModal(); }; return $(".modal", h); }
function closeModal() { $("#modalHost").innerHTML = ""; }

// ---------- depth hover popup ----------
const popup = { t: null, cache: {}, over: false,
  async show(sym, el) {
    const r = el.getBoundingClientRect(), p = $("#popup"); p.style.display = "block"; p.innerHTML = '<span class="mute">Loading depth...</span>'; this.place(r);
    let d; try { d = await (await fetch("/api/depthcard/" + encodeURIComponent(sym))).json(); } catch (e) { return; }
    if (!d.quote) return; const q = d.quote, pv = d.prev, td = d.today, dp = d.depth;
    const ohlc = (t, o) => o ? `<tr><td class="l mute">${t}</td><td>${nf(o.open)}</td><td class="up">${nf(o.high)}</td><td class="down">${nf(o.low)}</td><td>${nf(o.close)}</td></tr>` : "";
    p.innerHTML = `<div style="display:flex;justify-content:space-between"><b>${esc(q.symbol)}</b><span class="${cl(q.chg)}"><b>${nf(q.ltp)}</b> ${sg(q.chg_pct)}%</span></div>
    ${dp ? `<div class="grid g2" style="gap:6px;margin:6px 0"><table><thead><tr><th>Bid</th><th>Qty</th></tr></thead><tbody>${dp.bids.map(b => `<tr><td class="up">${nf(b.price)}</td><td>${ni(b.qty)}</td></tr>`).join("")}</tbody></table><table><thead><tr><th>Ask</th><th>Qty</th></tr></thead><tbody>${dp.asks.map(b => `<tr><td class="down">${nf(b.price)}</td><td>${ni(b.qty)}</td></tr>`).join("")}</tbody></table></div>
    <div>Buyers <b class="up">${ni(dp.total_buy)}</b> · Sellers <b class="down">${ni(dp.total_sell)}</b> · ${q.imbalance_dir.toLowerCase()}-heavy ${nf(q.imbalance_pct, 0)}%</div>${dp.spoof_wall ? '<div class="warn">Large far-away order: possible fake wall</div>' : ""}` : ""}
    <table style="margin-top:6px"><thead><tr><th class="l"></th><th>Open</th><th>High</th><th>Low</th><th>Close</th></tr></thead><tbody>${ohlc("Prev day", pv)}${ohlc("Today", td ? { ...td, close: q.ltp } : null)}</tbody></table>
    <div class="hint" style="margin-top:4px">Volume ${ni(q.volume)}${pv ? " · prev day " + ni(pv.volume) : ""}${q.upper_band ? " · band " + nf(q.lower_band) + " - " + nf(q.upper_band) : ""}${q.circuit ? ' · <b class="down">' + q.circuit + " circuit</b>" : ""}</div>`;
    this.place(r);
  },
  place(r) { const p = $("#popup"); const w = 350, h = p.offsetHeight || 300; let x = r.right + 8, y = r.top - 10; if (x + w > innerWidth) x = r.left - w - 8; if (x < 4) x = 8; if (y + h > innerHeight) y = Math.max(4, innerHeight - h - 8); p.style.left = x + "px"; p.style.top = y + "px"; },
  hide() { $("#popup").style.display = "none"; },
};
document.addEventListener("mouseover", e => { const b = e.target.closest(".dpbtn"); if (b) { clearTimeout(popup.t); popup.t = setTimeout(() => popup.show(b.dataset.s, b), 120); } else if (e.target.closest("#popup")) clearTimeout(popup.t); });
document.addEventListener("mouseout", e => { const b = e.target.closest(".dpbtn"), p = e.target.closest("#popup"); if (b || p) { clearTimeout(popup.t); popup.t = setTimeout(() => popup.hide(), 350); } });
document.addEventListener("click", e => { const b = e.target.closest(".dpbtn"); if (b) popup.show(b.dataset.s, b); else if (!e.target.closest("#popup")) popup.hide(); });

// ---------- indicators ----------
function sma(a, n) { const o = []; let s = 0; for (let i = 0; i < a.length; i++) { s += a[i]; if (i >= n) s -= a[i - n]; o.push(i >= n - 1 ? s / n : null); } return o; }
function ema(a, n) { const k = 2 / (n + 1), o = []; let e = null; for (let i = 0; i < a.length; i++) { e = e === null ? a[i] : a[i] * k + e * (1 - k); o.push(i >= n - 1 ? e : null); } return o; }
function rsi(a, n = 14) { const o = Array(a.length).fill(null); let ag = 0, al = 0; for (let i = 1; i < a.length; i++) { const ch = a[i] - a[i - 1], g = Math.max(ch, 0), l = Math.max(-ch, 0); if (i <= n) { ag += g / n; al += l / n; if (i === n) o[i] = al ? 100 - 100 / (1 + ag / al) : 100; } else { ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n; o[i] = al ? 100 - 100 / (1 + ag / al) : 100; } } return o; }
function boll(a, n = 20, k = 2) { const m = sma(a, n); const sd = a.map((_, i) => { if (i < n - 1) return null; const w = a.slice(i - n + 1, i + 1), mu = m[i]; return Math.sqrt(w.reduce((s, x) => s + (x - mu) ** 2, 0) / n); }); return { mid: m, up: m.map((v, i) => v == null ? null : v + k * sd[i]), lo: m.map((v, i) => v == null ? null : v - k * sd[i]) }; }
function vwapS(p) { let pv = 0, vv = 0, d = ""; return p.map(x => { if (x.t.slice(0, 10) !== d) { d = x.t.slice(0, 10); pv = vv = 0; } const tp = (x.h + x.l + x.c) / 3; pv += tp * x.v; vv += x.v; return vv ? pv / vv : tp; }); }
function atrS(p, n) { const tr = p.map((x, i) => i ? Math.max(x.h - x.l, Math.abs(x.h - p[i - 1].c), Math.abs(x.l - p[i - 1].c)) : x.h - x.l); return ema(tr.map(v => v), 1).map((_, i) => { if (i < n - 1) return null; let s = 0; for (let j = i - n + 1; j <= i; j++) s += tr[j]; return s / n; }); }
function supertrend(p, n = 10, m = 3) { const a = atrS(p, n), up = [], dn = [], dir = []; let fu = 0, fl = 0, d = 1; p.forEach((x, i) => { if (a[i] == null) { up.push(null); dn.push(null); dir.push(1); return; } const hl = (x.h + x.l) / 2, bu = hl + m * a[i], bl = hl - m * a[i]; fu = (i && p[i - 1].c <= fu && up[i - 1] != null) ? Math.min(bu, fu) : bu; fl = (i && p[i - 1].c >= fl && dn[i - 1] != null) ? Math.max(bl, fl) : bl; if (x.c > fu) d = 1; else if (x.c < fl) d = -1; up.push(fu); dn.push(fl); dir.push(d); }); return { line: p.map((_, i) => a[i] == null ? null : (dir[i] === 1 ? dn[i] : up[i])), dir }; }
function macd(c) { const e12 = ema(c, 12), e26 = ema(c, 26), m = c.map((_, i) => e12[i] != null && e26[i] != null ? e12[i] - e26[i] : null); const vals = m.filter(v => v != null), sig = ema(vals, 9); let k = 0; const s = m.map(v => v == null ? null : sig[k++]); return { m, s, h: m.map((v, i) => v != null && s[i] != null ? v - s[i] : null) }; }
function heikin(p) { const o = []; p.forEach((x, i) => { const c = (x.o + x.h + x.l + x.c) / 4, op = i ? (o[i - 1].o + o[i - 1].c) / 2 : (x.o + x.c) / 2; o.push({ t: x.t, o: op, c, h: Math.max(x.h, op, c), l: Math.min(x.l, op, c), v: x.v }); }); return o; }
function fmtT(t, multi) { if (typeof t !== "string" || !/^\d{4}-/.test(t)) return t; return multi ? t.slice(5, 10) + " " + t.slice(11, 16) : t.slice(11, 16); }

// ---------- chart engine ----------
const OHLC_TYPES = [["candles", "Candlesticks"], ["heikin", "Heikin-Ashi"], ["hollow", "Hollow candles"], ["ohlc", "OHLC bars"], ["line", "Line"], ["area", "Area"], ["bars", "Close bars"]];
const SER_TYPES = [["line", "Line"], ["area", "Area"], ["bars", "Bars"], ["step", "Step"]];
const IND = [["Overlays", [["sma20", "SMA 20"], ["sma50", "SMA 50"], ["sma200", "SMA 200"], ["ema9", "EMA 9"], ["ema21", "EMA 21"], ["boll", "Bollinger Bands (20, 2)"], ["vwap", "VWAP"], ["st", "Supertrend (10, 3)"], ["hasm", "Heikin-Ashi Smoother (HTF line + current TF)"]]], ["Panes", [["vol", "Volume"], ["rsi", "RSI (14)"], ["macd", "MACD (12, 26, 9)"]]], ["Levels", [["pdl", "Previous day high / low / close"], ["pivot", "Pivot points (type below)"]]]];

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
// ---------- TradingView-style icon bar ----------
const IC = {
  cursor: '<path d="M12 3v18M3 12h18"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/>', g_lines: '<path d="M4 19L20 5"/><circle cx="4" cy="19" r="1.8"/><circle cx="20" cy="5" r="1.8"/>', g_pitch: '<path d="M4 12h5M9 12L20 5M9 12L20 19M9 12h11"/>',
  g_fib: '<path d="M4 5h16M4 10h16M4 15h16M4 20h16" opacity=".55"/><path d="M6 20L18 5"/>', g_pat: '<path d="M3 17L7 6l5 8 4-6 5 8"/>', g_proj: '<rect x="5" y="4" width="14" height="8" fill="currentColor" opacity=".25"/><rect x="5" y="12" width="14" height="8" opacity=".6"/><path d="M5 12h14"/>',
  g_brush: '<path d="M4 20c3-1 5-4 8-8l6-6 2 2-6 6c-3 3-6 5-10 6z"/>', g_ann: '<path d="M5 6h14M12 6v13M9 19h6"/>',
  trend: '<path d="M4 19L20 5"/><circle cx="4" cy="19" r="1.8"/><circle cx="20" cy="5" r="1.8"/>', ray: '<path d="M5 18L19 6M15 6h4v4"/><circle cx="5" cy="18" r="1.8"/>', info: '<path d="M4 19L20 5"/><path d="M9 6h9v4H9z"/>', extended: '<path d="M2 21L22 3"/><circle cx="9" cy="14" r="1.6"/><circle cx="15" cy="9" r="1.6"/>',
  trendangle: '<path d="M4 19L20 7M4 19h14M9 19a5 5 0 0 0-1-3"/>', hline: '<path d="M3 12h18"/>', hray: '<path d="M7 12h14"/><circle cx="7" cy="12" r="1.8"/>', vline: '<path d="M12 3v18"/>', cross: '<path d="M3 12h18M12 3v18"/>',
  channel: '<path d="M4 15L18 4M6 21L20 10"/>', regression: '<path d="M4 17L20 7M4 12L20 2M4 22L20 12" opacity=".8"/>', pitchfork: '<path d="M4 12h5M9 12L20 5M9 12L20 19M9 12h11"/>', schiff: '<path d="M4 10h5M9 12L20 5M9 12L20 19M9 12h11"/>',
  fib: '<path d="M4 5h16M4 10h16M4 15h16M4 20h16"/><path d="M6 20L18 5" opacity=".6"/>', fibext: '<path d="M4 20L9 8l5 6M14 14L20 4M4 5h16M4 20h16" opacity=".9"/>', fibtz: '<path d="M5 4v16M9 4v16M13 4v16M19 4v16"/>', fibfan: '<path d="M4 20L20 6M4 20L20 11M4 20L20 16"/>',
  fibcirc: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.5"/>', gannfan: '<path d="M4 20L20 4M4 20L20 9M4 20L20 14M4 20L20 19"/>', gannbox: '<rect x="4" y="4" width="16" height="16"/><path d="M4 4L20 20M4 12h16M12 4v16"/>', cycles: '<path d="M4 5v14M9 5v14M14 5v14M19 5v14" stroke-dasharray="3 2"/>',
  abcd: '<path d="M4 18L9 7l6 8 5-10"/>', xabcd: '<path d="M3 17L7 6l5 8 4-6 5 8"/>', triangle: '<path d="M4 18L10 6l10 6M4 18l16-6"/>', threedrives: '<path d="M3 18l3-5 2 3 3-6 2 4 3-7 2 4"/>', headshoulders: '<path d="M3 16l3-4 2 3 4-9 4 9 2-3 3 4"/>', elliott: '<path d="M3 18l4-8 3 4 5-10 3 6 3-3"/>', elliottc: '<path d="M4 8l5 8 4-5 6 8"/>',
  longpos: '<rect x="5" y="4" width="14" height="8" fill="currentColor" opacity=".25"/><rect x="5" y="12" width="14" height="8" opacity=".6"/><path d="M5 12h14"/>', shortpos: '<rect x="5" y="4" width="14" height="8" opacity=".6"/><rect x="5" y="12" width="14" height="8" fill="currentColor" opacity=".25"/><path d="M5 12h14"/>',
  forecast: '<path d="M4 17L14 9M12 9h4v4"/><circle cx="4" cy="17" r="1.6"/>', barspattern: '<path d="M6 8v8M10 5v10M14 9v9M18 6v9"/>', avwap: '<path d="M4 17c4-8 8 2 16-9"/><circle cx="4" cy="17" r="1.6"/>', volprofile: '<path d="M4 5h10M4 9h14M4 13h8M4 17h12"/>',
  daterange: '<path d="M4 12h16M4 8v8M20 8v8M7 9l-3 3 3 3M17 9l3 3-3 3"/>', pricerange: '<path d="M12 4v16M8 4h8M8 20h8M9 7l3-3 3 3M9 17l3 3 3-3"/>', measure: '<rect x="3" y="9" width="18" height="6" rx="1" transform="rotate(-35 12 12)"/><path d="M8 13l1.5-1.5M11 11l1.5-1.5M14 9l1.5-1.5"/>',
  brush: '<path d="M4 20c3-1 5-4 8-8l6-6 2 2-6 6c-3 3-6 5-10 6z"/>', highlighter: '<path d="M5 19l4-1 9-9-3-3-9 9zM15 6l3 3"/>', rect: '<rect x="4" y="6" width="16" height="12"/>', circle: '<circle cx="12" cy="12" r="8"/>', ellipse: '<ellipse cx="12" cy="12" rx="9" ry="6"/>',
  triangleshape: '<path d="M12 4L21 19H3z"/>', curve: '<path d="M4 18Q12 0 20 18"/>', polyline: '<path d="M4 17L9 7l5 7 6-9"/>', arrow: '<path d="M5 19L19 5M12 5h7v7"/>',
  text: '<path d="M5 6h14M12 6v13M9 19h6"/>', note: '<path d="M5 5h14v10H11l-4 4v-4H5z"/>', callout: '<path d="M6 6h12v8H12l-4 4v-4H6z"/>', pricelabel: '<path d="M3 12l5-5h13v10H8z"/>', flag: '<path d="M6 21V4M6 5h12l-3 4 3 4H6"/>', arrowup: '<path d="M12 20V5M6 11l6-6 6 6"/>', arrowdown: '<path d="M12 4v15M6 13l6 6 6-6"/>',
  magnet: '<path d="M6 4v8a6 6 0 0 0 12 0V4h-4v8a2 2 0 0 1-4 0V4z"/>', stay: '<path d="M4 20l1-4 11-11 3 3-11 11zM14 7l3 3"/>', lock: '<rect x="6" y="11" width="12" height="9" rx="1"/><path d="M9 11V8a3 3 0 0 1 6 0v3"/>', eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  trash: '<path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/>', undo: '<path d="M9 7L4 12l5 5M4 12h11a5 5 0 0 1 0 8"/>', style: '<circle cx="12" cy="12" r="8"/><circle cx="9" cy="10" r="1" fill="currentColor"/><circle cx="14" cy="9" r="1" fill="currentColor"/><circle cx="15" cy="14" r="1" fill="currentColor"/>', reset: '<circle cx="10" cy="10" r="6"/><path d="M15 15l6 6M10 7v6M7 10h6"/>', eraser: '<path d="M4 16l8-9 8 7-5 5H8zM9 21h11"/>',
};
const ico = id => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${IC[id] || IC.trend}</svg>`;
const GROUP_ICON = ["g_lines", "g_pitch", "g_fib", "g_pat", "g_proj", "g_brush", "g_ann"];
function toolBar() {
  const grp = TG.map((g, k) => `<button class="dbi dgrp" data-g="${k}" title="${g[0]}">${ico(GROUP_ICON[k])}</button><div class="dfly" data-g="${k}">${g[1].map(id => `<button class="dbi" data-t="${id}" title="${TN[id][0]}">${ico(id)}</button>`).join("")}</div>`).join("");
  return `<div class="dbar dtools"><button class="dbi on" data-t="cursor" title="Cursor: drag to pan, click a drawing handle to select and move">${ico("cursor")}</button>${grp}<button class="dbi" data-t="measure" title="Measure (price, % and bars)">${ico("measure")}</button><div class="dsep"></div>
  <button class="dbi dmag" title="Magnet: snap to open / high / low / close">${ico("magnet")}</button><button class="dbi dstay" title="Stay in drawing mode">${ico("stay")}</button><button class="dbi dlock" title="Lock all drawings">${ico("lock")}</button><button class="dbi dhide" title="Hide all drawings">${ico("eye")}</button>
  <button class="dbi dsty" title="Colour and line width">${ico("style")}</button><div class="dfly dstyfly" style="padding:8px"><input type="color" class="dcol" value="#f0a030" style="padding:0;width:34px;height:24px"> <select class="dwid"><option>1</option><option selected>2</option><option>3</option><option>4</option></select></div>
  <div class="dsep"></div><button class="dbi cundo" title="Undo last drawing">${ico("undo")}</button><button class="dbi drm" title="Delete selected drawing (Delete key)">${ico("eraser")}</button><button class="dbi cclr" title="Remove all drawings">${ico("trash")}</button><button class="dbi crst" title="Reset zoom / show latest bars">${ico("reset")}</button></div>`;
}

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

const PIE_COL = ["#f0a030", "#5aa9e6", "#34b27b", "#e5565b", "#c77dff", "#2dd4bf", "#f472b6", "#e9c46a"];
function ChartBox(host, o = {}) {
  const kind = o.kind || "ohlc", types = o.types || (kind === "ohlc" ? OHLC_TYPES : SER_TYPES);
  host.classList.add("chartbox"); host.style.position = "relative";
  const on = new Set(o.ind || (kind === "ohlc" ? ["vol"] : []));
  host.innerHTML = `<div class="ctool"><label style="margin:0">Chart type</label><select class="ctype">${types.map(t => `<option value="${t[0]}">${t[1]}</option>`).join("")}</select>
    ${kind === "ohlc" ? `<span style="position:relative"><button class="sm cind">Indicators</button><div class="pop">${IND.map(g => `<h4>${g[0]}</h4>` + g[1].map(i => `<label><input type="checkbox" data-i="${i[0]}" ${on.has(i[0]) ? "checked" : ""}> ${i[1]}</label>`).join("")).join("")}<h4>Pivot points</h4><div style="display:flex;gap:6px"><select class="pvt">${["Standard", "Fibonacci", "Woodie", "Classic", "Camarilla", "DeMark"].map(x => `<option>${x}</option>`).join("")}</select><select class="pvp"><option>Daily</option><option>Weekly</option></select></div></div></span>
    <label style="margin:0;color:var(--text)"><input type="checkbox" class="coi"> OI support / resistance</label>
    <button class="xs cdbt" title="Hide or show the drawing tool bar"></button>` : ""}
    <span class="hint ctitle">${esc(o.title || "")}</span></div><div class="cbody" style="display:flex;gap:4px">${kind === "ohlc" ? toolBar() : ""}<div class="cmain" style="position:relative;flex:1;min-width:0"><canvas></canvas><div class="tip"></div></div></div>`;
  const cv = $("canvas", host), tip = $(".tip", host), sel = $(".ctype", host), pop = $(".pop", host);
  sel.value = o.type || types[0][0]; cv.style.height = (o.height || 320) + "px";
  let data = [], hover = -1, ic = {}, oi = null, oiT = 0, vs = 0, vc = 0, stick = true, mouse = null, tool = "cursor", pend = null, drag = null, draws = [], G = null, inside = false, selD = -1, magnet = false, stay = false, hideDraw = false, dcol = null, dwid = 2, free = null, lockDraw = false, study = null, levels = [], onLevel = null;
  const nOf = () => data[0] ? data[0].pts.length : 0, dkey = () => "acc-draw-" + (self.sym || "");
  const self = { sym: null, set(series, title, sym) {
      data = series; if (title !== undefined) $(".ctitle", host).textContent = title;
      if (sym !== undefined && sym !== self.sym) { self.sym = sym; oi = null; vc = 0; stick = true; draws = loadDraws(); pend = null; }
      prep(); draw(); if (kind === "ohlc" && $(".coi", host)?.checked) loadOI(); },
    redraw() { draw(); }, getType() { return sel.value; }, setType(t) { sel.value = t; draw(); }, setHeight(h) { cv.style.height = h + "px"; draw(); }, setStudy(s_) { study = s_; prep(); draw(); }, setLevels(l, cb) { if (drag && drag.lv != null) return; levels = l || []; onLevel = cb; draw(); },
    focus(a, b2) { const n = nOf(); if (!n) return; const c = Math.max(30, b2 - a + 40); vc = Math.min(n, c); vs = Math.max(0, Math.min(n - vc, a - 20)); stick = false; draw(); } };
  async function loadOI() {
    const sym = self.sym; if (!sym || /\s[-+*\/]\s/.test(sym)) { oi = { err: "OI levels are not available for spreads." }; return draw(); }
    if (oi && oi.sym === sym && Date.now() - oiT < 15000) return;
    try { const r = await fetch("/api/oiprofile/" + encodeURIComponent(sym)); const j = await r.json(); oi = r.ok ? { ...j, sym } : { err: j.detail || "No option chain for this symbol.", sym }; } catch (e) { oi = null; } oiT = Date.now(); draw();
  }
  function loadDraws() { try { return JSON.parse(localStorage.getItem(dkey()) || "[]").map(d => d.pts ? d : { k: d.k, pts: [d.a, d.b].filter(Boolean) }); } catch (e) { return []; } }
  function addDraw(d) {
    if (TEXT_TOOLS.includes(d.k)) { const t = window.prompt("Text", d.k === "note" ? "Note" : "Text"); if (t === null) { pend = null; return; } d.text = t; }
    d.col = dcol; d.w = dwid; draws.push(d); selD = draws.length - 1; saveDraws(); pend = null; if (!stay) setTool("cursor"); draw();
  }
  function saveDraws() { try { localStorage.setItem(dkey(), JSON.stringify(draws)); } catch (e) {} }
  function setTool(t) { tool = t; pend = null; free = null; $$("button[data-t]", host).forEach(b => b.classList.toggle("on", b.dataset.t === t)); const nm = $(".ctoolname", host); if (nm) nm.textContent = t === "cursor" ? "Cursor" : TN[t][0]; cv.style.cursor = t === "cursor" ? "default" : "crosshair"; draw(); }
  sel.onchange = draw;
  if (kind === "ohlc") {
    $(".cind", host).onclick = e => { e.stopPropagation(); pop.classList.toggle("on"); }; pop.onclick = e => e.stopPropagation(); document.addEventListener("click", () => pop.classList.remove("on"));
    $$("input[data-i]", host).forEach(i => i.onchange = () => { i.checked ? on.add(i.dataset.i) : on.delete(i.dataset.i); prep(); draw(); if (o.onInd) o.onInd(i.dataset.i, i.checked); });
    $(".coi", host).onchange = e => { if (e.target.checked) loadOI(); else draw(); };
    $$("button[data-t]", host).forEach(b => b.onclick = () => { setTool(b.dataset.t); $$(".dfly", host).forEach(f => f.classList.remove("on")); });
    $$(".dgrp, .dsty", host).forEach(b => b.onclick = e => { e.stopPropagation(); const f = b.classList.contains("dsty") ? $(".dstyfly", host) : $(`.dfly[data-g="${b.dataset.g}"]`, host), was = f.classList.contains("on"); $$(".dfly", host).forEach(x => x.classList.remove("on")); if (!was) { f.style.top = b.offsetTop + "px"; f.classList.add("on"); } });
    $$(".dfly", host).forEach(f => f.onclick = e => e.stopPropagation()); document.addEventListener("click", () => $$(".dfly", host).forEach(f => f.classList.remove("on")));
    const tg = (sel_, fn) => $(sel_, host).onclick = e => { e.currentTarget.classList.toggle("on"); fn(e.currentTarget.classList.contains("on")); };
    tg(".dmag", v => magnet = v); tg(".dstay", v => stay = v); tg(".dlock", v => { lockDraw = v; if (v) selD = -1; draw(); }); tg(".dhide", v => { hideDraw = v; draw(); });
    $(".dcol", host).onchange = e => { dcol = e.target.value; if (selD >= 0 && draws[selD]) { draws[selD].col = dcol; saveDraws(); draw(); } }; $(".dwid", host).onchange = e => { dwid = +e.target.value; if (selD >= 0 && draws[selD]) { draws[selD].w = dwid; saveDraws(); draw(); } };
    $(".drm", host).onclick = () => { if (selD >= 0 && !lockDraw) { draws.splice(selD, 1); selD = -1; saveDraws(); draw(); } };
    const cb = $(".cdbt", host), bar = $(".dbar", host), sync = () => { const h = !!localStorage.getItem("acc-dbar-hide"); bar.style.display = h ? "none" : ""; cb.textContent = h ? "Show tools" : "Hide tools"; setTimeout(draw, 20); }; cb.onclick = () => { if (localStorage.getItem("acc-dbar-hide")) localStorage.removeItem("acc-dbar-hide"); else localStorage.setItem("acc-dbar-hide", "1"); sync(); }; sync();
    $(".pvt", host).onchange = $(".pvp", host).onchange = () => { prep(); draw(); };
    $(".cundo", host).onclick = () => { draws.pop(); saveDraws(); draw(); }; $(".cclr", host).onclick = () => { draws = []; pend = null; saveDraws(); draw(); };
    $(".crst", host).onclick = () => { vc = 0; stick = true; draw(); };
    host.addEventListener("mouseenter", () => inside = true); host.addEventListener("mouseleave", () => inside = false);
    document.addEventListener("keydown", e => { if (inside && e.key === "Escape") { pend = null; setTool("cursor"); } if (inside && e.key === "Enter" && pend && TN[pend.k][1] === -1 && pend.pts.length >= 2) addDraw({ k: pend.k, pts: pend.pts });
      if (inside && !lockDraw && (e.key === "Delete" || (e.key === "z" && (e.ctrlKey || e.metaKey)))) { if (e.key === "Delete" && selD >= 0) { draws.splice(selD, 1); selD = -1; } else draws.pop(); saveDraws(); draw(); } });
  }
  function prep() {
    ic = {}; const s0 = data[0]; if (kind !== "ohlc" || !s0) return; const p = s0.pts, c = p.map(x => x.c);
    if (on.has("sma20")) ic.sma20 = sma(c, 20); if (on.has("sma50")) ic.sma50 = sma(c, 50); if (on.has("sma200")) ic.sma200 = sma(c, 200);
    if (on.has("ema9")) ic.ema9 = ema(c, 9); if (on.has("ema21")) ic.ema21 = ema(c, 21); if (on.has("boll")) ic.boll = boll(c); if (on.has("vwap")) ic.vwap = vwapS(p);
    if (on.has("st")) ic.st = supertrend(p); if (on.has("rsi")) ic.rsi = rsi(c); if (on.has("macd")) ic.macd = macd(c);
    if (on.has("pivot")) ic.pivot = pivotSegs(p, $(".pvt", host).value, $(".pvp", host).value);
    if (on.has("pdl")) { const days = [...new Set(p.map(x => x.t.slice(0, 10)))], pd = days[days.length - 2]; if (pd) { const q = p.filter(x => x.t.slice(0, 10) === pd); ic.pdl = { h: Math.max(...q.map(x => x.h)), l: Math.min(...q.map(x => x.l)), c: q[q.length - 1].c }; } }
  }
  function view() {
    const n = nOf(); if (kind !== "ohlc") return [0, n]; let c = vc || Math.min(n, 140); c = Math.max(Math.min(12, n), Math.min(n, Math.round(c))); let s = stick ? n - c : vs; s = Math.max(0, Math.min(n - c, Math.round(s))); vc = c; vs = s; return [s, c];
  }
  function idxOf(t) { const p = data[0].pts; let lo = 0, hi = p.length - 1; if (t >= p[hi].t) return hi; while (lo < hi) { const m = (lo + hi) >> 1; if (p[m].t < t) lo = m + 1; else hi = m; } return lo; }
  const pos = e => { const r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  function pt(p) { const n = nOf(); const i = Math.max(0, Math.min(n - 1, vs + Math.floor((p.x - G.L) / G.step))); let price = G.lo + (G.T + G.mainH - p.y) / G.mainH * (G.hi - G.lo);
    if (magnet) { const b = data[0].pts[i], cand = [b.o, b.h, b.l, b.c].filter(v => v != null); price = cand.reduce((m, v) => Math.abs(v - price) < Math.abs(m - price) ? v : m, cand[0]); } return { t: data[0].pts[i].t, p: price }; }
  const px = q => ({ x: G.L + G.step * (idxOf(q.t) - vs + .5), y: G.T + G.mainH - (q.p - G.lo) / (G.hi - G.lo) * G.mainH });
  cv.onmousedown = e => {
    if (kind !== "ohlc" || !G || !nOf()) return; const p = pos(e); view();
    if (tool !== "cursor") {
      const q = pt(p), n = TN[tool][1];
      if (n === 0) { free = { k: tool, pts: [q] }; return; }
      if (n === 1) { addDraw({ k: tool, pts: [q] }); return; }
      if (!pend) pend = { k: tool, pts: [q], cur: q }; else { pend.pts.push(q); if (n > 0 && pend.pts.length >= n) addDraw({ k: pend.k, pts: pend.pts }); }
      draw(); return;
    }
    const yOf = v => G.T + G.mainH - (v - G.lo) / (G.hi - G.lo) * G.mainH;
    for (let li = 0; li < levels.length; li++) for (const k of ["sl", "tp"]) if (levels[li][k] != null && Math.abs(yOf(levels[li][k]) - p.y) <= 6) { drag = { lv: li, k }; cv.style.cursor = "ns-resize"; return; }
    if (!lockDraw) for (let di = draws.length - 1; di >= 0; di--) for (let pi = 0; pi < draws[di].pts.length; pi++) { const a = px(draws[di].pts[pi]); if (Math.hypot(a.x - p.x, a.y - p.y) <= 9) { selD = di; drag = { di, pi }; draw(); return; } }
    selD = -1; drag = { x: p.x, vs }; cv.style.cursor = "grabbing"; draw();
  };
  cv.onmousemove = e => {
    const p = pos(e); mouse = p; if (!G) return;
    if (drag && drag.lv != null) { levels[drag.lv][drag.k] = G.lo + (G.T + G.mainH - p.y) / G.mainH * (G.hi - G.lo); } else if (drag && drag.di != null) { draws[drag.di].pts[drag.pi] = pt(p); } else if (free) { if (free.pts.length < 600) free.pts.push(pt(p)); } else if (drag) { const n = nOf(); vs = Math.max(0, Math.min(n - vc, Math.round(drag.vs - (p.x - drag.x) / G.step))); stick = vs + vc >= n; }
    if (pend && nOf()) pend.cur = pt(p);
    const n = nOf(); if (n) hover = Math.max(0, Math.min(n - 1, kind === "ohlc" ? vs + Math.floor((p.x - G.L) / G.step) : Math.floor((p.x - G.L) / G.step))); draw(); if (!drag && tool === "cursor") showTip(e);
  };
  cv.onmouseup = () => { if (drag && drag.lv != null && onLevel) onLevel(levels[drag.lv].id, drag.k, levels[drag.lv][drag.k]); if (drag && drag.di != null) saveDraws(); if (free) { if (free.pts.length > 2) addDraw({ k: free.k, pts: free.pts.filter((_, i) => i % 2 === 0 || i === free.pts.length - 1) }); free = null; } drag = null; cv.style.cursor = tool === "cursor" ? "default" : "crosshair"; };
  cv.onmouseleave = () => { drag = null; mouse = null; hover = -1; tip.style.display = "none"; draw(); };
  cv.ondblclick = () => { if (pend && TN[pend.k][1] === -1 && pend.pts.length >= 2) { addDraw({ k: pend.k, pts: pend.pts }); return; } if (kind === "ohlc" && tool === "cursor") { vc = 0; stick = true; draw(); } };
  cv.onwheel = e => {
    if (kind !== "ohlc" || !G || !nOf()) return; e.preventDefault(); const p = pos(e), n = nOf(); view();
    const ratio = Math.max(0, Math.min(1, (p.x - G.L) / G.pw)), center = vs + ratio * vc, f = e.deltaY > 0 ? 1.18 : 1 / 1.18, nc = Math.max(Math.min(12, n), Math.min(n, Math.round(vc * f)));
    vs = Math.max(0, Math.min(n - nc, center - ratio * nc)); vc = nc; stick = vs + vc >= n - .5; draw();
  };
  function showTip(e) {
    const p0 = data[0] && data[0].pts[hover]; if (!p0) { tip.style.display = "none"; return; } let h = `<b>${esc(fmtT(p0.t, true))}</b><br>`;
    if (kind === "ohlc") { const q = sel.value === "heikin" ? heikin(data[0].pts)[hover] : p0; h += `${sel.value === "heikin" ? "Heikin-Ashi<br>" : ""}O ${nf(q.o)} H ${nf(q.h)}<br>L ${nf(q.l)} C ${nf(q.c)}<br>Vol ${ni(p0.v)}`; if (ic.rsi && ic.rsi[hover] != null) h += `<br>RSI ${nf(ic.rsi[hover], 1)}`; }
    else h += data.map(s => s.pts[hover] ? `<span style="color:${s.color}">&#9679;</span> ${esc(s.name || "")} ${nf(s.pts[hover].c)}` : "").join("<br>");
    tip.innerHTML = h; tip.style.display = "block"; const hb = cv.getBoundingClientRect(); tip.style.left = Math.min(e.clientX - hb.left + 16, cv.clientWidth - 170) + "px"; tip.style.top = Math.max(0, e.clientY - hb.top - 70) + "px";
  }
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function drawPie(g, W, H, mute, text) {
    const cols = o.pieColors || PIE_COL, k = data.length, cw = W / k, rr = Math.min(cw / 2 - 20, (H - 70) / 2);
    data.forEach((s, si) => {
      const pts = s.pts.slice(-8), vals = pts.map(p => Math.abs(p.c)), tot = vals.reduce((a, b) => a + b, 0) || 1, cx = cw * si + cw / 2, cy = 28 + rr + 8; let a0 = -Math.PI / 2;
      g.fillStyle = text; g.font = "bold 12px Segoe UI"; g.textAlign = "center"; g.fillText(s.name || "", cx, 16); g.textAlign = "left"; g.font = "11.5px Segoe UI, sans-serif";
      vals.forEach((v, i) => { const a1 = a0 + v / tot * Math.PI * 2; g.beginPath(); g.moveTo(cx, cy); g.arc(cx, cy, rr, a0, a1); g.closePath(); g.fillStyle = cols[i % cols.length]; g.fill(); g.strokeStyle = css("--panel"); g.stroke(); if (v / tot > .06) { const am = (a0 + a1) / 2; g.fillStyle = "#111"; g.textAlign = "center"; g.fillText(nf(pts[i].c, 1), cx + Math.cos(am) * rr * .65, cy + Math.sin(am) * rr * .65 + 4); g.textAlign = "left"; } a0 = a1; });
      pts.forEach((p, i) => { const col = i % 4, row = Math.floor(i / 4); g.fillStyle = cols[i % cols.length]; g.fillRect(cx - cw / 2 + 14 + col * (cw - 28) / 4, cy + rr + 16 + row * 16, 9, 9); g.fillStyle = mute; g.fillText(String(p.t).slice(5), cx - cw / 2 + 26 + col * (cw - 28) / 4, cy + rr + 25 + row * 16); });
    });
  }
  function draw() {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight; if (!W) return;
    cv.width = W * dpr; cv.height = H * dpr; const g = cv.getContext("2d"); g.scale(dpr, dpr);
    const up = css("--up"), dn = css("--down"), mute = css("--mute"), line = css("--line"), text = css("--text"), bg = css("--panel"), acc = css("--acc");
    g.clearRect(0, 0, W, H); g.font = "11.5px Segoe UI, sans-serif";
    const s0 = data[0]; if (!s0 || !s0.pts.length) { g.fillStyle = mute; g.fillText("No data yet", 14, 24); return; }
    const type = sel.value; if (type === "pie") { G = null; drawPie(g, W, H, mute, text); return; }
    const n = s0.pts.length, ohlc = kind === "ohlc", [vs0, vc0] = view();
    const L = 6, R = 66, T = 8, B = 22, pw = W - L - R, step = pw / vc0, X = i => L + step * (i - vs0 + .5);
    const subs = []; if (ohlc) { if (on.has("vol")) subs.push("vol"); if (on.has("rsi")) subs.push("rsi"); if (on.has("macd")) subs.push("macd"); if (study && study.panes) study.panes.slice(0, 3).forEach((_, k) => subs.push("p" + k)); }
    const subH = Math.round(H * (subs.length > 1 ? .15 : .2)), mainH = H - T - B - subH * subs.length, pts = type === "heikin" ? heikin(s0.pts) : s0.pts;
    const candle = ohlc && ["candles", "hollow", "ohlc", "heikin"].includes(type), i0 = vs0, i1 = vs0 + vc0 - 1;
    let lo = Infinity, hi = -Infinity;
    data.forEach((s, si) => { const arr = si === 0 ? pts : s.pts; for (let i = i0; i <= Math.min(i1, arr.length - 1); i++) { const p = arr[i], a = candle ? p.l : p.c, b = candle ? p.h : p.c; if (a < lo) lo = a; if (b > hi) hi = b; } });
    const ov = []; if (ohlc) { const add = (arr, col, w) => ov.push([arr, col, w || 1.3]); if (ic.sma20) add(ic.sma20, "#5aa9e6"); if (ic.sma50) add(ic.sma50, "#f0a030"); if (ic.sma200) add(ic.sma200, "#c77dff"); if (ic.ema9) add(ic.ema9, "#2dd4bf"); if (ic.ema21) add(ic.ema21, "#f472b6"); if (ic.vwap) add(ic.vwap, "#e9c46a", 1.6);
      if (ic.boll) { add(ic.boll.up, "#8ea0b5"); add(ic.boll.mid, "#8ea0b5aa"); add(ic.boll.lo, "#8ea0b5"); } }
    if (study) study.overlays.forEach(o_ => ov.push([o_.values, o_.color || "#c77dff", o_.width || 1.5]));
    ov.forEach(([a]) => { for (let i = i0; i <= i1; i++) { const v = a[i]; if (v != null && v > 0) { if (v < lo && v > lo * .97) lo = v; if (v > hi && v < hi * 1.03) hi = v; } } });
    const levels = [], span0 = hi - lo;
    if (ohlc && $(".coi", host)?.checked && oi && oi.levels) oi.levels.forEach(l => { if (l.strike >= lo - span0 * .1 && l.strike <= hi + span0 * .1) { levels.push(l); lo = Math.min(lo, l.strike); hi = Math.max(hi, l.strike); } });
    if (ic.pdl) { lo = Math.min(lo, ic.pdl.l); hi = Math.max(hi, ic.pdl.h); }
    if (type === "bars") { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    if (lo === hi) { lo -= 1; hi += 1; } const pad = (hi - lo) * .06; lo -= pad; hi += pad;
    const Y = v => T + mainH - (v - lo) / (hi - lo) * mainH; G = { L, R, T, B, pw, step, mainH, lo, hi, W, H };
    g.strokeStyle = line; g.fillStyle = mute; g.lineWidth = 1;
    for (let k = 0; k <= 5; k++) { const v = lo + (hi - lo) * k / 5, y = Y(v); g.beginPath(); g.moveTo(L, y); g.lineTo(W - R, y); g.stroke(); g.fillText(nf(v, Math.abs(hi) < 100 ? 2 : 1), W - R + 6, y + 4); }
    const multi = s0.pts[i0].t.slice(0, 10) !== s0.pts[Math.min(i1, n - 1)].t.slice(0, 10), lbl = Math.min(7, vc0);
    for (let k = 0; k < lbl; k++) { const i = i0 + Math.floor((vc0 - 1) * k / Math.max(1, lbl - 1)); if (!s0.pts[i]) continue; g.fillStyle = mute; g.fillText(fmtT(s0.pts[i].t, multi), Math.min(Math.max(X(i) - 18, 2), W - R - 60), H - 6); }
    if (candle && !(study && study.hideBase)) {
      for (let i = i0; i <= i1 && i < n; i++) { const p = pts[i], col = p.c >= p.o ? up : dn, x = X(i), w = Math.max(1, step * .68); g.strokeStyle = col; g.fillStyle = col; g.lineWidth = 1;
        g.beginPath(); g.moveTo(x, Y(p.h)); g.lineTo(x, Y(p.l)); g.stroke();
        if (type === "ohlc") { g.beginPath(); g.moveTo(x - w / 2, Y(p.o)); g.lineTo(x, Y(p.o)); g.moveTo(x, Y(p.c)); g.lineTo(x + w / 2, Y(p.c)); g.stroke(); }
        else { const y1 = Y(Math.max(p.o, p.c)), y2 = Y(Math.min(p.o, p.c)), hh = Math.max(1, y2 - y1); if (type === "hollow" && p.c >= p.o) { g.fillStyle = bg; g.fillRect(x - w / 2, y1, w, hh); g.strokeRect(x - w / 2, y1, w, hh); } else g.fillRect(x - w / 2, y1, w, hh); } }
    } else data.forEach((s, si) => {
      const col = s.color || (si ? ["#5aa9e6", "#f0a030", "#9b8cff"][si % 3] : acc), zero = Math.max(T, Math.min(T + mainH, Y(0 > lo && 0 < hi ? 0 : lo)));
      if (type === "bars") { const bw = Math.max(1, step * .7 / data.length); for (let i = i0; i <= i1 && i < s.pts.length; i++) { const p = s.pts[i]; g.fillStyle = (data.length === 1 && o.posneg !== false) ? (p.c >= 0 ? up : dn) : col; const x = X(i) - step * .35 + bw * si; g.fillRect(x, Math.min(Y(p.c), zero), bw, Math.abs(Y(p.c) - zero) || 1); } return; }
      g.beginPath(); for (let i = i0; i <= i1 && i < s.pts.length; i++) { const x = X(i), y = Y(s.pts[i].c); if (type === "step" && i > i0) g.lineTo(x, Y(s.pts[i - 1].c)); i > i0 ? g.lineTo(x, y) : g.moveTo(x, y); } g.strokeStyle = col; g.lineWidth = 1.8; g.stroke();
      if (type === "area") { g.lineTo(X(Math.min(i1, s.pts.length - 1)), zero); g.lineTo(X(i0), zero); g.closePath(); g.fillStyle = col + "30"; g.fill(); }
      if (data.length >= 1 && lo < 0 && hi > 0) { g.strokeStyle = mute; g.setLineDash([2, 3]); g.beginPath(); g.moveTo(L, Y(0)); g.lineTo(W - R, Y(0)); g.stroke(); g.setLineDash([]); }
    });
    if (study && study.candles) { const sc = study.candles; for (let i = i0; i <= i1 && i < n; i++) { if (sc.o[i] == null) continue; const x = X(i), w = Math.max(1, step * .6), col = sc.o[i] < sc.c[i] ? (study.bull || up) : (study.bear || dn); g.strokeStyle = sc.wick || col; g.lineWidth = 1; g.beginPath(); g.moveTo(x, Y(sc.h[i])); g.lineTo(x, Y(sc.l[i])); g.stroke(); g.fillStyle = col; const y1 = Y(Math.max(sc.o[i], sc.c[i])), y2 = Y(Math.min(sc.o[i], sc.c[i])); g.fillRect(x - w / 2, y1, w, Math.max(1, y2 - y1)); } }
    ov.forEach(([arr, col, w]) => { g.beginPath(); let st = false; for (let i = i0; i <= i1; i++) { const v = arr[i]; if (v == null) { st = false; continue; } st ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); st = true; } g.strokeStyle = col; g.lineWidth = w; g.stroke(); });
    if (ic.st) { for (let i = Math.max(1, i0); i <= i1; i++) { if (ic.st.line[i] == null || ic.st.line[i - 1] == null) continue; g.beginPath(); g.moveTo(X(i - 1), Y(ic.st.line[i - 1])); g.lineTo(X(i), Y(ic.st.line[i])); g.strokeStyle = ic.st.dir[i] === 1 ? up : dn; g.lineWidth = 1.8; g.stroke(); } }
    if (ic.pdl) { [["PDH", ic.pdl.h, "#e9c46a"], ["PDL", ic.pdl.l, "#e9c46a"], ["PDC", ic.pdl.c, "#8ea0b5"]].forEach(([nm, v, col]) => { const y = Y(v); g.strokeStyle = col; g.setLineDash([6, 4]); g.beginPath(); g.moveTo(L, y); g.lineTo(W - R, y); g.stroke(); g.setLineDash([]); g.fillStyle = col; g.fillText(nm + " " + nf(v), L + 4, y - 3); }); }
    if (study && study.trades) {
      g.save(); g.beginPath(); g.rect(L, T, pw, mainH); g.clip(); g.font = "10.5px Segoe UI, sans-serif";
      study.trades.forEach(t => { if (t.i1 < i0 - 1 || t.i0 > i1 + 1) return; const x0 = X(t.i0), x1 = X(t.i1), col = t.win ? up : dn, sgn = t.side === "LONG" ? 1 : -1, sel_ = study.sel === t.id;
        g.strokeStyle = col; g.lineWidth = sel_ ? 2.2 : 1; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x0, Y(t.entry)); g.lineTo(x1, Y(t.exit)); g.stroke(); g.setLineDash([]);
        if (t.sl != null) { g.strokeStyle = dn + "bb"; g.beginPath(); g.moveTo(x0, Y(t.sl)); g.lineTo(x1, Y(t.sl)); g.stroke(); } if (t.tp != null) { g.strokeStyle = up + "bb"; g.beginPath(); g.moveTo(x0, Y(t.tp)); g.lineTo(x1, Y(t.tp)); g.stroke(); }
        g.fillStyle = sgn > 0 ? up : dn; g.beginPath(); const ey = Y(t.entry) + (sgn > 0 ? 11 : -11); g.moveTo(x0, ey + (sgn > 0 ? -9 : 9)); g.lineTo(x0 - 6, ey + (sgn > 0 ? 3 : -3)); g.lineTo(x0 + 6, ey + (sgn > 0 ? 3 : -3)); g.closePath(); g.fill();
        g.fillStyle = col; g.fillRect(x1 - 4, Y(t.exit) - 4, 8, 8); g.fillStyle = text; g.fillText("#" + t.id + " " + (t.pts >= 0 ? "+" : "") + nf(t.pts), x0 + 5, Y(t.entry) + (sgn > 0 ? 24 : -16)); });
      g.restore(); g.font = "11.5px Segoe UI, sans-serif";
    }
    if (ohlc && ic.pivot) {
      g.save(); g.beginPath(); g.rect(L, T, pw, mainH); g.clip(); g.font = "10.5px Segoe UI, sans-serif";
      ic.pivot.forEach((sg_, si) => { if (sg_.i1 < i0 || sg_.i0 > i1) return; const xa = X(Math.max(sg_.i0, i0) - .5), xb = X(Math.min(sg_.i1, i1) + .5), lastSeg = si === ic.pivot.length - 1 || ic.pivot[si + 1].i0 > i1;
        Object.entries(sg_.levels).forEach(([nm, v]) => { if (v < lo || v > hi) return; g.strokeStyle = PV_COL(nm); g.lineWidth = nm === "P" ? 1.6 : 1.1; g.setLineDash(nm === "P" ? [] : [5, 3]); g.beginPath(); g.moveTo(xa, Y(v)); g.lineTo(xb, Y(v)); g.stroke(); if (lastSeg) { g.fillStyle = PV_COL(nm); g.fillText(`${nm} ${nf(v, Math.abs(hi) < 100 ? 2 : 1)}`, Math.max(L + 4, xb - 78), Y(v) - 3); } }); });
      g.setLineDash([]); g.restore(); g.font = "11.5px Segoe UI, sans-serif";
    }
    if (ohlc && $(".coi", host)?.checked) {
      if (oi && oi.err) { g.fillStyle = css("--warn"); g.fillText(oi.err, L + 8, T + 14); }
      else if (oi && oi.bars) {
        const mx = Math.max(...oi.bars.map(b => Math.max(b.call_oi, b.put_oi)), 1), bw = pw * .2, hgt = Math.max(2, mainH / oi.bars.length * .38);
        oi.bars.forEach(b => { const y = Y(b.strike); if (y < T || y > T + mainH) return; g.fillStyle = "rgba(229,86,91,.55)"; g.fillRect(W - R - b.call_oi / mx * bw, y - hgt, b.call_oi / mx * bw, hgt); g.fillStyle = "rgba(52,178,123,.55)"; g.fillRect(W - R - b.put_oi / mx * bw, y, b.put_oi / mx * bw, hgt); });
        levels.forEach(l => { const y = Y(l.strike), col = l.kind === "resistance" ? dn : up; g.strokeStyle = col; g.lineWidth = 1 + l.strength * 2.2; g.setLineDash(l.basis === "ChgOI" ? [3, 4] : []); g.beginPath(); g.moveTo(L, y); g.lineTo(W - R - bw - 4, y); g.stroke(); g.setLineDash([]); g.lineWidth = 1;
          g.fillStyle = col; g.fillText((l.kind === "resistance" ? "R" : "S") + (l.rank || "+") + " " + l.strike + " " + (l.basis === "ChgOI" ? "chgOI +" : "OI ") + (l.value / 100000).toFixed(1) + "L", L + 6, y - 3); });
        g.fillStyle = mute; g.fillText(`OI profile ${oi.underlying} ${oi.expiry} · PCR ${oi.pcr} · max pain ${oi.max_pain}`, L + 6, T + mainH - 6);
      } else { g.fillStyle = mute; g.fillText("Loading OI levels...", L + 8, T + 14); }
    }
    // drawings (clipped to the main pane)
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
      });
      g.restore();
    }
    levels.forEach(lv => {
      g.save(); g.beginPath(); g.rect(L, T, pw, mainH); g.clip(); g.font = "11px Segoe UI, sans-serif"; const L_ = [["entry", lv.entry, text, "Entry"], ["sl", lv.sl, dn, "SL"], ["tp", lv.tp, up, "Target"]], sgn = lv.side === "BUY" ? 1 : -1;
      L_.forEach(([k, v, col, nm]) => { if (v == null) return; const y = Y(v); g.strokeStyle = col; g.lineWidth = k === "entry" ? 1 : 1.6; g.setLineDash(k === "entry" ? [2, 3] : []); g.beginPath(); g.moveTo(L, y); g.lineTo(W - R, y); g.stroke(); g.setLineDash([]);
        const pts_ = (v - lv.entry) * sgn, lab = k === "entry" ? `${nm} ${nf(v)}  ${lv.pnl >= 0 ? "+" : ""}${nf(lv.pnl, 0)}` : `${nm} ${nf(v)}  ${pts_ >= 0 ? "+" : ""}${nf(pts_)} pts (${nf(pts_ * lv.qty, 0)})`, tw = g.measureText(lab).width + 12; g.fillStyle = col; g.fillRect(W - R - tw - 4, y - 9, tw, 18); g.fillStyle = k === "entry" ? bg : "#fff"; g.fillText(lab, W - R - tw + 2, y + 4);
        if (k !== "entry") { g.fillStyle = col; g.fillRect(L + 4, y - 4, 8, 8); } });
      g.restore(); g.font = "11.5px Segoe UI, sans-serif";
    });
    let y0 = T + mainH + 2;
    subs.forEach(sp => {
      const h = subH - 4; g.strokeStyle = line; g.lineWidth = 1; g.strokeRect(L, y0, pw, h); g.fillStyle = mute;
      if (sp === "vol") { let mv = 1; for (let i = i0; i <= i1 && i < n; i++) mv = Math.max(mv, s0.pts[i].v || 0); g.fillText("Volume", L + 4, y0 + 11); for (let i = i0; i <= i1 && i < n; i++) { const p = s0.pts[i]; g.fillStyle = (p.c >= p.o ? up : dn) + "99"; const bh = (p.v || 0) / mv * (h - 4); g.fillRect(X(i) - Math.max(1, step * .35), y0 + h - bh, Math.max(1, step * .7), bh); } }
      if (sp === "rsi") { const Yr = v => y0 + h - v / 100 * h; g.fillText("RSI 14", L + 4, y0 + 11); [30, 70].forEach(v => { g.setLineDash([3, 3]); g.beginPath(); g.moveTo(L, Yr(v)); g.lineTo(W - R, Yr(v)); g.stroke(); g.setLineDash([]); g.fillText(v, W - R + 6, Yr(v) + 4); }); g.beginPath(); let s = false; for (let i = i0; i <= i1; i++) { const v = ic.rsi[i]; if (v == null) continue; s ? g.lineTo(X(i), Yr(v)) : g.moveTo(X(i), Yr(v)); s = true; } g.strokeStyle = "#c77dff"; g.lineWidth = 1.4; g.stroke(); const lv = ic.rsi[n - 1]; if (lv != null) { g.fillStyle = text; g.fillText(nf(lv, 1), W - R + 6, Yr(lv) + 4); } }
      if (sp === "macd") { const m = ic.macd, all = [...m.m, ...m.s, ...m.h].filter(v => v != null), a = Math.max(...all.map(Math.abs), 1e-9), Ym = v => y0 + h / 2 - v / a * (h / 2 - 3); g.fillText("MACD", L + 4, y0 + 11);
        for (let i = i0; i <= i1; i++) { const v = m.h[i]; if (v == null) continue; g.fillStyle = v >= 0 ? up + "99" : dn + "99"; g.fillRect(X(i) - Math.max(1, step * .3), Math.min(Ym(v), Ym(0)), Math.max(1, step * .6), Math.abs(Ym(v) - Ym(0))); }
        [[m.m, "#5aa9e6"], [m.s, "#f0a030"]].forEach(([arr, col]) => { g.beginPath(); let s = false; for (let i = i0; i <= i1; i++) { const v = arr[i]; if (v == null) continue; s ? g.lineTo(X(i), Ym(v)) : g.moveTo(X(i), Ym(v)); s = true; } g.strokeStyle = col; g.lineWidth = 1.3; g.stroke(); }); }
      if (sp[0] === "p" && study) { const pn = study.panes[+sp.slice(1)]; let lo2 = Infinity, hi2 = -Infinity; pn.series.forEach(se => { for (let i = i0; i <= i1; i++) { const v = se.values[i]; if (v != null) { lo2 = Math.min(lo2, v); hi2 = Math.max(hi2, v); } } }); (pn.guides || []).forEach(v => { lo2 = Math.min(lo2, v); hi2 = Math.max(hi2, v); }); if (lo2 === Infinity) { lo2 = 0; hi2 = 1; } if (lo2 === hi2) { lo2 -= 1; hi2 += 1; } const Yp = v => y0 + h - 2 - (v - lo2) / (hi2 - lo2) * (h - 4);
        g.fillText(pn.name, L + 4, y0 + 11); (pn.guides || []).forEach(v => { g.setLineDash([3, 3]); g.strokeStyle = line; g.beginPath(); g.moveTo(L, Yp(v)); g.lineTo(W - R, Yp(v)); g.stroke(); g.setLineDash([]); g.fillStyle = mute; g.fillText(nf(v, 0), W - R + 6, Yp(v) + 4); });
        pn.series.forEach(se => { g.beginPath(); let st = false; for (let i = i0; i <= i1; i++) { const v = se.values[i]; if (v == null) { st = false; continue; } st ? g.lineTo(X(i), Yp(v)) : g.moveTo(X(i), Yp(v)); st = true; } g.strokeStyle = se.color || "#c77dff"; g.lineWidth = 1.4; g.stroke(); }); }
      y0 += subH;
    });
    if (data.length > 1) data.forEach((s, i) => { g.fillStyle = s.color || ["", "#5aa9e6", "#f0a030"][i % 3] || acc; g.fillText("\u25CF " + (s.name || ""), L + 8 + i * 130, T + 12); });
    const last = s0.pts[n - 1].c, y = Y(last); g.setLineDash([3, 3]); g.strokeStyle = mute; g.beginPath(); g.moveTo(L, y); g.lineTo(W - R, y); g.stroke(); g.setLineDash([]);
    g.fillStyle = acc; g.fillRect(W - R + 1, y - 9, R - 2, 18); g.fillStyle = css("--acc-ink"); g.fillText(nf(last, Math.abs(last) < 100 ? 2 : 1), W - R + 5, y + 4);
    // TradingView-style crosshair with price and time labels
    if (mouse && mouse.x >= L && mouse.x <= W - R && mouse.y >= T && mouse.y <= H - B && !drag) {
      const ci = hover >= 0 ? hover : 0, cx = X(Math.max(i0, Math.min(i1, ci))); g.strokeStyle = mute; g.lineWidth = 1; g.setLineDash([4, 4]);
      g.beginPath(); g.moveTo(cx, T); g.lineTo(cx, H - B); g.stroke();
      if (mouse.y <= T + mainH) {
        g.beginPath(); g.moveTo(L, mouse.y); g.lineTo(W - R, mouse.y); g.stroke(); g.setLineDash([]);
        const pv = lo + (T + mainH - mouse.y) / mainH * (hi - lo); g.fillStyle = text; g.fillRect(W - R + 1, mouse.y - 9, R - 2, 18); g.fillStyle = bg; g.fillText(nf(pv, Math.abs(hi) < 100 ? 2 : 1), W - R + 5, mouse.y + 4);
      } g.setLineDash([]);
      const pp = s0.pts[Math.max(0, Math.min(n - 1, ci))]; if (pp) { const lab = fmtT(pp.t, true), tw = g.measureText(lab).width + 12; g.fillStyle = text; g.fillRect(Math.min(Math.max(cx - tw / 2, L), W - R - tw), H - B + 1, tw, 17); g.fillStyle = bg; g.fillText(lab, Math.min(Math.max(cx - tw / 2, L), W - R - tw) + 6, H - B + 13); }
    }
  }
  new ResizeObserver(draw).observe(host);
  return self;
}
// ---------- analytics visuals ----------
function HitBars(host, o = {}) {
  host.style.position = "relative"; host.innerHTML = '<canvas></canvas><div class="tip"></div>'; const cv = $("canvas", host), tip = $(".tip", host); cv.style.height = (o.height || 360) + "px"; let d = null, hv = null; const PAL = ["#5aa9e6", "#34b27b", "#f0a030", "#e5565b", "#c77dff"];
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function draw() {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight; if (!W) return; cv.width = W * dpr; cv.height = H * dpr; const g = cv.getContext("2d"); g.scale(dpr, dpr); g.clearRect(0, 0, W, H); g.font = "11.5px Segoe UI, sans-serif";
    if (!d || !d.labels.length) { g.fillStyle = css("--mute"); g.fillText("No data yet", 14, 24); return; }
    const L = 42, R = 10, T = 30, B = 96, gw = (W - L - R) / d.labels.length, k = d.series.length, bw = Math.min(34, gw * .8 / k), Y = v => T + (H - T - B) * (1 - v / 100);
    g.strokeStyle = css("--line"); g.fillStyle = css("--mute"); for (let v = 0; v <= 100; v += 20) { g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(W - R, Y(v)); g.stroke(); g.fillText(v + "%", 4, Y(v) + 4); }
    d.series.forEach((s, si) => { g.fillStyle = PAL[si % 5]; g.fillRect(L + si * 90, 8, 10, 10); g.fillStyle = css("--text"); g.fillText(s.name, L + si * 90 + 14, 17); });
    d.labels.forEach((lb, gi) => {
      const x0 = L + gi * gw + gw / 2 - bw * k / 2;
      d.series.forEach((s, si) => { const v = s.values[gi], x = x0 + si * bw, y = Y(v); g.fillStyle = PAL[si % 5] + (s.ns[gi] < (d.minN || 0) ? "88" : ""); g.fillRect(x, y, bw - 2, Y(0) - y); if (bw > 20) { g.fillStyle = css("--text"); g.fillText(Math.round(v), x + 2, y - 3); } });
      g.save(); g.translate(L + gi * gw + gw / 2, H - B + 14); g.rotate(-Math.PI / 5); g.fillStyle = css("--text"); g.textAlign = "right"; g.fillText(lb, 0, 0); g.fillStyle = css("--mute"); g.fillText("n=" + d.series[0].ns[gi], 0, 13); g.restore();
    });
    if (hv) { const s = d.series[hv.si]; tip.style.display = "block"; tip.innerHTML = `<b>${esc(d.labels[hv.gi])}</b><br>${esc(s.name)} target hit ${nf(s.values[hv.gi], 1)}%<br>${s.ks ? s.ks[hv.gi] + " of " : ""}${s.ns[hv.gi]} trades`; tip.style.left = Math.min(hv.x + 12, host.clientWidth - 170) + "px"; tip.style.top = Math.max(0, hv.y - 50) + "px"; } else tip.style.display = "none";
  }
  cv.onmousemove = e => { if (!d) return; const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, L = 42, gw = (r.width - 52) / d.labels.length, gi = Math.floor((x - L) / gw), k = d.series.length, bw = Math.min(34, gw * .8 / k); hv = null; if (gi >= 0 && gi < d.labels.length) { const x0 = L + gi * gw + gw / 2 - bw * k / 2, si = Math.floor((x - x0) / bw); if (si >= 0 && si < k) hv = { gi, si, x, y }; } draw(); };
  cv.onmouseleave = () => { hv = null; draw(); }; new ResizeObserver(draw).observe(host);
  return { set(data) { d = data; draw(); } };
}
function Heatmap(host, o = {}) {
  host.style.position = "relative"; host.innerHTML = "<canvas></canvas>"; const cv = $("canvas", host); let d = null, cells = []; const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function draw() {
    const dpr = window.devicePixelRatio || 1, W = cv.clientWidth; if (!W) return; const rows = d ? d.rows.length : 1, H = 46 + rows * 46; cv.style.height = H + "px"; cv.width = W * dpr; cv.height = H * dpr; const g = cv.getContext("2d"); g.scale(dpr, dpr); g.clearRect(0, 0, W, H); g.font = "12px Segoe UI, sans-serif"; cells = [];
    if (!d || !d.rows.length) { g.fillStyle = css("--mute"); g.fillText("No data yet", 12, 24); return; }
    const LW = 150, cw = (W - LW - 8) / d.cols.length, up = [52, 178, 123], dn = [229, 86, 91];
    g.fillStyle = css("--mute"); g.textAlign = "center"; d.cols.forEach((c, j) => g.fillText("RSI " + c, LW + j * cw + cw / 2, 22)); g.textAlign = "left";
    d.rows.forEach((r, i) => {
      g.fillStyle = css("--text"); g.fillText(r, 6, 46 + i * 46 + 26);
      d.cols.forEach((c, j) => {
        const cell = d.cells[i][j], x = LW + j * cw, y = 36 + i * 46; cells.push({ x, y, w: cw - 3, h: 42, i, j, cell });
        if (cell.rate == null) { g.fillStyle = css("--raise"); g.fillRect(x, y, cw - 3, 42); g.fillStyle = css("--mute"); g.fillText("no trades", x + 8, y + 25); return; }
        const t = Math.min(1, Math.abs(cell.rate - 50) / 40), col = cell.rate >= 50 ? up : dn, low = cell.n < (o.minN || 0); g.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},${(.15 + t * .7) * (low ? .5 : 1)})`; g.fillRect(x, y, cw - 3, 42);
        if (low) { g.setLineDash([3, 3]); g.strokeStyle = css("--mute"); g.strokeRect(x + .5, y + .5, cw - 4, 41); g.setLineDash([]); }
        g.fillStyle = css("--text"); g.font = "bold 14px Segoe UI, sans-serif"; g.fillText(cell.rate + "%", x + 8, y + 19); g.font = "11px Segoe UI, sans-serif"; g.fillStyle = css("--mute"); g.fillText("n=" + cell.n + (low ? " (low)" : ""), x + 8, y + 35); g.font = "12px Segoe UI, sans-serif";
      });
    });
  }
  cv.onclick = e => { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, c = cells.find(c => x >= c.x && x <= c.x + c.w && y >= c.y && y <= c.y + c.h); if (c && o.onCell) o.onCell(d.rows[c.i], d.cols[c.j], c.cell); };
  new ResizeObserver(draw).observe(host); return { set(data, minN) { d = data; o.minN = minN; draw(); } };
}
const toSeries = (pts, name, color) => ({ name, color, pts });
function candlePts(c) { return c.map(x => ({ t: x.t, o: x.o, h: x.h, l: x.l, c: x.c, v: x.v })); }
const TFS = ["1m", "3m", "5m", "15m", "30m", "60m", "1D"];
const tfSel = (id, v = "5m") => `<select id="${id}">${TFS.map(t => `<option ${t === v ? "selected" : ""}>${t}</option>`).join("")}</select>`;
function symInput(id, val, ph) { return `<input id="${id}" list="symlist" value="${esc(val || "")}" placeholder="${esc(ph || "Symbol")}" style="width:170px">`; }

const LVN = ["Extremely Bearish", "Bearish", "Neutral", "Bullish", "Extremely Bullish"];
const lvTag = (name, big) => { const i = Math.max(0, LVN.indexOf(name)); return `<span class="lvl lv${i}" style="${big ? "font-size:16px;padding:5px 16px" : ""}">${esc(name)}</span>`; };
function InsightBox(host) {
  host.innerHTML = '<div class="insb hint">Insight bot: pick a symbol.</div>'; let sym = null, busy = false, t0 = 0;
  const self = { async show(s, force) {
    if (!s || /\s[-+*\/]\s/.test(s)) { host.innerHTML = '<div class="insb hint">Insight bot works on single symbols (not spreads).</div>'; return; }
    if (busy || (!force && s === sym && Date.now() - t0 < 12000)) return; busy = true; sym = s;
    try {
      const r = await api("/api/stockbot/" + encodeURIComponent(s)); t0 = Date.now(); const o = r.overall, sec = (nm, v) => v && v.reasons ? `<details><summary>${nm}: ${lvTag(v.level)} <span class="mute">score ${v.score}</span></summary><ul style="margin:4px 0">${v.reasons.map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : "";
      host.innerHTML = `<div class="insb"><div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><b>AI insight · ${esc(r.symbol)}</b>${lvTag(o.level, true)}<span class="mute">score ${o.score} · confidence ${o.confidence}%</span>${r.levels.support ? `<span class="tag green">Support ${r.levels.support}</span><span class="tag red">Resistance ${r.levels.resistance}</span>` : ""}</div>
      <div class="hint" style="margin:4px 0">${esc(r.summary)}</div>${sec("Intraday (5 / 15 min)", r.intraday)}${sec("Daily", r.daily)}${sec("Options, OI and change in OI", r.oi.available ? r.oi : null)}<div class="hint">Rule-based bot on demo data: an aid, not advice.</div></div>`;
    } catch (e) {} busy = false;
  } }; return self;
}
// Chart panel = toolbar (symbol / spread, timeframe, full screen, export) + ChartBox + optional insight bot
function ChartPanel(host, o = {}) {
  host.innerHTML = `<div class="row" style="margin-bottom:6px"><div><label>Symbol, option or spread (e.g. CRUDEOIL:CUR - CRUDEOIL:NEXT)</label><input class="cpsym" list="symlist" value="${esc(o.symbol || "NIFTY")}" style="width:${o.wide || 300}px"></div>
    <div><label>Timeframe</label><div class="seg cptf">${TFS.map(t => `<button data-t="${t}" class="${t === (o.tf || "5m") ? "on" : ""}">${t}</button>`).join("")}</div></div>
    <button class="xs cphs" style="display:none" title="Heikin-Ashi smoother settings">HA settings</button><button class="sm cpx" title="Download OHLC data of this chart as Excel">OHLC to Excel</button><button class="sm cpfs" title="Full screen">Full screen</button></div><div class="cpbox"></div><div class="cpinfo hint" style="margin-top:4px"></div><div class="cpins"></div>`;
  let hasmOn = (o.ind || []).includes("hasm"); const H0 = o.height || 420, box = ChartBox($(".cpbox", host), { height: H0, type: o.type || "candles", ind: o.ind || ["vol"], onInd: (id, on) => { if (id === "hasm") { hasmOn = on; $(".cphs", host).style.display = on ? "" : "none"; self.load(true); } } }); let tf = o.tf || "5m", busy = false;
  const ins = o.insight ? InsightBox($(".cpins", host)) : null;
  const self = { box, host, get symbol() { return $(".cpsym", host).value.trim(); }, set symbol(v) { $(".cpsym", host).value = v; self.load(true); }, get tf() { return tf; }, setTf(t) { tf = t; $$(".cptf button", host).forEach(x => x.classList.toggle("on", x.dataset.t === t)); self.load(); },
    async load(force) {
      if (busy) return; busy = true; const s = self.symbol || "NIFTY";
      try {
        if (/\s[-+*\/]\s/.test(s)) { const r = await api(`/api/spread?expr=${encodeURIComponent(s)}&tf=${tf}&limit=1500`); box.set([toSeries(candlePts(r.candles))], `${r.expr} · ${tf} · distance from average ${r.stats.zscore ?? "-"} std dev`, s); $(".cpinfo", host).textContent = r.stats.last !== undefined ? `Spread now ${nf(r.stats.last, 3)} · average ${nf(r.stats.mean, 3)} · low ${nf(r.stats.min, 3)} · high ${nf(r.stats.max, 3)}` : ""; if (ins) ins.show(s); }
        else { const [c, q] = await Promise.all([api(`/api/candles/${encodeURIComponent(s)}?tf=${tf}&limit=1500`), api("/api/quote/" + encodeURIComponent(s))]); box.set([toSeries(candlePts(c))], `${q.symbol} · ${tf} · ${nf(q.ltp)} ${sg(q.chg_pct)}%`, q.symbol); $(".cpinfo", host).textContent = ""; if (o.onSymbol) o.onSymbol(q); if (ins) ins.show(q.symbol, force);
          if (hasmOn) { try { const P = JSON.parse(localStorage.getItem("acc-hasm") || "{}"), r = await api(`/api/indicator/hasmooth?symbol=${encodeURIComponent(s)}&tf=${tf}&params=${encodeURIComponent(JSON.stringify(P))}`), idx = new Map(c.map((x, i) => [x.t, i])), al = arr => { const out = Array(c.length).fill(null); r.t.forEach((t, k) => { const i = idx.get(t); if (i != null) out[i] = arr[k]; }); return out; }; const cc = al(r.cur_close);
              box.setStudy({ overlays: [P.show_htf === false ? null : { name: "HTF HA line", values: al(r.htf_close), color: "#f0a030", width: 2.2 }, { name: "Smoothed HA line", values: cc, color: "#5aa9e6", width: 1.8 }].filter(Boolean), candles: { o: al(r.cur_open), h: al(r.cur_high), l: al(r.cur_low), c: cc, wick: "#8ea0b5" }, bull: "#34b27b", bear: "#e5565b" }); } catch (e) {} } else box.setStudy(null);
          try { const sm = await api("/api/smart"); box.setLevels(sm.filter(g => g.status === "ACTIVE" && g.legs.some(l => l.open_qty > 0 && l.symbol === q.symbol)).map(g => { const l = g.legs.find(x => x.open_qty > 0 && x.symbol === q.symbol); return { id: g.id, side: l.side, entry: l.entry, sl: (g.levels || {}).sl, tp: (g.levels || {}).tp, qty: l.open_qty, pnl: g.pnl }; }), (id, k, price) => api(`/api/smart/${id}/levels`, { method: "PUT", body: { [k]: Math.round(price * 100) / 100 } }).then(() => toast(`${k === "sl" ? "Stop-loss" : "Target"} moved to ${nf(price)}`)).catch(() => self.load(true))); } catch (e) {} }
      } catch (e) {} busy = false;
    } };
  $(".cpsym", host).onchange = () => self.load(true);
  $$(".cptf button", host).forEach(b => b.onclick = () => { self.setTf(b.dataset.t); if (o.onTf) o.onTf(b.dataset.t); });
  $(".cphs", host).onclick = () => hasmSettings(() => self.load(true));
  $(".cpx", host).onclick = () => { const s = self.symbol; if (/\s[-+*\/]\s/.test(s)) return toast("Export a single symbol (not a spread)", true); downloadOhlc([s], tf); };
  $(".cpfs", host).onclick = () => { if (document.fullscreenElement === host) document.exitFullscreen(); else if (host.requestFullscreen) host.requestFullscreen(); else toast("Full screen is not available in this browser", true); };
  document.addEventListener("fullscreenchange", () => { if (document.fullscreenElement === host) { host.classList.add("isfs"); box.setHeight(Math.max(300, innerHeight - 250)); } else { host.classList.remove("isfs"); box.setHeight(H0); } });
  return self;
}
