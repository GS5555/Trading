// ---------- shared: risk-management panel + quick order ----------
const UNIT_OPTS = `<option value="points">Points</option><option value="percent">Percent (%)</option><option value="rupees">Rupees (Rs)</option>`;
function riskHTML(p) {
  const u = (id, d) => `<select id="${p}${id}" style="width:104px">${UNIT_OPTS}</select>`;
  return `<div class="risk">
  <div class="rb"><h4>Stop-loss</h4><div class="row" style="margin:0">${u("slu")}<input id="${p}slv" type="number" step="any" placeholder="value" style="width:90px"></div></div>
  <div class="rb"><h4>Trailing stop-loss</h4><div class="row" style="margin:0">${u("tru")}<input id="${p}trv" type="number" step="any" placeholder="trail distance" style="width:110px"></div><div class="hint">Exits when profit falls this far from its best level.</div></div>
  <div class="rb"><h4>Target (take profit)</h4><div class="row" style="margin:0">${u("tgu")}<input id="${p}tgv" type="number" step="any" placeholder="value" style="width:90px"></div></div>
  <div class="rb"><h4>Profit booking (partial exit)</h4><div class="row" style="margin:0">${u("pbu")}<input id="${p}pbv" type="number" step="any" placeholder="at profit" style="width:90px"><input id="${p}pbp" type="number" value="50" style="width:64px" title="% of quantity to book"><span class="hint">% qty</span></div></div>
  <div class="rb"><h4>Trailing profit</h4><div class="row" style="margin:0">${u("tpu")}<input id="${p}tpa" type="number" step="any" placeholder="start at" style="width:84px"><input id="${p}tpv" type="number" step="any" placeholder="trail by" style="width:84px"></div><div class="hint">After profit reaches "start at", exits if it drops by "trail by" from the peak.</div></div>
  <div class="rb"><h4>Break-even (cost to cost)</h4><div class="row" style="margin:0"><div><label>When profit reaches</label><input id="${p}beat" type="number" step="any" style="width:84px"></div><select id="${p}beu" style="width:104px">${UNIT_OPTS}</select><div><label>move SL to entry +</label><input id="${p}beo" type="number" step="any" value="0" style="width:70px"></div><select id="${p}beou" style="width:90px"><option value="points">points</option><option value="percent">percent</option></select></div></div>
  <div class="rb"><h4>Candle-based stop-loss</h4><label style="color:var(--text)"><input type="checkbox" id="${p}cse"> Stop at the low (buy) / high (sell) of the last candles</label><div class="row" style="margin:4px 0 0"><div><label>Last N candles</label><select id="${p}csn"><option>2</option><option>3</option><option>4</option><option>5</option></select></div><div><label>Timeframe</label><select id="${p}cstf"><option>1m</option><option selected>5m</option><option>15m</option><option>60m</option></select></div><div><label>Buffer (points)</label><input id="${p}csb" type="number" step="any" value="0" style="width:70px"></div><label style="color:var(--text)"><input type="checkbox" id="${p}cstr" checked> trail with each new candle</label></div></div>
  <div class="rb" style="grid-column:1/-1"><h4>Profit-lock ladder (move the stop as profit grows)</h4><div class="hint">Example: when profit reaches Rs 10,000, move SL to entry + 100 points. Add more steps for bigger profits.</div><div id="${p}pl"></div><button class="sm" id="${p}pladd" type="button">Add step</button></div>
  <div class="rb" style="grid-column:1/-1"><h4>Future / underlying price based exits</h4><div class="hint">Example: NIFTY is 20,500 and you hold the 20,000 CE: exit that leg when NIFTY reaches 21,000, and exit everything if NIFTY falls to 20,000.</div><div id="${p}ur"></div><button class="sm" id="${p}uadd" type="button">Add underlying rule</button></div></div>
  <div class="hint" style="margin-top:6px">Points = profit/loss per unit of the first leg. Percent = profit/loss as % of the premium traded. Rupees = total profit/loss.</div>`;
}
function riskInit(p, underlying) {
  const add = (d = {}) => { const div = document.createElement("div"); div.className = "row"; div.style.margin = "6px 0 0"; div.innerHTML = `<div><label>Underlying</label><input class="uu" list="symlist" value="${esc(d.underlying || underlying || "NIFTY")}" style="width:130px"></div><div><label>Exit when it is</label><select class="uo"><option value=">=">at or above</option><option value="<=">at or below</option></select></div><div><label>Price</label><input class="up_" type="number" step="any" value="${d.price || ""}" style="width:100px"></div><div><label>Legs to exit (ALL or symbols, comma separated)</label><input class="ul" value="${esc(d.legs || "ALL")}" style="width:240px"></div><button class="sm ux" type="button">Remove</button>`; $(`#${p}ur`).appendChild(div); $(".ux", div).onclick = () => div.remove(); if (d.op) $(".uo", div).value = d.op; };
  $(`#${p}uadd`).onclick = () => add();
  const addPL = (d = {}) => { const div = document.createElement("div"); div.className = "row plr"; div.style.margin = "6px 0 0"; div.innerHTML = `<div><label>When profit reaches</label><input class="pla" type="number" step="any" value="${d.at || ""}" style="width:90px"></div><select class="plu" style="width:104px">${UNIT_OPTS}</select><div><label>move SL to entry</label><select class="plm"><option value="plus">plus</option><option value="minus">minus</option></select></div><div><label>amount</label><input class="plv" type="number" step="any" value="${d.move_to ?? 0}" style="width:80px"></div><select class="plmu" style="width:90px"><option value="points">points</option><option value="percent">percent</option></select><button class="sm plx" type="button">Remove</button>`; $(`#${p}pl`).appendChild(div); $(".plu", div).value = d.unit || "rupees"; $(".plx", div).onclick = () => div.remove(); };
  $(`#${p}pladd`).onclick = () => addPL(); return add;
}
function readRisk(p) {
  const v = id => { const e = $(`#${p}${id}`); return e && e.value !== "" ? +e.value : 0; }, un = id => $(`#${p}${id}`).value, R = {};
  if (v("slv")) R.sl = { unit: un("slu"), value: v("slv") };
  if (v("trv")) R.trail_sl = { unit: un("tru"), value: v("trv") };
  if (v("tgv")) R.target = { unit: un("tgu"), value: v("tgv") };
  if (v("pbv")) R.profit_booking = { unit: un("pbu"), value: v("pbv"), pct: v("pbp") || 50 };
  if (v("tpv")) R.trail_profit = { unit: un("tpu"), activate: v("tpa"), value: v("tpv") };
  const ur = $$(`#${p}ur .row`).map(r => ({ underlying: $(".uu", r).value.trim(), op: $(".uo", r).value, price: +$(".up_", r).value, legs: /^all$/i.test($(".ul", r).value.trim()) ? "ALL" : $(".ul", r).value.split(",").map(x => x.trim()).filter(Boolean) })).filter(u => u.price);
  if (ur.length) R.underlying = ur;
  if (v("beat")) R.breakeven = { unit: un("beu"), at: v("beat"), offset: v("beo"), offset_unit: un("beou") };
  if ($(`#${p}cse`).checked) R.candle_sl = { n: +un("csn"), tf: un("cstf"), buffer: v("csb"), trail: $(`#${p}cstr`).checked };
  const pl = $$(`#${p}pl .plr`).map(r => ({ at: +$(".pla", r).value, unit: $(".plu", r).value, mode: $(".plm", r).value, move_to: +$(".plv", r).value || 0, move_unit: $(".plmu", r).value })).filter(x => x.at); if (pl.length) R.profit_lock = pl;
  return R;
}
async function openOrder(sym, side = "BUY") {
  let q; try { q = await api("/api/quote/" + encodeURIComponent(sym)); } catch (e) { return; }
  const m = modal(`<h3>${esc(q.symbol)} <span class="${cl(q.chg)}">${nf(q.ltp)} ${sg(q.chg_pct)}%</span> <span class="hint">lot ${q.lot}</span></h3>
  <div class="row"><div class="seg" id="qside"><button class="buy ${side === "BUY" ? "on" : ""}" data-s="BUY">BUY</button><button class="sell ${side === "SELL" ? "on" : ""}" data-s="SELL">SELL</button></div>
  <div><label>Quantity</label><input id="qq" type="number" value="${q.lot}" step="${q.lot}" style="width:100px"></div><div><label>Product</label><select id="qp"><option value="MIS">Intraday (MIS)</option><option value="NRML">Carry forward (NRML)</option><option value="CNC">Delivery (CNC)</option></select></div>
  <div><label>Type</label><select id="qt"><option>MKT</option><option>LMT</option><option>SL-LMT</option><option>SL-MKT</option></select></div><div><label>Price</label><input id="qpr" type="number" step="0.05" value="${q.ltp}" style="width:100px"></div><div><label>Trigger</label><input id="qtr" type="number" step="0.05" style="width:100px"></div>
  <div><label>Validity</label><select id="qv"><option>DAY</option><option>IOC</option></select></div></div>
  <details open><summary>Risk management (stop-loss, trailing, target, profit booking, underlying exits)</summary>${riskHTML("q_")}</details>
  <div class="row" style="margin-top:12px"><button class="pri" id="qgo">Place order</button><button id="qx">Cancel</button><button id="qfull">Open full order screen</button></div>`);
  riskInit("q_", q.underlying || ""); let sd = side; $$("#qside button", m).forEach(b => b.onclick = () => { sd = b.dataset.s; $$("#qside button", m).forEach(x => x.classList.toggle("on", x === b)); });
  $("#qx").onclick = closeModal; $("#qfull").onclick = () => { closeModal(); pendingOrder = { symbol: q.symbol, side: sd }; show("orders"); };
  $("#qgo").onclick = async () => {
    const R = readRisk("q_"), body = { symbol: q.symbol, side: sd, qty: +$("#qq").value, otype: $("#qt").value, price: +$("#qpr").value || 0, trigger: +$("#qtr").value || 0 };
    try {
      let r; if (Object.keys(R).length) { r = await api("/api/smart/place", { body: { legs: [{ symbol: q.symbol, side: sd, qty: body.qty, otype: body.otype, price: body.price }], rules: R, label: q.symbol + " " + sd, product: $("#qp").value } }); toast(r.ok ? `Order placed with risk rules (smart order #${r.id})` : "Not placed: " + JSON.stringify(r.results?.[0]?.note || r.results), !r.ok); }
      else { r = await api("/api/order", { body: { ...body, product: $("#qp").value, validity: $("#qv").value } }); toast(`${r.status}${r.fill_price ? " at " + nf(r.fill_price) : ""} ${r.note || ""}`, ["BLOCKED", "REJECTED"].includes(r.status)); }
      closeModal();
    } catch (e) {}
  };
}
let pendingOrder = null, pendingBasket = null, goChart = null, pendingAlgo = null;
document.addEventListener("click", e => {
  const c = e.target.closest(".cbtn"); if (c) { if (page && page.openChart) page.openChart(c.dataset.s); else { goChart = c.dataset.s; show("charts"); } return; }
  const q = e.target.closest(".qb"); if (q) openOrder(q.dataset.s, q.dataset.side);
});
const actBtns = (s, tokens = true) => `<button class="ib cbtn" data-s="${esc(s)}" title="Open chart">${ICON.chart}</button><button class="ib dpbtn" data-s="${esc(s)}" title="Market depth, previous day and today OHLC (hover)">${ICON.depth}</button>`;
function imbCls(r) { const v = r.imbalance_pct, p = r.dir === "BUY" ? "imb" : "imbs"; return v >= 500 ? p + "5" : v >= 300 ? p + "3" : v >= 100 ? p + "1" : ""; }
const Pages = {};

