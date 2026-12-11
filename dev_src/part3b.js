// ================= AI Team: one section per agent =================
function blocksHTML(bl) {
  return bl.map(b => {
    if (b.t === "text") return `<p>${esc(b.v)}</p>`;
    if (b.t === "list") return `<ul>${b.v.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
    if (b.t === "kv") return `<div class="kv">${b.items.map(i => `<div><span>${esc(i[0])}</span><b>${esc(i[1])}</b></div>`).join("")}</div>`;
    if (b.t === "score") return `<div style="margin:6px 0"><span class="verdict ${b.verdict === "BULLISH" ? "up" : b.verdict === "BEARISH" ? "down" : "mute"}">${b.verdict}</span> <span class="mute">score ${b.score} · confidence ${b.conf}%</span><div class="bar" style="margin-top:4px"><i style="width:${Math.abs(b.score)}%;background:${b.score >= 0 ? "var(--up)" : "var(--down)"}"></i></div></div>`;
    if (b.t === "table") return table(b.h, b.r.map(r => `<tr>${r.map((c, i) => `<td class="${i && String(c).length > 40 ? "wrap" : ""}">${esc(c)}</td>`).join("")}</tr>`), { empty: "No data right now.", title: "Agent table" });
    return "";
  }).join("");
}
function md(t) {
  const inl = x => esc(x).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>"); let h = "", ul = false, tb = false;
  const close = () => { if (ul) { h += "</ul>"; ul = false; } if (tb) { h += "</tbody></table></div>"; tb = false; } };
  t.split("\n").forEach(l => {
    if (/^\|/.test(l)) { if (/^\|[\s\-|]+\|$/.test(l)) return; const c = l.split("|").slice(1, -1).map(x => x.trim()); if (!tb) { close(); h += `<div class="scroll"><table><thead><tr>${c.map(x => `<th>${inl(x)}</th>`).join("")}</tr></thead><tbody>`; tb = true; } else h += `<tr>${c.map(x => `<td class="wrap">${inl(x)}</td>`).join("")}</tr>`; return; }
    if (/^### /.test(l)) { close(); h += `<h3>${inl(l.slice(4))}</h3>`; } else if (/^## /.test(l)) { close(); h += `<h2>${inl(l.slice(3))}</h2>`; } else if (/^# /.test(l)) { close(); h += `<h2>${inl(l.slice(2))}</h2>`; }
    else if (/^\s*- /.test(l)) { if (tb) close(); if (!ul) { h += "<ul>"; ul = true; } h += `<li>${inl(l.replace(/^\s*- /, ""))}</li>`; } else if (l.trim() === "") { close(); } else { close(); h += `<p>${inl(l)}</p>`; }
  }); close(); return `<div class="mdb">${h}</div>`;
}
async function agentForm(a) {
  const sk = await api("/api/agentkit/skills"), isNew = !a, c = a || { id: "", name: "", tier: 3, mode: "skills", role: "", goal: "", backstory: "", tasks: [], skills: ["technical_trend"], enabled: true, schedule_seconds: 60, focus_symbols: ["NIFTY"], weight: 0, builtin: false };
  const m = modal(`<h3>${isNew ? "New agent" : "Edit agent: " + esc(c.name)} <span class="hint">folder agent_folders/${esc(c.id || "(new)")}</span></h3>${c.builtin ? '<div class="hint">Built-in agent: role text and on/off can be changed. Its logic is fixed code.</div>' : ""}
  <div class="row"><div><label>Name</label><input id="afn" value="${esc(c.name)}" style="width:240px"></div><div><label>Department</label><select id="afd">${[[1, "Dep1 Derivatives & Technical"], [2, "Dep2 News, Tweets & Events"], [3, "Dep3 Sentiment & Order-Flow"], [4, "Dep4 R&D & Learning"]].map(x => `<option value="${x[0]}" ${(c.dep || 3) === x[0] ? "selected" : ""}>${x[1]}</option>`).join("")}</select></div><div><label>Tier</label><select id="aft"><option value="2" ${c.tier === 2 ? "selected" : ""}>2 - Department head</option><option value="3" ${c.tier === 3 ? "selected" : ""}>3 - Specialist bot</option></select></div>
  ${c.builtin ? "" : `<div><label>How it works</label><select id="afm"><option value="skills" ${c.mode !== "code" ? "selected" : ""}>Skills (no code)</option><option value="code" ${c.mode === "code" ? "selected" : ""}>My own Python code</option></select></div>`}
  <label style="margin:0 0 6px;color:var(--text)"><input type="checkbox" id="afe" ${c.enabled ? "checked" : ""}> Enabled</label></div>
  <div class="row"><div style="flex:1"><label>Role</label><input id="afr" value="${esc(c.role)}" style="width:100%"></div></div><div class="row"><div style="flex:1"><label>Goal</label><input id="afg" value="${esc(c.goal)}" style="width:100%"></div></div>
  <div class="row"><div style="flex:1"><label>Backstory / personality (for LLM-based tools)</label><input id="afb" value="${esc(c.backstory)}" style="width:100%"></div></div>
  <label>Tasks (one per line)</label><textarea id="aftk" style="min-height:70px">${esc((c.tasks || []).join("\n"))}</textarea>
  ${c.builtin ? "" : `<div id="afsk"><label style="margin-top:8px">Skills this agent uses</label>${Object.entries(sk).map(([k, v]) => `<label style="display:block;color:var(--text)"><input type="checkbox" class="afs" value="${k}" ${(c.skills || []).includes(k) ? "checked" : ""}> <b>${k}</b> <span class="mute">${esc(v)}</span></label>`).join("")}</div>
  <div id="afcode" style="display:${c.mode === "code" ? "block" : "none"}"><label style="margin-top:8px">Python code (runs on your PC: only use code you trust). Define run(ctx, symbol) returning {"score": -100..100, "reasons": [...]}</label><textarea id="afcd" style="min-height:150px">${esc(c.code || 'def run(ctx, symbol):\n    score, reasons = ctx.skill("technical_trend", symbol)\n    return {"score": score, "reasons": reasons}\n')}</textarea></div>
  <div class="row" style="margin-top:8px"><div><label>Focus symbols (comma separated)</label><input id="aff" value="${esc((c.focus_symbols || []).join(", "))}" style="width:260px"></div><div><label>Runs every (seconds)</label><input id="afi" type="number" value="${c.schedule_seconds || 60}" style="width:90px"></div><div><label>Weight in CEO decision (0 = advice only; tier 2 only)</label><input id="afw" type="number" step="0.1" value="${c.weight || 0}" style="width:90px"></div></div>`}
  <div class="row" style="margin-top:12px"><button class="pri" id="afsave">Save</button><button id="afx">Cancel</button></div>`);
  if ($("#afm")) $("#afm").onchange = () => $("#afcode").style.display = $("#afm").value === "code" ? "block" : "none";
  $("#afx").onclick = closeModal;
  $("#afsave").onclick = async () => {
    const body = { id: c.id || null, name: $("#afn").value.trim(), tier: +$("#aft").value, role: $("#afr").value, goal: $("#afg").value, backstory: $("#afb").value, tasks: $("#aftk").value.split("\n"), enabled: $("#afe").checked, mode: c.mode || "skills", dep: +$("#afd").value };
    if (!body.name) return toast("Give the agent a name", true);
    if (!c.builtin) { body.mode = $("#afm").value; body.skills = $$(".afs:checked").map(x => x.value); body.focus_symbols = $("#aff").value.split(/[\s,]+/).filter(Boolean); body.schedule_seconds = +$("#afi").value || 60; body.weight = +$("#afw").value || 0; if (body.mode === "code") body.code = $("#afcd").value; }
    else { body.skills = c.skills; body.schedule_seconds = c.schedule_seconds; body.focus_symbols = c.focus_symbols; body.weight = c.weight; }
    await api("/api/agentkit/agent", { body }); toast("Agent saved"); closeModal(); Pages.agents.refresh();
  };
}
Pages.agents = { label: "AI Team", sel: "ceo", sym: "NIFTY",
  mode: "boxes",
  init(el) {
    el.innerHTML = `<h2>AI team</h2><div class="sub">Every agent has its own box showing what it is doing right now. Boxes refresh automatically. Open an agent for its full page.</div>
    <div class="tabs" id="amode"><button data-m="boxes">Agent boxes (live tasks)</button><button data-m="detail">Detailed pages</button><button id="adiagb" class="xs" style="margin-left:auto" title="Show or hide the diagram of how the AI team works">Show tree diagram</button></div><div id="adiag" style="display:none"></div><div id="abox"></div>
    <div class="agl" id="adetwrap"><div class="card" id="adir"></div><div id="adet"></div></div>`; this.built = null; this.dir = null;
    $$("#amode button[data-m]").forEach(x => x.onclick = () => { this.mode = x.dataset.m; this.built = null; this.refresh(); });
    $("#adiagb").onclick = async () => { const d = $("#adiag"); if (d.style.display !== "none") { d.style.display = "none"; $("#adiagb").textContent = "Show tree diagram"; return; } d.style.display = ""; $("#adiagb").textContent = "Hide tree diagram"; this.diagram(); };
  },
  async refresh() {
    const dir = await api("/api/agents/directory"); this.dir = dir; $$("#amode button[data-m]").forEach(x => x.classList.toggle("on", x.dataset.m === this.mode)); if ($("#adiag").style.display !== "none") this.diagram();
    $("#abox").style.display = this.mode === "boxes" ? "" : "none"; $("#adetwrap").style.display = this.mode === "boxes" ? "none" : "";
    if (this.mode === "boxes") return this.drawBoxes();
    this.drawDir(); if (this.built !== this.sel) this.buildDetail(); await this.fillDetail();
  },
  async diagram() {
    const g = await api("/api/agents/diagram"), dot = x => `<span class="dot" style="background:${x.ok === true ? "var(--up)" : x.ok === false ? "var(--down)" : "var(--mute)"}"></span>`, bx = (x, c = "") => `<div class="tbox ${c}">${dot(x)}${esc(x.label)}</div>`;
    $("#adiag").innerHTML = `<div class="card treed"><h3>How the AI team works</h3><div class="hint">Bots (bottom) report scores and reasons up to their department head. The CEO weighs the four departments, then the order runs down the execution chain.</div>
    <div class="trow">${bx(g.ceo, "t1")}</div><div class="tvl"></div><div class="trow tdeps">${g.departments.map(d => `<div class="tcol"><div class="tdep">${d.tag} · ${esc(d.name)}</div>${d.head ? bx(d.head, "t2") : ""}<div class="tvl s"></div>${d.bots.map(x => bx(x)).join("")}</div>`).join("")}</div>
    <div class="tflow"><b>After the CEO decides</b>${g.chain.map((c, i) => `<div class="tstep">${i + 1}. ${esc(c)}</div>`).join('<div class="tarr">&#8595;</div>')}</div></div>`;
  },
  drawBoxes() {
    const ago = s => s ? s.slice(11) : "-", deps = [...new Set(this.dir.map(d => d.dep))].sort((a, c) => a - c);
    $("#abox").innerHTML = deps.map(dp => { const m = this.dir.filter(d => d.dep === dp), title = dp === 0 ? "Executive: CEO Decision-Maker" : `${m[0].dep_tag} · ${m[0].dep_name}`; return `<h3 style="margin:16px 0 8px">${esc(title)}</h3><div class="agrid">${m.map(d => {
      const col = d.enabled === false ? "var(--mute)" : d.ok === true ? "var(--up)" : d.ok === false ? "var(--down)" : "var(--mute)", doing = d.enabled === false ? "Switched off" : (d.latest || (d.key === "ceo" ? "Standing by: decides when you press Analyse or when autopilot picks a candidate" : d.msg) || "Starting up...");
      return `<div class="abx ${dp === 0 ? "abx1" : ""}"><div class="abxh"><span class="dot" style="background:${col}"></span><b>${esc(d.label)}</b>${d.is_head && dp ? '<span class="tag amber">Dept head</span>' : ""}<span class="hint" style="margin-left:auto">last run ${ago(d.last)} · ${d.runs || 0} runs</span></div>
      <div class="abxn"><span class="mute">Doing now:</span> ${esc(doing)}</div><div class="hint" style="margin:4px 0"><b>Goal:</b> ${esc(d.goal || "")}</div><ul class="abxt">${(d.tasks || []).slice(0, 4).map(x => `<li>${esc(x)}</li>`).join("")}</ul><div class="row" style="margin:6px 0 0"><button class="sm abo" data-k="${esc(d.key)}">Open details</button></div></div>`; }).join("")}</div>`; }).join("");
    $$(".abo").forEach(x => x.onclick = () => { this.sel = x.dataset.k; this.mode = "detail"; this.built = null; this.refresh(); });
  },
  drawDir() {
    const T = { 1: "Tier 1 - CEO", 2: "Tier 2 - Department heads", 3: "Tier 3 - Specialist bots" }; let html = `<div class="agi ${this.sel === "guide" ? "on" : ""}" data-k="guide" tabindex="0"><b>Roles and how it works</b><small>responsibilities of every agent</small></div><div class="agi ${this.sel === "manage" ? "on" : ""}" data-k="manage" tabindex="0"><b>Manage agents (add / edit)</b><small>each agent has its own folder</small></div><div class="agi ${this.sel === "tree" ? "on" : ""}" data-k="tree"><b>Organisation chart</b><small>how the agents connect</small></div>`;
    [1, 2, 3].forEach(t => { html += `<h3 style="margin:10px 0 4px" class="mute">${T[t]}</h3>` + this.dir.filter(d => d.tier === t).map(d => `<div class="agi ${this.sel === d.key ? "on" : ""}" data-k="${d.key}" tabindex="0"><span class="dot" style="background:${d.ok === true ? "var(--up)" : d.ok === false ? "var(--down)" : "var(--mute)"}"></span> <b>${esc(d.label || d.name)}</b><small>${esc(d.latest || d.msg)}</small></div>`).join(""); });
    $("#adir").innerHTML = html; $$(".agi").forEach(a => { a.onclick = () => { this.sel = a.dataset.k; this.refresh(); }; a.onkeydown = e => { if (e.key === "Enter") a.click(); }; });
  },
  buildDetail() {
    this.built = this.sel; const d = $("#adet");
    if (this.sel === "guide") { d.innerHTML = `<div class="card" id="aguide">Loading...</div>`; api("/api/agents/guide").then(g => $("#aguide").innerHTML = md(g.text)); return; }
    if (this.sel === "manage") { d.innerHTML = `<div class="card"><h3>Agent folders</h3><div class="hint">Every agent lives in <code>agent_folders/&lt;name&gt;/agent.json</code>. Switch agents on/off, edit their role text, or add your own. Custom agents run automatically.</div><div class="row"><button class="pri" id="anew">New agent</button></div><div id="aman"></div></div>`; $("#anew").onclick = () => agentForm(null); return; }
    if (this.sel === "tree") { d.innerHTML = `<div class="card"><h3>Organisation</h3><div class="tree" id="atree"></div></div>`; return; }
    d.innerHTML = `<div class="card"><div id="ahead"></div><div class="row" id="actl" style="margin-top:8px"></div><div id="ares"></div></div><div class="card" style="margin-top:14px"><h3>What it is looking at right now</h3><div id="ablocks"></div></div><div class="card" style="margin-top:14px"><h3>Recent activity</h3><div id="aact"></div></div>`;
    $("#actl").innerHTML = `<div id="asymw"><label>Symbol</label>${symInput("asym", this.sym)}</div><button id="arf" class="sm">Refresh now</button>` + (this.sel === "ceo" ? `<button id="arun" class="pri">Analyse symbol</button><button id="aexec">Analyse and place paper trade</button>` : "");
    $("#asym").onchange = () => { this.sym = $("#asym").value; this.refresh(); }; $("#arf").onclick = () => this.refresh();
    if (this.sel === "ceo") {
      $("#arun").onclick = () => this.ask(false); $("#aexec").onclick = () => this.ask(true);
      $("#ares").insertAdjacentHTML("beforebegin", `<details style="margin-top:8px"><summary>CEO rules and autopilot</summary><div class="row" style="margin-top:8px"><div><label>Minimum score to act</label><input id="r1" type="number" style="width:90px"></div><div><label>Departments that must agree</label><input id="r2" type="number" style="width:90px"></div><div><label>Risk per trade (% capital)</label><input id="r3" type="number" step="0.1" style="width:90px"></div><div><label>Reward : risk</label><input id="r4" type="number" step="0.5" style="width:90px"></div><button id="rsave" class="sm">Save rules</button></div>
      <div class="row"><label style="margin:0;color:var(--text)"><input type="checkbox" id="aon"> Autopilot: CEO places paper trades from scanner candidates</label><div><label>Max trades per day</label><input id="amax" type="number" value="5" style="width:80px"></div><button id="asave" class="sm">Apply</button></div></details>`);
      api("/api/agents/rules").then(r => { $("#r1").value = r.min_score; $("#r2").value = r.min_agree; $("#r3").value = r.risk_per_trade_pct; $("#r4").value = r.rr; });
      api("/api/agents/autopilot").then(a => { $("#aon").checked = a.on; $("#amax").value = a.max_trades; });
      $("#rsave").onclick = async () => { await api("/api/agents/rules", { body: { min_score: +$("#r1").value, min_agree: +$("#r2").value, risk_per_trade_pct: +$("#r3").value, rr: +$("#r4").value } }); toast("Rules saved"); };
      $("#asave").onclick = async () => { await api("/api/agents/autopilot", { body: { on: $("#aon").checked, max_trades: +$("#amax").value } }); toast($("#aon").checked ? "Autopilot ON (paper)" : "Autopilot off"); };
    }
  },
  async fillDetail() {
    if (this.sel === "guide") return;
    if (this.sel === "manage") { const ag = await api("/api/agentkit/agents"); $("#aman").innerHTML = table(["Agent", "Tier", "Type", "Enabled", "Skills / goal", "", ""], ag.map(a => `<tr><td><b>${esc(a.name)}</b><br><span class="hint">agent_folders/${esc(a.id)}</span></td><td>${a.tier}</td><td>${a.builtin ? "Built-in" : "Custom (" + (a.mode || "skills") + ")"}</td><td><input type="checkbox" class="aen" data-i="${esc(a.id)}" ${a.enabled ? "checked" : ""}></td><td class="wrap">${esc(a.builtin ? a.goal : (a.skills || []).join(", ") || "custom code")}</td><td><button class="sm aed" data-i="${esc(a.id)}">Edit</button></td><td>${a.builtin ? "" : `<button class="sm adl" data-i="${esc(a.id)}">Delete</button>`}</td></tr>`), { title: "Agents" });
      this._ag = ag; $$(".aed").forEach(b => b.onclick = async () => agentForm(this._ag.find(x => x.id === b.dataset.i))); $$(".adl").forEach(b => b.onclick = async () => { if (!confirm("Delete this agent and its folder?")) return; await api("/api/agentkit/agent/" + b.dataset.i, { method: "DELETE" }); this.refresh(); });
      $$(".aen").forEach(b => b.onchange = async () => { const a = this._ag.find(x => x.id === b.dataset.i); await api("/api/agentkit/agent", { body: { ...a, enabled: b.checked } }); toast(a.name + (b.checked ? " enabled" : " switched off")); }); return; }
    if (this.sel === "tree") { const t = await api("/api/agents/tree"); const tr = n => { const s = n.status || {}, col = s.ok === true ? "var(--up)" : s.ok === false ? "var(--down)" : "var(--mute)"; return `<li><span class="node t${n.tier}"><span class="dot" style="background:${col}"></span><b>${esc(n.name)}</b><span class="hint">${esc(n.desc || "")}</span></span>${n.children.length ? `<ul>${n.children.map(tr).join("")}</ul>` : ""}</li>`; }; $("#atree").innerHTML = `<ul>${tr(t)}</ul>`; return; }
    const s = await api(`/api/agents/section/${this.sel}?symbol=${encodeURIComponent(this.sym)}`), st = s.status || {};
    $("#ahead").innerHTML = `<h3 style="font-size:17px">${esc(s.name)} <span class="tag">Tier ${s.tier}</span></h3><div class="hint" style="font-size:13.5px">${esc(s.purpose)}</div><div style="margin-top:6px"><span class="dot" style="background:${st.ok === true ? "var(--up)" : st.ok === false ? "var(--down)" : "var(--mute)"}"></span> ${st.ok === true ? "Running OK" : st.ok === false ? "Problem: " + esc(st.msg) : "Not run yet"} <span class="hint">· last run ${esc(st.last || "-")} ${st.ms ? "· " + st.ms + " ms" : ""} · inputs: ${esc(s.inputs)}</span></div>`;
    $("#asymw").style.display = s.needs_symbol ? "" : "none";
    $("#ablocks").innerHTML = blocksHTML(s.blocks);
    $("#aact").innerHTML = table(["Time", "What it did"], s.activity.map(a => `<tr><td>${a.time}</td><td class="wrap">${esc(a.msg)}</td></tr>`), { empty: "No activity yet. It runs automatically in a few seconds.", title: s.name + " activity" });
  },
  async ask(ex) {
    $("#ares").innerHTML = "Thinking..."; const r = await api(`/api/agents/ceo/${encodeURIComponent($("#asym").value)}?execute=${ex}`);
    const col = r.decision === "BUY" ? "up" : r.decision === "SELL" ? "down" : r.decision === "EXIT" ? "warn" : "mute", p = r.plan;
    const heads = Object.entries(r.heads).map(([k, h]) => `<div class="card flat" style="border:1px solid var(--line);margin-top:8px"><b>${esc(h.agent)}</b> <span class="tag ${h.verdict === "BULLISH" ? "green" : h.verdict === "BEARISH" ? "red" : ""}">${h.verdict} ${h.score}</span><ul style="margin:4px 0">${h.reasons.slice(0, 4).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`).join("");
    $("#ares").innerHTML = `<div class="verdict ${col}">${r.decision} <span class="mute" style="font-size:15px">${r.symbol} @ ${nf(r.ltp)} · score ${r.score} · ${r.agree} departments agree</span></div>${r.reasons.map(x => `<div>${esc(x)}</div>`).join("")}${p ? `<div class="kv"><div><span>Quantity</span><b>${ni(p.qty)}</b></div><div><span>Stop</span><b>${nf(p.stop)}</b></div><div><span>Target</span><b>${nf(p.target)}</b></div><div><span>Risk / reward</span><b>${inr(p.risk_amount)} / ${inr(p.reward_amount)}</b></div></div>` : ""}${r.order ? `<div class="banner">Order: ${esc(r.order.status)} ${r.order.fill_price ? "at " + nf(r.order.fill_price) : ""} ${esc(r.order.note || "")}</div>` : ""}${heads}`;
  } };

// ================= News, X posts and Events (one page) =================
Pages.news = { label: "News & Events",
  init(el) { el.innerHTML = `<h2>News, posts and event calendar</h2><div class="sub">Everything that can move the market, in one place.</div><div id="ebanner"></div>
    <div class="card"><h3>Event calendar (India and global)</h3><div class="row"><div><label>Severity</label><select id="esv"><option value="">All</option><option>High</option><option>Medium</option><option>Low</option></select></div><div><label>Region</label><select id="erg"><option value="">All</option><option>India</option><option>US</option><option>OPEC</option></select></div></div><div id="etab"></div></div>
    <div class="card" style="margin-top:14px"><h3>X sentiment monitor</h3><div class="hint" id="xnote"></div><div id="xsum"></div><div class="row" style="margin:8px 0"><div style="flex:1;min-width:260px"><label>Analyse any post (paste text)</label><input id="xtxt" style="width:100%" placeholder="e.g. New tariffs announced on imports..."></div><button id="xan" class="sm">Analyse</button></div><div id="xres"></div><div id="xfeed"></div><div class="row" style="margin:6px 0 0"><button class="sm pri" onclick="show('xmon')">Add / remove handles (X Monitor menu)</button><span class="hint">Default monitor: @realDonaldTrump</span></div></div>
    <div class="grid g2" style="margin-top:14px"><div class="card"><h3>News reader bot</h3><div id="nws"></div></div><div class="card"><h3>X tracker bot: OPEC, governments, regulators, brokers</h3><div id="twt"></div></div></div>`;
    $("#xan").onclick = async () => { const a = await api("/api/x/analyze", { body: { text: $("#xtxt").value } }); $("#xres").innerHTML = `<div class="insb">${lvTag(a.level, true)} <span class="mute">impact ${a.impact}</span> ${a.impacts.map(i => `<span class="tag">${esc(i.asset)}: ${esc(i.level)}</span>`).join("")}<div class="hint">${esc(a.summary)}</div></div>`; }; $("#esv").onchange = $("#erg").onchange = () => this.refresh(); },
  async refresh() {
    const [ev, d, xs] = await Promise.all([api("/api/events"), api("/api/agents/feeds"), api("/api/x")]), n = ev.next_high, sc = v => v > 0 ? `<span class="tag green">positive</span>` : v < 0 ? `<span class="tag red">negative</span>` : `<span class="tag">neutral</span>`;
    $("#ebanner").innerHTML = n ? `<div class="banner">${sev(n.color)}<b>Next high-impact event:</b> ${esc(n.title)} at ${n.datetime} (${n.hours_away > 0 ? "in " + n.hours_away + " h" : "now"}). <b>${n.advice.action}</b>: ${esc(n.advice.text)}</div>` : "";
    const sv = $("#esv").value, rg = $("#erg").value, es = ev.events.filter(e => (!sv || e.severity === sv) && (!rg || e.region === rg));
    $("#etab").innerHTML = table(["Date and time", "Where", "Event", "Severity", "Affects", "Hours away", "What to do"], es.map(e => `<tr><td>${e.datetime}</td><td>${e.region}</td><td class="wrap"><b>${esc(e.title)}</b></td><td>${sev(e.color)}${e.severity}</td><td class="wrap">${esc(e.impact)}</td><td>${e.hours_away}</td><td class="wrap"><span class="tag ${/EXIT|AVOID/.test(e.advice.action) ? "red" : e.advice.action === "NORMAL" ? "" : "amber"}">${e.advice.action}</span> ${esc(e.advice.text)}</td></tr>`), { title: "Event calendar" });
    $("#xnote").textContent = "Source: " + xs.status.note + " · last poll " + (xs.status.last || "-");
    $("#xsum").innerHTML = `<div class="row" style="margin:0 0 6px"><b>Overall</b> ${lvTag(xs.overall.level, true)}${Object.entries(xs.assets).map(([k, v]) => `<span class="tag">${esc(k)}: ${lvTag(v.level)}</span>`).join("")}</div>`;
    $("#xfeed").innerHTML = table(["Time", "Handle", "Post", "Impact", "Equities", "Crude", "Gold", "USD", "Keywords"], xs.feed.slice(0, 15).map(p => `<tr><td>${p.time}</td><td>@${esc(p.handle)}</td><td class="wrap">${esc(p.text)}${p.url ? ` <a href="${esc(p.url)}" target="_blank" rel="noopener" style="color:var(--info)">open</a>` : ""}</td><td>${p.analysis.impact}</td>${p.analysis.impacts.map(i => `<td>${lvTag(i.level)}</td>`).join("")}<td class="wrap">${esc(p.analysis.tags.join(", "))}</td></tr>`), { title: "X monitor feed" });
    $("#nws").innerHTML = table(["Time", "Headline", "Sector", "Tone"], d.news.map(n => `<tr style="${n.important ? "background:var(--raise)" : ""}"><td>${n.time}</td><td class="wrap">${n.important ? "<b>" : ""}${esc(n.headline)} <span class="mute">(${esc(n.source)})</span>${n.important ? "</b>" : ""}</td><td>${n.sector}</td><td>${sc(n.sentiment)}</td></tr>`), { title: "News" });
    $("#twt").innerHTML = table(["Time", "From", "Post", "Tone"], d.tweets.map(n => `<tr style="${n.important ? "background:var(--raise)" : ""}"><td>${n.time}</td><td>${esc(n.handle)}<br><span class="mute">${n.kind}</span></td><td class="wrap">${n.important ? "<b>" : ""}${esc(n.text)}${n.important ? "</b>" : ""}</td><td>${sc(n.sentiment)}</td></tr>`), { title: "X posts" });
  } };

// ================= Global =================
Pages.global = { label: "Commodities & Forex",
  init(el) { el.innerHTML = `<h2>US / global versus Indian commodities and currency</h2><div class="sub">Bot 1 watches US benchmarks, bot 2 watches MCX and NSE currency, bot 3 compares them and reports upward.</div><div class="grid g2"><div class="card"><h3>Bot 1: US commodities, forex, CFDs</h3><div id="us"></div></div><div class="card"><h3>Bot 2: MCX and NSE currency</h3><div id="in"></div></div></div><div class="card" style="margin-top:14px"><h3>Bot 3: cross-market comparator</h3><div id="cmp" class="grid g2"></div></div>`; },
  async refresh() {
    const d = await api("/api/agents/global"), row = q => `<tr><td>${q.symbol}</td><td>${nf(q.ltp)}</td><td class="${cl(q.chg_pct)}">${sg(q.chg_pct)}%</td><td class="${q.trend === "UP" ? "up" : "down"}">${q.trend}</td></tr>`;
    $("#us").innerHTML = table(["Instrument", "Price", "Change", "Hourly trend"], d.us.map(row), { noscroll: 1 }); $("#in").innerHTML = table(["Instrument", "Price", "Change", "Hourly trend"], d.india.map(row), { noscroll: 1 });
    $("#cmp").innerHTML = d.compare.map(c => `<div class="card flat" style="border:1px solid var(--line)"><b>${c.mcx}</b> vs ${c.global_symbol} x USDINR <span class="tag ${c.state === "DIVERGENCE" ? "amber" : c.state === "CONFIRMATION" ? "green" : ""}">${c.state}</span><div class="hint">Distance from normal relationship ${c.zscore} std devs · MCX move ${sg(c.mcx_move_pct)}% · global (in rupees) ${sg(c.global_inr_move_pct)}%</div><div style="margin-top:4px">${esc(c.recommendation)}</div></div>`).join("");
  } };


// ================= Strategies: Sensibull-style options library + builder + algos =================
function thumbSVG(vals, id) {
  const w = 100, h = 44, mn = Math.min(...vals, 0), mx = Math.max(...vals, 0), rg = (mx - mn) || 1, Y = v => 2 + (mx - v) / rg * (h - 4), z = Y(0);
  const pts = vals.map((v, i) => `${(i / (vals.length - 1) * w).toFixed(1)},${Y(v).toFixed(1)}`).join(" ");
  return `<svg class="thumb" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><defs><clipPath id="a${id}"><rect x="0" y="0" width="${w}" height="${z}"/></clipPath><clipPath id="b${id}"><rect x="0" y="${z}" width="${w}" height="${h - z}"/></clipPath></defs>
  <polygon points="0,${z} ${pts} ${w},${z}" fill="#34b27b55" clip-path="url(#a${id})"/><polygon points="0,${z} ${pts} ${w},${z}" fill="#e5565b55" clip-path="url(#b${id})"/><line x1="0" x2="${w}" y1="${z}" y2="${z}" stroke="#8ea0b5" stroke-dasharray="2 2" stroke-width=".6"/><polyline points="${pts}" fill="none" stroke="var(--text)" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg>`;
}
Pages.strategy = { label: "Strategies", tab: "lib", u: "NIFTY", exp: null, lots: 1, view: "All", legs: [], spec: null, lib: null,
  init(el) {
    el.innerHTML = `<h2>Strategies</h2><div class="tabs" id="stabs"><button data-t="lib" class="on">Readymade options strategies</button><button data-t="build">Strategy builder</button><button data-t="algo">Algo strategies and backtest</button><button data-t="run">Running algos</button></div><div id="sbody"></div>`;
    $$("#stabs button").forEach(b => b.onclick = () => this.go(b.dataset.t)); if (pendingAlgo) this.tab = "algo"; this.go(this.tab);
  },
  go(t) { this.tab = t; $$("#stabs button").forEach(b => b.classList.toggle("on", b.dataset.t === t)); const b = $("#sbody"); b.innerHTML = ""; if (t === "lib") this.libInit(b); else if (t === "build") this.buildInit(b); else { AlgoLab.init(b); if (pendingAlgo) { const pa = pendingAlgo; pendingAlgo = null; AlgoLab.setStrategy(pa.strategy, pa.strategy.name); $("#ssym").value = pa.symbol; $("#stf").value = pa.tf; $("#sqty").value = pa.qty || 75; setTimeout(() => AlgoLab.backtest(), 300); } if (t === "run") { $$(".tabs button", b)[3].click(); $$(".tabs button", b).forEach(x => x.style.display = "none"); } } },
  common() { return `<div class="row"><div><label>Underlying (index, stock, commodity or currency)</label>${symInput("su", this.u)}</div><div><label>Expiry</label><select id="sx" style="min-width:140px"></select></div><div><label>Lots</label><input id="sl" type="number" min="1" value="${this.lots}" style="width:70px"></div></div>`; },
  async loadExp() { try { const r = await api("/api/options/expiries/" + encodeURIComponent(this.u)); this.u = r.underlying; $("#sx").innerHTML = r.expiries.map(e => `<option>${e}</option>`).join(""); if (!this.exp || !r.expiries.includes(this.exp)) this.exp = r.expiries[0]; $("#sx").value = this.exp; } catch (e) {} },
  wireCommon(cb) { $("#su").onchange = async () => { this.u = $("#su").value.trim().toUpperCase(); this.exp = null; await this.loadExp(); cb(); }; $("#sx").onchange = () => { this.exp = $("#sx").value; cb(); }; $("#sl").onchange = () => { this.lots = Math.max(1, +$("#sl").value || 1); cb(); }; },
  // ---- library
  async libInit(b) {
    b.innerHTML = `<div class="card">${this.common()}<div class="chips" id="sv"></div><div class="hint">Hover a card to highlight it, click to open it in the builder. Payoff shown is at expiry for 1 lot; green = profit, red = loss.</div></div><div class="grid g3" id="scards" style="margin-top:14px"></div>`;
    await this.loadExp(); this.wireCommon(() => this.libDraw(true)); await this.libDraw(true);
  },
  async libDraw(reload) {
    if (reload || !this.lib) { try { this.lib = await api("/api/options/library?sym=" + encodeURIComponent(this.u)); } catch (e) { return; } }
    const L = this.lib, views = ["All", ...L.views]; $("#sv").innerHTML = views.map(v => `<button class="sm ${v === this.view ? "on" : ""}" data-v="${v}">${v === "All" ? "All (" + L.items.length + ")" : v + " (" + L.items.filter(i => i.view === v).length + ")"}</button>`).join(" "); $$("#sv button").forEach(x => x.onclick = () => { this.view = x.dataset.v; this.libDraw(false); });
    const vc = { Bullish: "green", Bearish: "red", Neutral: "", Volatile: "amber", Hedging: "" };
    $("#scards").innerHTML = L.items.filter(i => this.view === "All" || i.view === this.view).map((i, k) => `<div class="scard" tabindex="0" data-n="${esc(i.name)}"><div style="display:flex;justify-content:space-between;align-items:center"><b>${esc(i.name)}</b><span class="tag ${vc[i.view]}">${i.view}</span></div>${thumbSVG(i.thumb, k)}<div class="hint" style="min-height:34px">${esc(i.desc)}</div><div style="margin-top:4px"><span class="tag">Risk: ${esc(i.risk)}</span><span class="tag">Reward: ${esc(i.reward)}</span><span class="tag">${i.legs} leg${i.legs > 1 ? "s" : ""}</span></div></div>`).join("");
    $$(".scard").forEach(c => { c.onclick = () => this.openBuilder(c.dataset.n); c.onkeydown = e => { if (e.key === "Enter") c.click(); }; });
  },
  async openBuilder(name) { try { const r = await api(`/api/options/build?name=${encodeURIComponent(name)}&sym=${encodeURIComponent(this.u)}&lots=${this.lots}` + (this.exp ? `&expiry=${this.exp}` : "")); this.spec = r; this.legs = r.legs.map(l => ({ ...l, on: true })); this.exp = r.expiry; this.u = r.underlying; this.go("build"); } catch (e) {} },
  // ---- builder
  async buildInit(b) {
    b.innerHTML = `<div class="split"><div class="card">${this.common()}<h3 id="bname">${this.spec ? esc(this.spec.name) : "Custom strategy"}</h3><div class="hint" id="bdesc">${this.spec ? esc(this.spec.desc) : "Add legs below or pick a readymade strategy from the first tab."}</div><div id="blegs"></div>
      <div class="row" style="margin-top:8px"><button id="badd" class="sm">Add leg</button><button id="bclr" class="sm">Clear</button><button id="bgo" class="pri">Place order with risk rules</button></div></div>
      <div class="card"><div id="bmet"></div><div id="bchart"></div><div class="row" style="margin-top:8px"><div style="flex:1"><label>What if the underlying is at (drag):</label><input type="range" id="bsl" style="width:100%"></div><div id="bwhat" class="big" style="min-width:210px"></div></div></div></div>`;
    await this.loadExp(); this.wireCommon(() => { if (this.spec) this.openBuilder(this.spec.name); else this.analyze(); });
    this.pc = ChartBox($("#bchart"), { kind: "series", height: 320, type: "area", posneg: false }); this.drawLegs(); this.analyze();
    $("#badd").onclick = async () => { const st = await this.strikes(); this.legs.push({ on: true, side: "BUY", type: "CE", strike: st.atm, qty: st.lot * this.lots, premium: 0, iv: 0, symbol: "" }); await this.reprice(this.legs.length - 1); this.drawLegs(); this.analyze(); };
    $("#bclr").onclick = () => { this.legs = []; this.spec = null; $("#bname").textContent = "Custom strategy"; this.drawLegs(); this.analyze(); };
    $("#bgo").onclick = () => { const L = this.legs.filter(l => l.on && l.symbol); if (!L.length) return toast("Add at least one leg", true); pendingBasket = { legs: L.map(l => ({ symbol: l.symbol, side: l.side, qty: l.qty, otype: "MKT", price: 0 })), label: (this.spec ? this.spec.name : "Custom") + " " + this.u, underlying: this.u }; show("orders"); };
  },
  async strikes() { if (!this._st || this._st.u !== this.u || this._st.e !== this.exp) { const r = await api(`/api/options/strikes/${encodeURIComponent(this.u)}` + (this.exp ? `?expiry=${this.exp}` : "")); this._st = { ...r, u: this.u, e: this.exp }; } return this._st; },
  async reprice(i) { const l = this.legs[i]; if (l.type === "FUT") { const r = await api("/api/depthcard/" + encodeURIComponent(l.symbol || this.u)); l.premium = r.quote.ltp; return; } const q = await api(`/api/options/legprice?u=${encodeURIComponent(this.u)}&strike=${l.strike}&typ=${l.type}&expiry=${this.exp}`); l.premium = q.ltp; l.iv = q.iv; l.symbol = q.symbol; },
  async drawLegs() {
    const st = await this.strikes();
    $("#blegs").innerHTML = table(["On", "Side", "Type", "Strike", "Lots", "Premium", "Value"], this.legs.map((l, i) => `<tr><td><input type="checkbox" class="lon" data-i="${i}" ${l.on ? "checked" : ""}></td><td><div class="seg"><button class="lsd buy ${l.side === "BUY" ? "on" : ""}" data-i="${i}" data-s="BUY">B</button><button class="lsd sell ${l.side === "SELL" ? "on" : ""}" data-i="${i}" data-s="SELL">S</button></div></td><td>${l.type === "FUT" ? "FUT" : `<select class="lty" data-i="${i}"><option ${l.type === "CE" ? "selected" : ""}>CE</option><option ${l.type === "PE" ? "selected" : ""}>PE</option></select>`}</td><td>${l.type === "FUT" ? "-" : `<select class="lst" data-i="${i}">${st.strikes.map(s => `<option ${s === l.strike ? "selected" : ""}>${s}</option>`).join("")}</select>`}</td><td><input class="lq" data-i="${i}" type="number" min="1" value="${Math.max(1, Math.round(l.qty / st.lot))}" style="width:60px"></td><td><input class="lp" data-i="${i}" type="number" step="0.05" value="${l.premium}" style="width:90px"></td><td>${inr((l.side === "BUY" ? -1 : 1) * l.premium * l.qty)}</td></tr>`), { noscroll: 1, empty: "No legs yet.", title: "Strategy legs" });
    $$(".lon").forEach(e => e.onchange = () => { this.legs[+e.dataset.i].on = e.checked; this.analyze(); });
    $$(".lsd").forEach(e => e.onclick = () => { this.legs[+e.dataset.i].side = e.dataset.s; this.drawLegs(); this.analyze(); });
    $$(".lty").forEach(e => e.onchange = async () => { this.legs[+e.dataset.i].type = e.value; await this.reprice(+e.dataset.i); this.drawLegs(); this.analyze(); });
    $$(".lst").forEach(e => e.onchange = async () => { this.legs[+e.dataset.i].strike = +e.value; await this.reprice(+e.dataset.i); this.drawLegs(); this.analyze(); });
    $$(".lq").forEach(e => e.onchange = () => { this.legs[+e.dataset.i].qty = Math.max(1, +e.value) * st.lot; this.drawLegs(); this.analyze(); });
    $$(".lp").forEach(e => e.onchange = () => { this.legs[+e.dataset.i].premium = +e.value; this.drawLegs(); this.analyze(); });
  },
  async analyze() {
    const L = this.legs.filter(l => l.on); if (!L.length) { $("#bmet").innerHTML = '<div class="mute">Add legs to see the payoff.</div>'; this.pc && this.pc.set([]); return; }
    let a; try { a = await api("/api/options/analyze", { body: { legs: L, underlying: this.u, expiry: this.exp } }); } catch (e) { return; } this.an = a;
    const m = (k, v, c) => `<div><span>${k}</span><b class="${c || ""}">${v}</b></div>`, mm = v => typeof v === "string" ? v : inr(v);
    $("#bmet").innerHTML = `<div class="kv">${m("Max profit", mm(a.max_profit), "up")}${m("Max loss", mm(a.max_loss), "down")}${m("Breakevens", a.breakevens.map(x => nf(x, 0)).join(", ") || "-")}${m("Probability of profit", a.pop + "%")}${m(a.net_type, inr(Math.abs(a.net_premium)))}${m("Margin (estimate)", inr(a.margin_est))}${m("Risk : reward", a.risk_reward ?? "-")}${m("Days to expiry", a.days)}</div><div class="kv">${m("Net delta", nf(a.greeks.delta, 1))}${m("Net gamma", nf(a.greeks.gamma, 4))}${m("Net theta / day", inr(a.greeks.theta))}${m("Net vega", inr(a.greeks.vega))}</div>`;
    this.pc.set([toSeries(a.payoff.map(p => ({ t: nf(p.spot, 0), c: p.pnl })), "At expiry", "#f0a030"), toSeries(a.today.map(p => ({ t: nf(p.spot, 0), c: p.pnl })), "Today (T+0)", "#5aa9e6")], `${this.u} spot ${nf(a.spot)} · expiry ${a.expiry}`);
    const sl = $("#bsl"); sl.min = 0; sl.max = a.payoff.length - 1; if (this.si == null || this.si > a.payoff.length - 1) this.si = Math.round(a.payoff.length / 2); sl.value = this.si; const upd = () => { this.si = +sl.value; const e = a.payoff[this.si], t0 = a.today[this.si]; $("#bwhat").innerHTML = `${nf(e.spot, 0)}<br><span class="${cl(e.pnl)}" style="font-size:14px">Expiry ${inr(e.pnl)}</span> <span class="${cl(t0.pnl)}" style="font-size:14px">Today ${inr(t0.pnl)}</span>`; }; sl.oninput = upd; upd();
  },
  refresh() { if (this.tab === "algo" || this.tab === "run") AlgoLab.refresh(); } };

// ================= Strategy =================
const AlgoLab = { cur: null,
  init(el) {
    el.innerHTML = `<div class="tabs"><button class="on" data-t="eng">Write in plain English</button><button data-t="pine">Paste TradingView Pine Script</button><button data-t="pre">Ready-made algo strategies</button><button data-t="dep">Running on paper</button></div>
    <div id="sA"></div><div class="card" id="runbox" style="margin-top:14px"><h3>Test the strategy</h3><div class="row"><div><label>Symbol</label>${symInput("ssym", "SBIN")}</div><div><label>Timeframe</label>${tfSel("stf")}</div><div><label>Quantity</label><input id="sqty" type="number" value="100" style="width:90px"></div><div><label>Stop loss %</label><input id="ssl" type="number" step="0.1" style="width:80px"></div><div><label>Target %</label><input id="stp" type="number" step="0.1" style="width:80px"></div><label style="margin:0 0 6px"><input type="checkbox" id="sintra" checked> Close at end of day</label><button id="sbt" class="pri">Run backtest</button><button id="sdep">Run on paper (live market)</button></div><div id="curst" class="hint">No strategy chosen yet.</div><div id="bt"></div></div>`;
    this.tab("eng"); $$(".tabs button", el).forEach(b => b.onclick = () => { $$(".tabs button", el).forEach(x => x.classList.remove("on")); b.classList.add("on"); this.tab(b.dataset.t); });
    $("#sbt").onclick = () => this.backtest(); $("#sdep").onclick = () => this.deploy();
    this.eq = null;
  },
  setStrategy(st, name) { this.cur = st; this.name = name || "My strategy"; $("#ssl").value = st.stop_pct || ""; $("#stp").value = st.target_pct || ""; $("#curst").innerHTML = `<b>${esc(this.name)}</b><br>` + ["long_entry", "long_exit", "short_entry", "short_exit"].filter(k => st[k]).map(k => `<code>${k.replace("_", " ")}: ${esc(st[k])}</code>`).join("<br>"); },
  tab(t) {
    const A = $("#sA"); $("#runbox").style.display = t === "dep" ? "none" : "";
    if (t === "eng") { A.innerHTML = `<div class="card"><label>Describe your strategy</label><textarea id="etxt">Buy when RSI(14) below 35. Sell when RSI above 55. Stop loss 1% and target 2%.</textarea><div class="hint">Understands: RSI above/below, SMA/EMA crosses, price above/below SMA/EMA or VWAP, breaks the 20 bar high/low, opening range breakout, volume at least 3x average, stop loss %, target %. Use "short when" and "cover when" for short trades.</div><div class="row" style="margin-top:8px"><button id="eparse" class="pri">Turn into rules</button></div><div id="eres"></div></div>`;
      $("#eparse").onclick = async () => { const r = await api("/api/strategy/english", { body: { text: $("#etxt").value } }); $("#eres").innerHTML = `<ul>${r.explanation.map(x => `<li>${esc(x)}</li>`).join("")}</ul>${r.unparsed.length ? `<div class="banner">I could not understand: ${r.unparsed.map(esc).join("; ")}</div>` : ""}`; this.setStrategy(r.strategy, "English strategy"); }; }
    if (t === "pine") { A.innerHTML = `<div class="card"><label>Paste your Pine Script (simple strategies: indicators, if condition + strategy.entry / strategy.close)</label><textarea id="ptxt" style="min-height:200px">//@version=5\nstrategy("EMA cross")\nfast = ta.ema(close, 9)\nslow = ta.ema(close, 21)\nlongCond = ta.crossover(fast, slow)\nshortCond = ta.crossunder(fast, slow)\nif longCond\n    strategy.entry("Long", strategy.long)\nif shortCond\n    strategy.close("Long")</textarea><div class="row" style="margin-top:8px"><button id="pparse" class="pri">Import</button></div><div id="pres"></div></div>`;
      $("#pparse").onclick = async () => { const r = await api("/api/strategy/pine", { body: { code: $("#ptxt").value } }); $("#pres").innerHTML = r.warnings.length ? `<div class="banner">${r.warnings.map(esc).join("<br>")}</div>` : `<div class="ok">Imported.</div>`; this.setStrategy(r.strategy, r.strategy.name); }; }
    if (t === "pre") api("/api/strategy/prebuilt").then(p => { A.innerHTML = `<div class="grid g3">${Object.entries(p).map(([k, v]) => `<div class="card"><b>${esc(k)}</b><div class="hint" style="margin:6px 0">${["long_entry", "short_entry"].filter(x => v[x]).map(x => x.replace("_", " ") + ": " + esc(v[x])).join("<br>")}<br>stop ${v.stop_pct}% · target ${v.target_pct}%</div><button class="sm usep" data-k="${esc(k)}">Use this</button></div>`).join("")}</div>`; $$(".usep").forEach(b => b.onclick = () => { this.setStrategy(p[b.dataset.k], b.dataset.k); toast("Selected. Press Run backtest below."); window.scrollTo(0, document.body.scrollHeight); $("#main").scrollTop = 1e5; }); });
    if (t === "dep") { A.innerHTML = `<div class="card"><h3>Strategies running on paper</h3><div id="dep"></div></div>`; this.depRefresh(); }
    this.t = t;
  },
  async depRefresh() { const d = await api("/api/strategy/deployed"); $("#dep").innerHTML = table(["#", "Name", "Symbol", "Timeframe", "Qty", "Position", "Recent log", ""], d.map(x => `<tr><td>${x.id}</td><td>${esc(x.name)}</td><td>${x.symbol}</td><td>${x.tf}</td><td>${x.qty}</td><td>${x.pos}</td><td class="wrap">${x.log.slice(-3).map(esc).join("<br>")}</td><td><button class="sm rm" data-i="${x.id}">Stop</button></td></tr>`), { empty: "Nothing running. Build a strategy above and press Run on paper." }); $$(".rm").forEach(b => b.onclick = async () => { await api("/api/strategy/deployed/" + b.dataset.i, { method: "DELETE" }); this.depRefresh(); }); },
  async backtest() {
    if (!this.cur) return toast("Choose or write a strategy first", true);
    const r = await api("/api/strategy/backtest", { body: { symbol: $("#ssym").value, tf: $("#stf").value, strategy: this.cur, qty: +$("#sqty").value, stop_pct: $("#ssl").value === "" ? null : +$("#ssl").value, target_pct: $("#stp").value === "" ? null : +$("#stp").value, intraday: $("#sintra").checked } });
    if (r.error) return $("#bt").innerHTML = `<div class="banner">${esc(r.error)}</div>`;
    const m = r.metrics, mt = (k, v, c) => `<div class="metric"><span>${k}</span><b class="${c || ""}">${v}</b></div>`;
    $("#bt").innerHTML = `<div class="grid g4" style="margin:10px 0">${mt("Total profit / loss", inr(m.total_pnl), cl(m.total_pnl))}${mt("Trades", m.trades)}${mt("Win rate", m.win_rate + "%")}${mt("Profit factor", m.profit_factor ?? "-")}${mt("Average win", inr(m.avg_win))}${mt("Average loss", inr(m.avg_loss))}${mt("Worst drawdown", inr(m.max_drawdown), "down")}${mt("Just holding", inr(m.buy_hold), cl(m.buy_hold))}</div><div id="eqc"></div><h3 style="margin-top:12px">Trades</h3>${table(["Entered", "Exited", "Side", "Entry", "Exit", "Profit / loss", "Why exited"], r.trades.slice(-60).reverse().map(t => `<tr><td>${t.entry_t.replace("T", " ").slice(5, 16)}</td><td>${t.exit_t.replace("T", " ").slice(5, 16)}</td><td>${t.dir}</td><td>${nf(t.entry)}</td><td>${nf(t.exit)}</td><td class="${cl(t.pnl)}">${nf(t.pnl)}</td><td>${t.reason}</td></tr>`))}<div class="hint">Backtest uses the simulated demo market. It shows how the rules behave, not how real markets will pay.</div>`;
    ChartBox($("#eqc"), { kind: "series", height: 240, type: "area" }).set([toSeries(r.equity.map(e => ({ t: e.t, c: e.v })), "Profit/loss", "#f0a030")], "Cumulative profit and loss");
  },
  async deploy() { if (!this.cur) return toast("Choose or write a strategy first", true); const r = await api("/api/strategy/deploy", { body: { symbol: $("#ssym").value, tf: $("#stf").value, strategy: this.cur, qty: +$("#sqty").value, name: this.name } }); toast(`Running on paper as #${r.id}. Orders obey the risk limits.`); },
  refresh() { if (this.t === "dep") this.depRefresh(); } };