// ================= Dashboard =================
Pages.dashboard = { label: "Dashboard",
  init(el) {
    el.innerHTML = `<h2>Dashboard</h2><div class="grid g4" id="idx"></div><div class="grid g2" style="margin-top:14px"><div class="card" id="dchart"></div>
    <div class="card"><h3>Profit and loss by account</h3><div id="pnl"></div><h3 style="margin-top:14px">Market breadth</h3><div id="breadth"></div><h3 style="margin-top:14px">Risk limits</h3><div id="risk" class="hint"></div></div></div>
    <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Action list (buy/sell imbalance hits)</h3><div id="filt"></div></div><div class="card"><h3>Biggest movers</h3><div id="mov"></div></div>
    <div class="card"><h3>Upcoming events</h3><div id="evs"></div></div><div class="card"><h3>Global markets</h3><div id="glob"></div></div></div>`;
    this.cp = ChartPanel($("#dchart"), { symbol: "NIFTY:CUR", height: 300, wide: 190, tf: "5m" });
  },
  async refresh() {
    const [o, b] = await Promise.all([api("/api/overview"), api("/api/breadth")]); this.cp.load();
    $("#idx").innerHTML = o.indices.concat([b.vix]).map(q => `<div class="card"><span class="mute">${q.symbol}</span><div class="big ${q.symbol === "INDIAVIX" ? "" : cl(q.chg)}">${nf(q.ltp)}</div><span class="${cl(q.chg)}">${sg(q.chg)} (${sg(q.chg_pct)}%)</span></div>`).join("");
    $("#pnl").innerHTML = table(["Account", "Realised", "Unrealised", "Total"], Object.entries(o.pnl).map(([k, p]) => `<tr><td>${k}</td><td class="${cl(p.realized)}">${nf(p.realized)}</td><td class="${cl(p.unrealized)}">${nf(p.unrealized)}</td><td class="${cl(p.total)}"><b>${nf(p.total)}</b></td></tr>`), { noscroll: 1 });
    $("#breadth").innerHTML = `<div class="bar"><i style="width:${b.advancing / b.total * 100}%;background:var(--up)"></i></div><div class="hint">${b.advancing} advancing · ${b.declining} declining of ${b.total} stocks</div>`;
    $("#risk").innerHTML = `Max daily loss ${inr(o.risk.max_daily_loss)} · max order ${inr(o.risk.max_order_value)} · max ${o.risk.max_open_positions} positions · kill switch <b class="${o.risk.kill_switch ? "down" : "up"}">${o.risk.kill_switch ? "ON" : "off"}</b>`;
    $("#filt").innerHTML = table(["Symbol", "Price", "Imbalance", "Since"], o.filtered.map(r => `<tr><td>${actBtns(r.symbol)} ${r.symbol}</td><td>${nf(r.ltp)}</td><td class="${imbCls(r)}">${r.dir} ${nf(r.imbalance_pct, 0)}%</td><td>${(r.since || "").slice(11)}</td></tr>`), { empty: "No stock meets the filter right now." });
    $("#mov").innerHTML = table(["Symbol", "Price", "Change"], o.movers.map(q => `<tr><td>${actBtns(q.symbol)} ${q.symbol}</td><td>${nf(q.ltp)}</td><td class="${cl(q.chg_pct)}">${sg(q.chg_pct)}%</td></tr>`), { noscroll: 1 });
    $("#evs").innerHTML = table(["When", "Event", "Advice"], o.events.map(e => `<tr><td>${e.datetime.slice(5)}</td><td class="wrap">${sev(e.color)}${esc(e.title)}</td><td class="wrap"><span class="tag ${/EXIT|AVOID/.test(e.advice.action) ? "red" : e.advice.action === "NORMAL" ? "" : "amber"}">${e.advice.action}</span></td></tr>`), { noscroll: 1 });
    $("#glob").innerHTML = table(["Instrument", "Price", "Change", "Trend"], o.global_.map(q => `<tr><td>${q.symbol}</td><td>${nf(q.ltp)}</td><td class="${cl(q.chg_pct)}">${sg(q.chg_pct)}%</td><td class="${q.trend === "UP" ? "up" : "down"}">${q.trend}</td></tr>`), { noscroll: 1 });
  } };

// ================= Spread finder (component) =================
function SpreadFinder(host, onPick) {
  host.innerHTML = `<div class="row"><div><label>Exchange</label><select id="sfe"></select></div><div><label>Spread type</label><select id="sfk" style="min-width:280px"></select></div><div><label>Sort by</label><select id="sfs"><option value="z">Strongest signal (z-score)</option><option value="ann">Annualised carry</option><option value="spread">Spread size</option><option value="mis">Mispricing vs fair carry</option></select></div><div><label>Funding rate % p.a.</label><input id="sfr" type="number" value="7" step="0.5" style="width:80px"></div></div>
  <div class="hint" id="sfh"></div><div id="sft"></div>`;
  let ready = false;
  const self = { pick: null, async refresh() {
    const r = await api(`/api/spreads?exch=${$("#sfe").value || "ALL"}&kind=${$("#sfk").value || "f2_f1"}&sort=${$("#sfs").value}&rate=${$("#sfr").value || 7}`);
    if (!ready) { ready = true; $("#sfe").innerHTML = Object.entries(r.exchanges).map(([k, v]) => `<option value="${k}">${v}</option>`).join(""); $("#sfk").innerHTML = Object.entries(r.kinds).map(([k, v]) => `<option value="${k}">${v}</option>`).join(""); $("#sfe").value = r.exch; $("#sfk").value = r.kind; $$("#sfe,#sfk,#sfs,#sfr", host).forEach(e => e.onchange = () => self.refresh()); }
    const rich = r.rows.filter(x => x.tone === "red").length, cheap = r.rows.filter(x => x.tone === "green").length;
    $("#sfh").innerHTML = `<b>${esc(r.title)}</b>: ${r.rows.length} instruments · <span class="tag red">${rich} rich</span> <span class="tag green">${cheap} cheap / carry</span>. Z-score compares today's spread % with its last 5-day range; |z| above 1.5 is unusual. Fair carry assumes ${$("#sfr").value}% funding. Demo data only.`;
    $("#sft").innerHTML = table(["Instrument", "Exch", "Leg A", "Leg B", "A price", "B price", "Spread", "Spread %", "Annualised %", "Fair carry", "Mispricing", "Z-score", "Percentile", "Days", "Per lot (Rs)", "Opportunity", "Idea", ""],
      r.rows.map((x, i) => `<tr class="sfr" data-i="${i}" style="cursor:pointer"><td><b>${x.underlying}</b></td><td>${x.exch}</td><td>${x.leg_a}</td><td>${x.leg_b}</td><td>${nf(x.price_a)}</td><td>${nf(x.price_b)}</td><td class="${cl(x.spread)}">${nf(x.spread)}</td><td>${nf(x.carry_pct, 3)}</td><td>${nf(x.annualised, 1)}</td><td>${nf(x.fair)}</td><td class="${cl(x.mispricing)}">${nf(x.mispricing)}</td><td class="${Math.abs(x.z) >= 1.5 ? "warn" : ""}"><b>${x.z}</b></td><td>${x.percentile}</td><td>${x.days}</td><td>${ni(x.per_lot)}</td><td><span class="tag ${x.tone}">${esc(x.verdict)}</span></td><td class="wrap" style="min-width:260px">${esc(x.idea)}</td><td><button class="ib cbtn" data-s="${esc(x.expr)}" title="Chart this spread">${ICON.chart}</button><button class="sm sfo" data-i="${i}">Trade</button></td></tr>`), { title: "Spread opportunities", noscroll: 0 });
    self.rows = r.rows;
    $$(".sfr", host).forEach(tr => tr.onclick = e => { if (e.target.closest("button")) return; if (onPick) onPick(self.rows[+tr.dataset.i]); });
    $$(".sfo", host).forEach(b => b.onclick = () => self.trade(self.rows[+b.dataset.i]));
  }, trade(x) {
    const cheap = x.tone === "green" || x.verdict === "Cash & carry", spot = /spot/i.test($("#sfk").selectedOptions[0].text);
    let legs;
    if (spot) legs = x.verdict === "Cash & carry" || x.tone !== "amber" ? [{ symbol: x.leg_b, side: "BUY", qty: x.lot }, { symbol: x.leg_a, side: "SELL", qty: x.lot }] : [{ symbol: x.leg_b, side: "SELL", qty: x.lot }, { symbol: x.leg_a, side: "BUY", qty: x.lot }];
    else legs = x.tone === "red" ? [{ symbol: x.leg_a, side: "SELL", qty: x.lot }, { symbol: x.leg_b, side: "BUY", qty: x.lot }] : [{ symbol: x.leg_a, side: "BUY", qty: x.lot }, { symbol: x.leg_b, side: "SELL", qty: x.lot }];
    pendingBasket = { legs: legs.map(l => ({ ...l, otype: "MKT", price: 0 })), label: "Spread " + x.expr }; show("orders");
  } };
  return self;
}

// ================= Watchlists =================
Pages.watch = { label: "Watchlists", cur: "My Favourites", tab: "list", compact: false, sel: null,
  async init(el) {
    el.innerHTML = `<h2>Watchlists</h2><div class="tabs" id="wtabs"><button data-t="list" class="on">Watchlists and chart</button><button data-t="deriv">Derivatives by exchange</button><button data-t="spread">Spread opportunities</button></div><div id="wbody"></div>`;
    this.d = await api("/api/watchlists"); this.cols = JSON.parse(JSON.stringify(this.d.columns));
    $$("#wtabs button").forEach(b => b.onclick = () => { $$("#wtabs button").forEach(x => x.classList.remove("on")); b.classList.add("on"); this.tab = b.dataset.t; this.build(); });
    $$("#wtabs button").forEach(b => b.classList.toggle("on", b.dataset.t === this.tab)); this.build();
  },
  openChart(s) { if (this.cp) { this.cp.symbol = s; this.sel = s; $("#main").scrollTop = 0; } else { goChart = s; show("charts"); } },
  build() {
    const b = $("#wbody"); this.cp = null; this.sf = null;
    if (this.tab === "spread") { b.innerHTML = `<div class="card"><div id="sfhost"></div></div><div class="card" style="margin-top:14px" id="sfchart"></div>`; this.sf = SpreadFinder($("#sfhost"), r => this.cp.symbol = r.expr); this.cp = ChartPanel($("#sfchart"), { symbol: "NIFTY:CUR", height: 380, wide: 380, tf: "15m" }); this.sf.refresh(); return; }
    b.innerHTML = `<div class="split"><div class="card" id="wleft"></div><div class="card stick" id="wright"></div></div><div id="wbelow"></div>`;
    this.cp = ChartPanel($("#wright"), { symbol: this.sel || "NIFTY", height: 520, wide: 260, type: "candles", tf: "5m", ind: ["vol"], insight: true });
    if (this.tab === "list") this.buildList(); else this.buildDeriv();
  },
  fillLists() { const d = this.d; $("#wsel").innerHTML = `<optgroup label="My lists">${Object.keys(d.custom).map(k => `<option ${k === this.cur ? "selected" : ""}>${esc(k)}</option>`).join("")}</optgroup><optgroup label="Ready-made lists">${Object.keys(d.prebuilt).map(k => `<option ${k === this.cur ? "selected" : ""}>${esc(k)}</option>`).join("")}</optgroup>`; },
  sync() { const mine = this.cur in this.d.custom, hide = !!localStorage.getItem("acc-hide-symbox"); $("#wedit").style.display = mine && !hide ? "block" : "none"; $("#wtog").textContent = hide ? "Show symbol box" : "Hide symbol box"; if (mine) $("#wsyms").value = this.d.custom[this.cur].join(", "); },
  buildList() {
    $("#wleft").innerHTML = `<div class="row"><div><label>Watchlist</label><select id="wsel" style="min-width:220px"></select></div><label style="margin:0 0 6px;color:var(--text)"><input type="checkbox" id="wcomp"> Compact</label></div>
    <div class="row"><button id="wnew" class="sm">New list</button><button id="wsave" class="sm">Save symbols</button><button id="wdel" class="sm">Delete</button><button id="wimpf" class="sm">Import file</button><button id="wimpa" class="sm pri">Import symbols from API</button><button id="wtog" class="xs" title="Hide or show the box where you type symbols"></button><input type="file" id="wfile" accept=".csv,.txt,.xlsx,.xlsm" style="display:none"></div>
    <div class="row" style="margin:4px 0"><div style="flex:1;min-width:200px"><label>Search Yahoo Finance (forex, crypto, oil, gold, indices, world stocks)</label><input id="wyq" placeholder="e.g. usoil, xauusd, bitcoin, EURUSD, AAPL" style="width:100%"></div><button id="wyb" class="sm">Search</button></div><div id="wyr"></div>
    <div class="hint" style="margin-bottom:4px">Quick add: ${["USOIL", "BRENTOIL", "XAUUSD", "XAGUSD", "USDX", "EURUSD", "GBPUSD", "USDJPY", "BTCUSD", "ETHUSD", "SPX500", "NAS100"].map(x => `<a class="chip yq" data-s="${x}" style="color:var(--info);cursor:pointer">${x}</a>`).join(" · ")}</div>
    <div id="wedit" style="display:none"><label>Symbols: no limit. Comma or line separated. Use NIFTY:CUR, NIFTY:NEXT, CRUDEOIL:NEXT2 for contracts that roll automatically. New stock names are created in demo mode.</label><textarea id="wsyms" style="min-height:70px"></textarea></div><div id="wtable"></div>`;
    this.fillLists(); this.sync(); $("#wcomp").checked = this.compact;
    $("#wsel").onchange = () => { this.cur = $("#wsel").value; this.sync(); this.refresh(); };
    $("#wcomp").onchange = () => { this.compact = $("#wcomp").checked; this.refresh(); };
    $("#wnew").onclick = () => { const n = prompt("Name of the new list"); if (!n) return; this.d.custom[n] = []; this.cur = n; this.fillLists(); this.sync(); this.refresh(); };
    $("#wsave").onclick = async () => { if (!(this.cur in this.d.custom)) return toast("Select one of your own lists", true); const r = await api("/api/watchlist", { body: { name: this.cur, symbols: $("#wsyms").value.split(/[\s,;]+/) } }); toast(`Saved ${r.count} symbols` + (r.skipped.length ? `, skipped: ${r.skipped.join(", ")}` : "")); this.d = await api("/api/watchlists"); this.refresh(); };
    $("#wdel").onclick = async () => { if (!(this.cur in this.d.custom)) return toast("Only your own lists can be deleted", true); if (!confirm("Delete " + this.cur + "?")) return; await api("/api/watchlist/" + encodeURIComponent(this.cur), { method: "DELETE" }); this.cur = "My Favourites"; this.d = await api("/api/watchlists"); this.fillLists(); this.sync(); };
    $("#wimpf").onclick = () => $("#wfile").click();
    $("#wfile").onchange = async e => { const f = e.target.files[0]; if (!f) return; const name = (this.cur in this.d.custom) ? this.cur : (prompt("Name for the imported list", f.name.replace(/\.\w+$/, "")) || "Imported list"); const append = (this.cur in this.d.custom) ? confirm("Add to the existing list '" + this.cur + "'? (Cancel = replace it)") : false; const fd = new FormData(); fd.append("file", f); const r = await fetch(`/api/watchlist/import?name=${encodeURIComponent(name)}&append=${append}`, { method: "POST", body: fd }).then(x => x.json()); if (r.ok) { toast(`Imported ${r.added} symbols into '${r.name}'` + (r.skipped.length ? ` (skipped ${r.skipped.length})` : "")); this.d = await api("/api/watchlists"); this.cur = r.name; this.fillLists(); this.sync(); this.refresh(); } else toast(r.detail || "Import failed", true); e.target.value = ""; };
    $("#wimpa").onclick = () => this.importDlg();
    const yadd = async tok => { if (!(this.cur in this.d.custom)) return toast("Select one of your own lists first (or press New list)", true); try { const q = await api("/api/ext/add", { body: { token: tok } }); this.d.custom[this.cur] = [...new Set([...this.d.custom[this.cur], q.symbol])]; await api("/api/watchlist", { body: { name: this.cur, symbols: this.d.custom[this.cur] } }); toast(`Added ${q.symbol} (${nf(q.ltp)})`); this.sync(); this.refresh(); } catch (e) {} };
    $$(".yq").forEach(x => x.onclick = () => yadd(x.dataset.s));
    $("#wyb").onclick = async () => { const q = $("#wyq").value.trim(); if (!q) return; try { const r = await api("/api/yahoo/search?q=" + encodeURIComponent(q)); $("#wyr").innerHTML = table(["Symbol", "Name", "Type", "Exchange", ""], r.map(x => `<tr><td>${esc(x.symbol)}</td><td class="wrap">${esc(x.name)}</td><td>${esc(x.type)}</td><td>${esc(x.exchange)}</td><td><button class="sm ya" data-s="${esc(x.symbol)}">Add</button></td></tr>`), { noscroll: 1, empty: "No match.", title: "Yahoo search" }); $$(".ya").forEach(b => b.onclick = () => yadd("YF:" + b.dataset.s)); } catch (e) {} }; $("#wyq").onkeydown = e => { if (e.key === "Enter") $("#wyb").click(); };
    $("#wtog").onclick = () => { if (localStorage.getItem("acc-hide-symbox")) localStorage.removeItem("acc-hide-symbox"); else localStorage.setItem("acc-hide-symbox", "1"); this.sync(); };
    $("#wbelow").innerHTML = `<div class="grid g2" style="margin-top:14px"><div class="card"><h3>Formula columns (like Excel)</h3><div class="hint">Write a formula without coding. Example: volume >= 5*vol_avg3 means today's volume is at least 5 times the average of the last 3 days.</div><div id="cols"></div>
      <div class="row" style="margin-top:8px"><button id="addcol" class="sm">Add column</button><button id="savecols" class="pri sm">Save columns</button></div><details><summary>Words you can use in formulas</summary><div id="vars" class="hint" style="margin-top:6px"></div></details></div>
    <div class="card"><h3>Action list filter</h3><div class="hint">Stocks whose buy or sell quantity is higher than the other side by at least this much appear in the action list.</div>
      <div class="row" style="margin-top:8px"><div><label>Imbalance at least</label><div><button class="sm th" data-v="100">100%</button> <button class="sm th" data-v="300">300%</button> <button class="sm th" data-v="500">500%</button> <input id="fth" type="number" style="width:90px"></div></div></div>
      <div class="row"><div style="flex:1"><label>Extra condition (optional), e.g. vol_rel >= 2 AND y_deliv_pct > 40</label><input id="fex" style="width:100%"></div></div>
      <div class="row"><div><label>Look in</label><select id="fsrc" style="min-width:240px"></select></div><button id="fsave" class="pri sm">Apply filter</button></div></div></div>
    <div class="card" style="margin-top:14px"><h3>Action list: stocks passing the filter now</h3><div id="act"></div><div id="audit" style="margin-top:10px"></div></div>
    <div class="card" style="margin-top:14px"><h3>Trigger history: signals that appeared and later dropped out</h3><div class="hint">"Best move" is the most favourable move while the signal was on. "Now" is the move since the trigger, in the signal's direction.</div><div id="hist"></div></div>`;
    $("#vars").innerHTML = this.d.variables.map(v => `<span class="tag">${v}</span>`).join(""); this.drawCols();
    $("#addcol").onclick = () => { this.readCols(); this.cols.push({ name: "New column", formula: "chg_pct" }); this.drawCols(); };
    $("#savecols").onclick = async () => { this.readCols(); await api("/api/watchlist-columns", { body: { columns: this.cols } }); toast("Columns saved"); this.refresh(); };
    const f = this.d.filter; $("#fth").value = f.threshold; $("#fex").value = f.extra || ""; $("#fsrc").innerHTML = Object.keys(this.d.prebuilt).concat(Object.keys(this.d.custom)).map(k => `<option ${k === f.source ? "selected" : ""}>${esc(k)}</option>`).join("");
    $$(".th").forEach(b => b.onclick = () => $("#fth").value = b.dataset.v);
    $("#fsave").onclick = async () => { await api("/api/filter", { body: { threshold: +$("#fth").value, extra: $("#fex").value, source: $("#fsrc").value } }); toast("Filter applied"); };
  },
  importDlg() {
    const m = modal(`<h3>Import symbols</h3><div class="hint">In demo mode this loads the built-in instrument list. In LIVE mode it downloads your broker's scrip master (needs login).</div>
    <div class="row"><div><label>Instrument group</label><select id="isg"><option value="NSE_EQ">NSE stocks</option><option value="MCX">Commodities (MCX)</option><option value="CDS">Currency (CDS)</option></select></div><div><label>Put them in list</label><input id="isn" value="All NSE stocks" style="width:220px"></div><button class="pri" id="isgo">Import</button></div>
    <h3 style="margin-top:14px">Or paste any symbols</h3><textarea id="isp" placeholder="RELIANCE, TCS, INFY ..."></textarea><div class="row"><div><label>List name</label><input id="isn2" value="${esc(this.cur in this.d.custom ? this.cur : "Pasted list")}" style="width:220px"></div><label style="margin:0 0 6px;color:var(--text)"><input type="checkbox" id="isap" checked> Add to existing</label><button id="ispgo">Import pasted symbols</button><button id="isx">Close</button></div>`);
    const names = { NSE_EQ: "All NSE stocks", MCX: "All commodities (MCX)", CDS: "All currencies (CDS)" }; $("#isg").onchange = () => $("#isn").value = names[$("#isg").value];
    const done = async r => { this.d = await api("/api/watchlists"); this.cur = r.name || this.cur; closeModal(); this.buildList(); this.refresh(); };
    $("#isgo").onclick = async () => { toast("Importing... this can take a few seconds"); const n = $("#isn").value; const r = await api("/api/instruments/import", { body: { segment: $("#isg").value, list_name: n } }); toast(`Imported ${r.imported} symbols from ${r.source}`); r.name = n; done(r); };
    $("#ispgo").onclick = async () => { const n = $("#isn2").value; const r = await api("/api/watchlist/paste", { body: { name: n, text: $("#isp").value, append: $("#isap").checked } }); toast(`Added ${r.added} symbols` + (r.skipped.length ? `, skipped ${r.skipped.length}` : "")); r.name = n; done(r); };
    $("#isx").onclick = closeModal;
  },
  drawCols() { $("#cols").innerHTML = this.cols.map((c, i) => `<div class="row" style="margin:6px 0"><input class="cn" data-i="${i}" value="${esc(c.name)}" style="width:150px"><input class="cf" data-i="${i}" value="${esc(c.formula)}" style="flex:1;min-width:160px"><button class="sm cx" data-i="${i}">Remove</button></div>`).join(""); $$(".cx").forEach(b => b.onclick = () => { this.readCols(); this.cols.splice(+b.dataset.i, 1); this.drawCols(); }); },
  readCols() { $$(".cn").forEach(i => this.cols[+i.dataset.i].name = i.value); $$(".cf").forEach(i => this.cols[+i.dataset.i].formula = i.value); },
  buildDeriv() {
    $("#wleft").innerHTML = `<div class="row"><div><label>Exchange</label><select id="dex"><option value="ALL">All derivatives</option><option value="NFO">NSE F&amp;O (NFO)</option><option value="BFO">BSE F&amp;O (BFO)</option><option value="MCX">Commodities (MCX)</option><option value="CDS">Currency (CDS)</option></select></div><div><label>Contract month</label><select id="dmo"><option value="CUR">Current month</option><option value="NEXT">Next month</option><option value="NEXT2">Next-to-next month</option><option value="ALL">All months</option></select></div><button id="dsp" class="sm">Open spread finder</button></div><div id="dtab"></div>`;
    $("#dex").onchange = $("#dmo").onchange = () => this.refresh(); $("#dsp").onclick = () => show("spread");
  },
  async refresh() {
    if (this.cp) this.cp.load();
    if (this.tab === "spread") { if (this.sf) this.sf.refresh(); return; }
    if (this.tab === "deriv") {
      const r = await api(`/api/derivatives?exch=${$("#dex").value}&expiry=${$("#dmo").value}`);
      $("#dtab").innerHTML = table(["Contract", "Exch", "Expiry", "LTP", "Chg %", "OI", "OI chg %", "Volume", "Lot"], r.map(x => `<tr class="wrow" data-s="${x.symbol}"><td>${actBtns(x.symbol)} <button class="ib qb" data-s="${x.symbol}" data-side="BUY">B</button><button class="ib qb" data-s="${x.symbol}" data-side="SELL">S</button> <b>${x.symbol}</b> <span class="tag">${x.tag}</span></td><td>${x.exch}</td><td>${x.expiry}</td><td>${nf(x.ltp)}</td><td class="${cl(x.chg_pct)}">${sg(x.chg_pct)}%</td><td>${ni(x.oi)}</td><td class="${cl(x.oi_chg_pct)}">${sg(x.oi_chg_pct)}%</td><td>${ni(x.volume)}</td><td>${x.lot}</td></tr>`), { title: "Derivatives" });
      $$(".wrow").forEach(tr => tr.onclick = e => { if (!e.target.closest("button")) { this.cp.symbol = tr.dataset.s; } }); return;
    }
    const [rows, f] = await Promise.all([api("/api/watchlist/" + encodeURIComponent(this.cur)), api("/api/filtered")]);
    const cn = this.cols.map(c => c.name), cp = this.compact;
    const head = ["Symbol", "Price", "Change", ...(cp ? ["Imbalance"] : ["Volume", "Buyers", "Sellers", "Imbalance", "Vol vs normal", "Yday deliv %", ...cn])];
    $("#wtable").innerHTML = table(head, rows.map(r => `<tr class="wrow ${this.sel === r.symbol ? "selrow" : ""}" data-s="${r.token}"><td>${actBtns(r.token)}<button class="ib qb" data-s="${r.token}" data-side="BUY" title="Buy">B</button><button class="ib qb" data-s="${r.token}" data-side="SELL" title="Sell">S</button> <b>${r.symbol}</b>${r.circuit ? ` <span class="tag red">${r.circuit} circuit</span>` : ""}</td><td>${nf(r.ltp)}</td><td class="${cl(r.chg_pct)}">${sg(r.chg_pct)}%</td>${cp ? `<td class="${imbCls(r)}">${r.dir} ${nf(r.imbalance_pct, 0)}%</td>` : `<td>${ni(r.volume)}</td><td>${ni(r.buy_qty)}</td><td>${ni(r.sell_qty)}</td><td class="${imbCls(r)}">${r.dir} ${nf(r.imbalance_pct, 0)}%</td><td>${nf(r.vol_rel, 1)}x</td><td>${nf(r.y_deliv_pct, 1)}</td>${cn.map(n => { const v = r.custom[n]; return `<td class="${v === 1 || v === true ? "up" : ""}">${typeof v === "number" ? nf(v, Number.isInteger(v) ? 0 : 2) : esc(v)}</td>`; }).join("")}`}</tr>`), { empty: "This list is empty. Add or import symbols.", title: this.cur });
    $$(".wrow").forEach(tr => tr.onclick = e => { if (e.target.closest("button")) return; this.sel = tr.dataset.s; this.cp.symbol = tr.dataset.s; $$(".wrow").forEach(x => x.classList.toggle("selrow", x === tr)); });
    $("#act").innerHTML = table(["Symbol", "Since", "Price", "Trigger price", "Imbalance now", "Trigger value", "Vol vs normal", "Check"], f.active.map(r => `<tr><td>${actBtns(r.symbol)} ${r.symbol}</td><td>${r.since.slice(11)}</td><td>${nf(r.ltp)}</td><td>${nf(r.trigger_price)}</td><td class="${imbCls(r)}">${r.dir} ${nf(r.imbalance_pct, 0)}%</td><td>${nf(r.trigger_value, 0)}%</td><td>${nf(r.vol_rel, 1)}x</td><td><button class="sm aud" data-s="${r.symbol}">Buy or not?</button></td></tr>`), { empty: `No stock has imbalance of ${f.filter.threshold}% or more right now. Lower the threshold to see more.`, title: "Action list" });
    $$(".aud").forEach(b => b.onclick = async () => { const a = await api("/api/audit/" + b.dataset.s); $("#audit").innerHTML = `<div class="card flat" style="border:1px solid var(--line)"><b>${a.symbol}</b> <span class="tag ${a.action === "BUY" ? "green" : a.action === "WATCH" ? "amber" : "red"}">${a.action}</span> manipulation risk ${a.manipulation_risk}%<div>${esc(a.verdict_text)}</div><ul>${a.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul></div>`; });
    $("#hist").innerHTML = table(["Date", "Time", "Symbol", "Side", "Trigger %", "Trigger price", "Dropped at", "Price at drop", "Best move", "At drop", "Now"], f.history.map(h => `<tr><td>${h.date}</td><td>${h.time}</td><td>${actBtns(h.symbol)} ${h.symbol}</td><td>${h.dir}</td><td>${nf(h.trigger_value, 0)}%</td><td>${nf(h.trigger_price)}</td><td>${h.dropped_at}</td><td>${nf(h.drop_price)}</td><td class="${cl(h.best_move_pct)}">${sg(h.best_move_pct)}%</td><td class="${cl(h.move_at_drop_pct)}">${sg(h.move_at_drop_pct)}%</td><td class="${cl(h.move_now_pct)}">${sg(h.move_now_pct)}%</td></tr>`), { empty: "Nothing has dropped out yet.", title: "Trigger history" });
  } };

// ================= Chart studio (multi-chart, watchlist sidebar, full screen) =================
Pages.charts = { label: "Chart Studio", n: 1, active: 0, wl: "My Favourites", panels: [],
  async init(el) {
    const sv = JSON.parse(localStorage.getItem("acc-studio") || "{}"); this.n = sv.n || 1; this.syms = sv.syms || ["NIFTY", "BANKNIFTY", "RELIANCE", "SBIN", "CRUDEOIL:CUR", "GOLD:CUR", "USDINR:CUR", "TCS"]; this.tfs = sv.tfs || []; this.sidebar = sv.side !== false; this.slim = !!localStorage.getItem("acc-studio-slim");
    if (goChart) { this.syms[0] = goChart; goChart = null; }
    el.innerHTML = `<h2>Chart studio</h2><div class="sub">Scroll to zoom, drag to pan, crosshair like TradingView. Drawing tools: open "Drawing tools" on a chart. Click a chart to make it active; click a watchlist symbol to load it there.</div>
    <div id="cws"><div class="row" id="ctoolbar"><div><label>Screens (1 to 8 charts)</label><select id="clay">${[1, 2, 3, 4, 5, 6, 7, 8].map(k => `<option value="${k}" ${k === this.n ? "selected" : ""}>${k} chart${k > 1 ? "s" : ""}</option>`).join("")}</select></div>
    <label style="margin:0 0 6px;color:var(--text)"><input type="checkbox" id="csync"> Same timeframe on all charts</label><label style="margin:0 0 6px;color:var(--text)"><input type="checkbox" id="cside" ${this.sidebar ? "checked" : ""}> Watchlist sidebar</label><button id="cfs" class="sm pri">Full screen workspace</button></div>
    <div id="cwsin"><div id="csidewrap" style="position:relative"><div id="csidebar" class="card"><label>Watchlist</label><select id="cwl" style="width:100%"></select><div id="cwlt" style="margin-top:6px"></div></div><button id="cslide" class="slidetab" title="Slide the watchlist in or out"></button></div><div><div id="cgrid"></div><div id="cins"></div></div></div></div>`;
    $("#cwsin").style.cssText = "display:grid;gap:10px;align-items:start;transition:grid-template-columns .18s"; this.applySide();
    this.ins = InsightBox($("#cins")); const wl = await api("/api/watchlists"); this.wd = wl; $("#cwl").innerHTML = `<optgroup label="My lists">${Object.keys(wl.custom).map(k => `<option ${k === this.wl ? "selected" : ""}>${esc(k)}</option>`).join("")}</optgroup><optgroup label="Ready-made">${Object.keys(wl.prebuilt).map(k => `<option>${esc(k)}</option>`).join("")}</optgroup>`;
    $("#cwl").onchange = () => { this.wl = $("#cwl").value; this.side(); };
    $("#clay").onchange = () => { this.n = +$("#clay").value; this.save(); this.build(); };
    $("#cside").onchange = () => { this.sidebar = $("#cside").checked; this.save(); this.applySide(); };
    $("#cslide").onclick = () => { this.slim = !this.slim; if (this.slim) localStorage.setItem("acc-studio-slim", "1"); else localStorage.removeItem("acc-studio-slim"); this.applySide(); };
    $("#cfs").onclick = () => { const w = $("#cws"); if (document.fullscreenElement === w) document.exitFullscreen(); else if (w.requestFullscreen) w.requestFullscreen(); else toast("Full screen is not available in this browser", true); };
    this.fsh = () => this.heights(); document.addEventListener("fullscreenchange", this.fsh);
    this.build(); this.side();
  },
  applySide() {
    const on = this.sidebar, slim = this.slim && on; $("#csidewrap").style.display = on ? "" : "none"; $("#csidebar").style.display = slim ? "none" : "";
    $("#cwsin").style.gridTemplateColumns = !on ? "1fr" : slim ? "26px 1fr" : "250px 1fr"; const b = $("#cslide"); b.innerHTML = slim ? "&#8250;" : "&#8249;"; b.className = "slidetab" + (slim ? " slim" : "");
    setTimeout(() => window.dispatchEvent(new Event("resize")), 220);
  },
  cols() { return { 1: 1, 2: 2, 3: 3, 4: 2, 5: 3, 6: 3, 7: 4, 8: 4 }[this.n]; },
  heights() { const fs = document.fullscreenElement === $("#cws"), rows = Math.ceil(this.n / this.cols()); const h = fs ? Math.max(180, (innerHeight - 190) / rows - 130) : ({ 1: 520, 2: 460, 3: 360, 4: 300, 5: 280, 6: 250, 7: 230, 8: 230 }[this.n]); this.panels.forEach(p => p.box.setHeight(Math.round(h))); },
  save() { localStorage.setItem("acc-studio", JSON.stringify({ n: this.n, syms: this.panels.length ? [...this.panels.map(p => p.symbol), ...this.syms.slice(this.panels.length)] : this.syms, tfs: this.panels.map(p => p.tf), side: this.sidebar })); },
  build() {
    if (this.panels.length) { this.syms = [...this.panels.map(p => p.symbol), ...this.syms.slice(this.panels.length)]; this.tfs = this.panels.map(p => p.tf); }
    const g = $("#cgrid"); g.innerHTML = ""; this.panels = []; g.style.cssText = `display:grid;gap:10px;grid-template-columns:repeat(${this.cols()},minmax(0,1fr))`;
    for (let i = 0; i < this.n; i++) {
      const cell = document.createElement("div"); cell.className = "card"; cell.style.padding = "8px"; g.appendChild(cell);
      const p = ChartPanel(cell, { symbol: this.syms[i] || "NIFTY", tf: this.tfs[i] || "5m", height: 320, wide: this.cols() >= 3 ? 150 : 230, ind: ["vol"], onTf: t => { if ($("#csync").checked) this.panels.forEach(x => x.tf !== t && x.setTf(t)); this.save(); } });
      cell.addEventListener("mousedown", () => this.setActive(i), true); this.panels.push(p); p.host.parentElement.dataset.i = i; p.box.sym = null;
      $(".cpsym", cell).addEventListener("change", () => { this.save(); if (this.active === i) this.ins.show(p.symbol, true); });
    }
    this.heights(); this.setActive(Math.min(this.active, this.n - 1)); this.panels.forEach(p => p.load(true));
  },
  setActive(i) { this.active = i; $$("#cgrid > .card").forEach((c, k) => c.classList.toggle("sel-panel", k === i && this.n > 1)); const p = this.panels[i]; if (p) this.ins.show(p.symbol, true); },
  openChart(s) { const p = this.panels[this.active]; if (p) { p.symbol = s; this.save(); this.ins.show(s, true); } },
  async side() { const r = await quiet(api("/api/watchlist/" + encodeURIComponent(this.wl))); if (!r || !$("#cwlt")) return; $("#cwlt").innerHTML = table(["Symbol", "LTP", "Chg %"], r.map(x => `<tr class="srow" data-s="${esc(x.token)}" style="cursor:pointer"><td>${esc(x.symbol)}</td><td>${nf(x.ltp)}</td><td class="${cl(x.chg_pct)}">${sg(x.chg_pct)}%</td></tr>`), { title: this.wl }); $$(".srow").forEach(t => t.onclick = () => this.openChart(t.dataset.s)); },
  refresh() { this.panels.forEach(p => p.load()); this.side(); const p = this.panels[this.active]; if (p) this.ins.show(p.symbol); } };

// ================= Spread finder page =================
Pages.spread = { label: "Spread Finder",
  init(el) { el.innerHTML = `<h2>Spread opportunity finder</h2><div class="sub">Calendar spreads (current - next month and others) and cash-to-future basis across NSE, BSE, MCX and currency. Click a row to chart the spread; "Trade" builds a two-leg basket.</div><div class="card" id="sfh0"></div><div class="card" style="margin-top:14px" id="sfc"></div>`; this.sf = SpreadFinder($("#sfh0"), r => this.cp.symbol = r.expr); this.cp = ChartPanel($("#sfc"), { symbol: "NIFTY:CUR - NIFTY:NEXT", height: 400, wide: 380, tf: "15m", type: "line" }); },
  openChart(s) { this.cp.symbol = s; $("#main").scrollTop = 1e5; },
  refresh() { this.sf.refresh(); this.cp.load(); } };

// ================= Option chain =================
Pages.options = { label: "Option Chain", bias: 1, expiry: null, first: true,
  init(el) {
    el.innerHTML = `<h2>Option chain, OI and Greeks</h2><div class="card"><div class="row"><div><label>Underlying</label>${symInput("osym", "NIFTY")}</div><div><label>Expiry</label><select id="oexp" style="min-width:140px"></select></div><button id="ogo" class="pri">Load</button><button class="sm qbt" id="ocharts">Open chart</button><span class="hint">The full chain is shown: every strike, nothing hidden or lazy-loaded. Click any option price to trade it. Demo data; Greeks use Black-Scholes.</span></div><div id="osum" class="grid g4"></div></div>
    <div class="card" style="margin-top:14px"><div id="otab"></div></div>
    <div class="card" style="margin-top:14px"><h3>Strike selector bot</h3><div class="row"><button class="bias on" data-b="1">Bullish view</button><button class="bias" data-b="-1">Bearish view</button></div><div id="pick"></div></div>
    <div class="card" style="margin-top:14px"><h3>Open interest by strike</h3><div id="oichart"></div></div>`;
    this.ch = ChartBox($("#oichart"), { kind: "series", height: 260, type: "bars" }); this.first = true;
    $("#ogo").onclick = () => { this.expiry = null; this.sym = null; this.refresh(); }; $("#oexp").onchange = () => { this.expiry = $("#oexp").value; this.refresh(); }; $("#ocharts").onclick = () => { goChart = $("#osym").value; show("charts"); };
    $$(".bias").forEach(b => b.onclick = () => { $$(".bias").forEach(x => x.classList.remove("on")); b.classList.add("on"); this.bias = +b.dataset.b; this.refresh(); });
  },
  async refresh() {
    const s = $("#osym").value || "NIFTY"; if (this.sym !== s) { this.sym = s; this.expiry = null; this.first = true; }
    let c, p; try { [c, p] = await Promise.all([api(`/api/options/chain2/${encodeURIComponent(s)}` + (this.expiry ? `?expiry=${this.expiry}` : "")), api(`/api/agents/option/${encodeURIComponent(s)}?bias=${this.bias}`)]); } catch (e) { return; }
    if (!this.expiry || $("#oexp").options.length !== c.expiries.length) { $("#oexp").innerHTML = c.expiries.map(e => `<option>${e}</option>`).join(""); } $("#oexp").value = c.expiry; this.expiry = c.expiry;
    const m = (k, v) => `<div class="metric"><span>${k}</span><b>${v}</b></div>`;
    $("#osum").innerHTML = m("Spot", nf(c.spot)) + m("Expiry", c.expiry) + m("Strikes shown", c.rows.length) + m("PCR", c.pcr) + m("Max pain", c.max_pain) + m("Highest call OI (resistance)", c.highest_ce_oi) + m("Highest put OI (support)", c.highest_pe_oi) + m("Lowest call OI", c.lowest_ce_oi) + m("Lowest put OI", c.lowest_pe_oi);
    $("#pick").innerHTML = `<div class="big">${esc(p.suggestion)} <span class="mute" style="font-size:14px">premium about ${nf(p.premium)}</span></div><div class="hint">Alternative: ${esc(p.futures_alt)} · stop reference near strike ${p.stop_reference}</div><ul>${p.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul>`;
    this.ch.set([toSeries(c.rows.map(r => ({ t: String(r.strike), c: r.ce.oi })), "Call OI", "#e5565b"), toSeries(c.rows.map(r => ({ t: String(r.strike), c: r.pe.oi })), "Put OI", "#34b27b")]);
    const mx = Math.max(...c.rows.map(r => Math.max(r.ce.oi, r.pe.oi))), bar = (v, col) => `<div class="bar" style="width:70px;display:inline-block;vertical-align:middle"><i style="width:${v / mx * 100}%;background:${col}"></i></div>`;
    const ltp = (o, side) => `<a class="chip qb" data-s="${o.symbol}" data-side="${side}" style="color:var(--info);text-decoration:underline">${nf(o.ltp)}</a>`, ci = r => r.strike < c.spot ? "citm" : "", pi = r => r.strike > c.spot ? "pitm" : "";
    const sc = $("#otab .scroll"), keep = sc ? sc.scrollTop : 0;
    $("#otab").innerHTML = table(["Call OI", "Call chg OI", "Call IV", "Delta", "Gamma", "Theta", "Vega", "Call LTP", "STRIKE", "Put LTP", "Vega", "Theta", "Gamma", "Delta", "Put IV", "Put chg OI", "Put OI"], c.rows.map(r => `<tr class="${r.moneyness === "ATM" ? "atm" : ""}"><td class="${ci(r)}">${bar(r.ce.oi, "#e5565b")} ${ni(r.ce.oi)}</td><td class="${cl(r.ce.chg_oi)} ${ci(r)}">${ni(r.ce.chg_oi)}</td><td class="${ci(r)}">${r.ce.iv}</td><td class="${ci(r)}">${r.ce.delta}</td><td class="${ci(r)}">${r.ce.gamma}</td><td class="${ci(r)}">${r.ce.theta}</td><td class="${ci(r)}">${r.ce.vega}</td><td class="${ci(r)}">${ltp(r.ce, "BUY")}</td><td class="strike">${r.strike}${r.moneyness === "ATM" ? " (ATM)" : ""}</td><td class="${pi(r)}">${ltp(r.pe, "BUY")}</td><td class="${pi(r)}">${r.pe.vega}</td><td class="${pi(r)}">${r.pe.theta}</td><td class="${pi(r)}">${r.pe.gamma}</td><td class="${pi(r)}">${r.pe.delta}</td><td class="${pi(r)}">${r.pe.iv}</td><td class="${cl(r.pe.chg_oi)} ${pi(r)}">${ni(r.pe.chg_oi)}</td><td class="${pi(r)}">${ni(r.pe.oi)} ${bar(r.pe.oi, "#34b27b")}</td></tr>`), { cls: "opt", title: "Option chain " + s, tall: true });
    const sc2 = $("#otab .scroll"); if (sc2) { if (this.first) { const tr = $("#otab tr.atm"); if (tr) sc2.scrollTop = Math.max(0, tr.offsetTop - 160); this.first = false; } else sc2.scrollTop = keep; }
  } };

// ================= Crude inventory (EIA) =================
const LV_TEXT = { "Extremely Bullish": "Actual draw is MUCH larger than forecast (or build much smaller). Strong BUY bias on crude.", "Bullish": "Actual is somewhat more negative (draw) than forecast. Mild BUY bias, prefer pullback entries.",
  "Neutral": "Actual is close to forecast. No edge from this report.", "Bearish": "Actual is somewhat more positive (build) than forecast. Mild SELL bias.", "Extremely Bearish": "Actual build is MUCH larger than forecast. Strong SELL bias on crude." };
Pages.eia = { label: "Crude Inventory (EIA)", prod: "Crude Oil", shown: null,
  init(el) {
    el.innerHTML = `<h2>Crude oil inventory edge</h2><div class="sub">EIA weekly report (Wednesday 10:30 AM US Eastern) compared with forecast, plus TankerTrackers and Kayrros. Data syncs by itself on the release schedule.</div><div id="ehead"></div>
    <div class="grid g2"><div class="card" id="esig"></div><div class="card"><h3>Latest EIA release</h3><div id="elatest"></div></div></div>
    <div class="card" style="margin-top:14px"><div class="row"><h3 style="margin:0 12px 0 0">Actual vs forecast</h3><div><label>Product</label><select id="eprod"></select></div></div><div id="echart"></div></div>
    <div class="grid g2" style="margin-top:14px"><div class="card"><h3>TankerTrackers (latest 2 results)</h3><div id="ettsig"></div><div id="ett"></div></div><div class="card"><h3>Kayrros crude storage reports</h3><div id="ekay"></div></div></div>
    <div class="card" style="margin-top:14px"><h3>Auto-sync schedule</h3><div id="esch"></div></div>`;
    this.ch = ChartBox($("#echart"), { kind: "series", height: 300, type: "bars", types: [["bars", "Bar chart"], ["line", "Line chart"], ["pie", "Pie chart"]], posneg: false });
    $("#eprod").onchange = () => { this.prod = $("#eprod").value; this.draw(); };
  },
  draw() { const e = this.d; if (!e) return; const h = e.history; this.ch.set([toSeries(h.map(x => ({ t: x.date, c: x.items[this.prod].actual })), "Actual (M bbl)", "#f0a030"), toSeries(h.map(x => ({ t: x.date, c: x.items[this.prod].forecast })), "Forecast (M bbl)", "#5aa9e6")], `${this.prod}: weekly change, million barrels (negative = draw)`); },
  async refresh() {
    const e = await api("/api/eia"); this.d = e; const g = e.signal, nx = e.schedule.find(x => x.job === "eia");
    if (!$("#eprod").options.length) { $("#eprod").innerHTML = e.products.map(p => `<option>${p}</option>`).join(""); }
    $("#ehead").innerHTML = `<div class="banner">Now ${esc(e.now_et)} · next EIA release: <b>${esc(nx.when_et)}</b> (${esc(nx.when_ist)}), in ${nx.in_hours} h · mode ${e.mode} <button class="sm" id="esync" style="margin-left:10px">Sync now</button> <span class="hint">${esc((e.log[0] || {}).time || "")} ${esc((e.log[0] || {}).note || "")}</span></div>`;
    $("#esync").onclick = async () => { const r = await api("/api/eia/sync", { body: {} }); toast("Synced: " + Object.values(r.results)[0]); this.refresh(); };
    const sel = this.shown || g.level;
    $("#esig").innerHTML = `<h3>AI recommendation</h3><div class="row" id="elv">${["Extremely Bullish", "Bullish", "Neutral", "Bearish", "Extremely Bearish"].map(l => `<button class="lvbtn" data-l="${l}" style="padding:0;border:0;background:none;${l === sel ? "" : "opacity:.45"}">${lvTag(l, l === g.level)}</button>`).join("")}</div>
    <div class="hint" id="elvt" style="min-height:34px">${esc(LV_TEXT[sel])}${sel !== g.level ? " (not the current reading)" : ""}</div><div class="big" style="font-size:17px">${esc(g.headline)}</div><div class="hint">AI reading: <b>${g.level}</b> · score ${g.score} · confidence ${g.confidence}%</div><ul>${g.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul><div class="banner">${esc(g.action)}</div><div class="hint">${esc(g.rule)}</div>
    <div class="row"><button class="sm cbtn" data-s="CRUDEOIL:CUR">Open MCX crude chart</button><button class="sm good qb" data-s="CRUDEOIL:CUR" data-side="BUY">Buy crude</button><button class="sm bad qb" data-s="CRUDEOIL:CUR" data-side="SELL">Sell crude</button></div>`;
    $$(".lvbtn").forEach(b => b.onclick = () => { this.shown = b.dataset.l; this.refresh(); });
    const col = v => v < 0 ? "down" : v > 0 ? "up" : "";
    $("#elatest").innerHTML = table(["Product", "Actual", "Forecast", "Previous", "Surprise"], Object.entries(e.latest.items).map(([k, v]) => `<tr><td>${k}</td><td class="${col(v.actual)}"><b>${sg(v.actual, 1)}M</b></td><td>${sg(v.forecast, 1)}M</td><td>${v.previous == null ? "-" : sg(v.previous, 1) + "M"}</td><td class="${col(v.surprise)}">${sg(v.surprise, 1)}M</td></tr>`), { noscroll: 1, title: "EIA latest " + e.latest.date }) + `<div class="hint">Report week ${e.latest.date}. Red = draw (negative), green = build (positive).</div>`;
    this.draw();
    const ts0 = e.tankertrackers[0].signal; $("#ettsig").innerHTML = `<div style="margin:4px 0 8px">Latest reading vs previous reading: ${lvTag(ts0.level, true)} <div class="hint">${esc(ts0.text)}</div></div>`;
    $("#ett").innerHTML = table(["Week", "Published", "TankerTrackers est.", "Previous est.", "EIA forecast", "Est. vs forecast", "Sign", "EIA actual", "Read"], e.tankertrackers.map(t => `<tr><td>${t.week}</td><td>${t.published}</td><td class="${col(t.estimate)}">${sg(t.estimate, 1)}M</td><td>${sg(t.previous_estimate, 1)}M</td><td>${sg(t.eia_forecast, 1)}M</td><td class="${col(t.vs_forecast)}">${sg(t.vs_forecast, 1)}M</td><td>${lvTag(t.signal.level)}</td><td class="${col(t.eia_actual)}">${sg(t.eia_actual, 1)}M</td><td class="wrap">${esc(t.read)}</td></tr>`), { noscroll: 1, title: "TankerTrackers" }) + `<div style="margin-top:6px"><a href="${e.tankertrackers_link}" target="_blank" rel="noopener" style="color:var(--info);font-weight:600">TankerTrackers</a> <span class="hint">(opens tankertrackers.com/report/eia)</span></div>`;
    $("#ekay").innerHTML = table(["Week", "US commercial stocks (M)", "Weekly change", "Cushing (M)", "Global floating (M)", "Comment"], e.kayrros.map(k => `<tr><td>${k.week}</td><td>${nf(k.us_commercial_stocks, 1)}</td><td class="${col(k.weekly_change)}">${sg(k.weekly_change, 1)}</td><td>${nf(k.cushing, 1)}</td><td>${nf(k.global_floating_storage, 1)}</td><td class="wrap">${esc(k.comment)}</td></tr>`), { title: "Kayrros" });
    $("#esch").innerHTML = table(["Source", "What", "Next run (ET)", "Next run (IST)", "In hours", "Last run"], e.schedule.map(s => `<tr><td><b>${s.job}</b></td><td class="wrap">${esc(s.what)}</td><td>${s.when_et}</td><td>${s.when_ist}</td><td>${s.in_hours}</td><td>${esc(String(s.last_run).slice(0, 16).replace("T", " "))}</td></tr>`), { noscroll: 1, title: "EIA sync schedule" }) + `<div class="hint">Sources are fetched automatically by a background scheduler; DEMO mode uses simulated numbers, LIVE mode tries the real sites (they may block automated access).</div>`;
  } };


// ---------- Heikin-Ashi smoother settings ----------
function hasmSettings(done, params, onSet) {
  const P = { htf: "D", show_htf: true, t1: "T3", l1: 8, vf1: .82, single: false, t2: "T3", l2: 8, vf2: .82, cur_t1: "T3", cur_l1: 8, cur_single: false, cur_t2: "T3", cur_l2: 8, cur_vf1: .82, cur_vf2: .82, ...(params || JSON.parse(localStorage.getItem("acc-hasm") || "{}")) };
  const MA = ["TRIMA", "VIDYA", "FAMA", "AMA", "HMA", "TEMA", "SMMA", "WMA", "EMA", "SMA", "T3", "DEMA", "ALMA", "LSMA", "DEFAULT"], sel = (id, v) => `<select id="${id}">${MA.map(x => `<option ${x === v ? "selected" : ""}>${x}</option>`).join("")}</select>`, num = (id, v, st = 1) => `<input id="${id}" type="number" step="${st}" value="${v}" style="width:80px">`;
  modal(`<h3>Heikin-Ashi smoother settings</h3><div class="hint">Ported from your Pine v5 script. Current-timeframe smoothed candles + line, and a higher-timeframe smoothed line (previous completed higher-timeframe bar, no repainting).</div>
  <h4>Higher timeframe line</h4><div class="row"><div><label>Higher timeframe</label><select id="hs_htf">${["60m", "240m", "D", "W"].map(x => `<option ${x === P.htf ? "selected" : ""}>${x}</option>`).join("")}</select></div><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_show" ${P.show_htf ? "checked" : ""}> Show HTF line</label><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_single" ${P.single ? "checked" : ""}> Single smooth only</label></div>
  <div class="row"><div><label>1st MA</label>${sel("hs_t1", P.t1)}</div><div><label>Length</label>${num("hs_l1", P.l1)}</div><div><label>T3 factor</label>${num("hs_vf1", P.vf1, .01)}</div><div><label>2nd MA</label>${sel("hs_t2", P.t2)}</div><div><label>Length</label>${num("hs_l2", P.l2)}</div><div><label>T3 factor</label>${num("hs_vf2", P.vf2, .01)}</div></div>
  <h4>Current timeframe candles and line</h4><div class="row"><div><label>1st MA</label>${sel("hs_ct1", P.cur_t1)}</div><div><label>Length</label>${num("hs_cl1", P.cur_l1)}</div><div><label>T3 factor</label>${num("hs_cvf1", P.cur_vf1, .01)}</div><div><label>2nd MA</label>${sel("hs_ct2", P.cur_t2)}</div><div><label>Length</label>${num("hs_cl2", P.cur_l2)}</div><div><label>T3 factor</label>${num("hs_cvf2", P.cur_vf2, .01)}</div><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_csingle" ${P.cur_single ? "checked" : ""}> Single smooth only</label></div>
  <div class="row" style="margin-top:10px"><button class="pri" id="hs_ok">Apply</button><button id="hs_x">Cancel</button></div>`);
  $("#hs_x").onclick = closeModal; $("#hs_ok").onclick = () => { const n = id => +$("#" + id).value; const out = ({ htf: $("#hs_htf").value, show_htf: $("#hs_show").checked, single: $("#hs_single").checked, t1: $("#hs_t1").value, l1: n("hs_l1"), vf1: n("hs_vf1"), t2: $("#hs_t2").value, l2: n("hs_l2"), vf2: n("hs_vf2"), cur_t1: $("#hs_ct1").value, cur_l1: n("hs_cl1"), cur_vf1: n("hs_cvf1"), cur_t2: $("#hs_ct2").value, cur_l2: n("hs_cl2"), cur_vf2: n("hs_cvf2"), cur_single: $("#hs_csingle").checked }); if (onSet) onSet(out); else localStorage.setItem("acc-hasm", JSON.stringify(out)); closeModal(); if (done) done(); };
}

// ---------- Heikin-Ashi smoother settings ----------
function hasmSettings(done, params, onSet) {
  const P = { htf: "D", show_htf: true, t1: "T3", l1: 8, vf1: .82, single: false, t2: "T3", l2: 8, vf2: .82, cur_t1: "T3", cur_l1: 8, cur_single: false, cur_t2: "T3", cur_l2: 8, cur_vf1: .82, cur_vf2: .82, ...(params || JSON.parse(localStorage.getItem("acc-hasm") || "{}")) };
  const MA = ["TRIMA", "VIDYA", "FAMA", "AMA", "HMA", "TEMA", "SMMA", "WMA", "EMA", "SMA", "T3", "DEMA", "ALMA", "LSMA", "DEFAULT"], sel = (id, v) => `<select id="${id}">${MA.map(x => `<option ${x === v ? "selected" : ""}>${x}</option>`).join("")}</select>`, num = (id, v, st = 1) => `<input id="${id}" type="number" step="${st}" value="${v}" style="width:80px">`;
  modal(`<h3>Heikin-Ashi smoother settings</h3><div class="hint">Ported from your Pine v5 script. Current-timeframe smoothed candles + line, and a higher-timeframe smoothed line (previous completed higher-timeframe bar, no repainting).</div>
  <h4>Higher timeframe line</h4><div class="row"><div><label>Higher timeframe</label><select id="hs_htf">${["60m", "240m", "D", "W"].map(x => `<option ${x === P.htf ? "selected" : ""}>${x}</option>`).join("")}</select></div><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_show" ${P.show_htf ? "checked" : ""}> Show HTF line</label><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_single" ${P.single ? "checked" : ""}> Single smooth only</label></div>
  <div class="row"><div><label>1st MA</label>${sel("hs_t1", P.t1)}</div><div><label>Length</label>${num("hs_l1", P.l1)}</div><div><label>T3 factor</label>${num("hs_vf1", P.vf1, .01)}</div><div><label>2nd MA</label>${sel("hs_t2", P.t2)}</div><div><label>Length</label>${num("hs_l2", P.l2)}</div><div><label>T3 factor</label>${num("hs_vf2", P.vf2, .01)}</div></div>
  <h4>Current timeframe candles and line</h4><div class="row"><div><label>1st MA</label>${sel("hs_ct1", P.cur_t1)}</div><div><label>Length</label>${num("hs_cl1", P.cur_l1)}</div><div><label>T3 factor</label>${num("hs_cvf1", P.cur_vf1, .01)}</div><div><label>2nd MA</label>${sel("hs_ct2", P.cur_t2)}</div><div><label>Length</label>${num("hs_cl2", P.cur_l2)}</div><div><label>T3 factor</label>${num("hs_cvf2", P.cur_vf2, .01)}</div><label style="color:var(--text);margin:0 0 6px"><input type="checkbox" id="hs_csingle" ${P.cur_single ? "checked" : ""}> Single smooth only</label></div>
  <div class="row" style="margin-top:10px"><button class="pri" id="hs_ok">Apply</button><button id="hs_x">Cancel</button></div>`);
  $("#hs_x").onclick = closeModal; $("#hs_ok").onclick = () => { const n = id => +$("#" + id).value; const out = ({ htf: $("#hs_htf").value, show_htf: $("#hs_show").checked, single: $("#hs_single").checked, t1: $("#hs_t1").value, l1: n("hs_l1"), vf1: n("hs_vf1"), t2: $("#hs_t2").value, l2: n("hs_l2"), vf2: n("hs_vf2"), cur_t1: $("#hs_ct1").value, cur_l1: n("hs_cl1"), cur_vf1: n("hs_cvf1"), cur_t2: $("#hs_ct2").value, cur_l2: n("hs_cl2"), cur_vf2: n("hs_cvf2"), cur_single: $("#hs_csingle").checked }); if (onSet) onSet(out); else localStorage.setItem("acc-hasm", JSON.stringify(out)); closeModal(); if (done) done(); };
}
