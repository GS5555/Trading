# SYSTEM MASTER BRIEF: Algo Command Center
*(Give this file to any AI first. It explains the whole system, the owner's requirements, the code layout, how every part works, how to change it safely, and what is still unverified. Generated from the real code: routes, tables, agents and files below are exact.)*

Current version: **v0.6** (build date in `README.txt`). Location of this file: `algo_command_center/SYSTEM_MASTER_BRIEF.md` (project root, next to `run.py`).

---
## 0. How an AI should use this file (read first)
1. Read sections 1, 2 and 15 before doing anything. They define the owner, the working rules and the delivery format.
2. Do NOT ask the owner to re-upload the whole project. Ask only for the specific files named in section 14 (the "which files for which task" table).
3. Deliver **changes only** (patch blocks with exact file path, the line to find, the lines to put there), unless the owner asks for a full file. Prefer editing `dev_src/*` parts for UI work (never hand-edit the generated `frontend/index.html`).
4. Keep the installation unchanged: no new software or Python packages unless unavoidable; if one is added, update `requirements.txt` and `setup.bat` and say so in one line.
5. Be honest: everything not tested against a real broker or the real internet is marked *untested*. Demo data is simulated and must stay labelled.
6. Keep answers short. The owner is on a free plan with a small token budget: no long explanations, no re-explaining what exists.

---
## 1. Owner and working style (non-sensitive summary)
- Indian retail trader (options, futures, commodities, currency: NSE / BSE / MCX / CDS). Non-technical: explain in plain steps, Windows only, double-click `.bat` files.
- Wants a **trader-friendly terminal** with AI "departments" that research, advise and (on paper first) trade with reasons logged.
- Brokers: **Flattrade** (free API) first, **Fyers** added in v0.6. Other brokers (ICICI Direct, Dhan, Zerodha) are reserved slots only. **No static IP available yet**, so: build and test in DEMO / paper mode, backtest, then go live later. (To my understanding market-data calls do not need the static IP; order placement does. Verify with each broker.)
- Preferences stated over time: simple UI, dark/light mode, collapsible menu, big charts, TradingView-like tools, downloads (Excel / PDF / TXT) from every table, plain-language logs, **changes-only patches with exact paths and no explanations**, no new software, settings saved once (credentials must survive restarts and page refresh).
- Token constraint: free plan. New chat per task, share only the files needed.

---
## 2. Requirements history (everything the owner asked for, by version)
### v0.1 (base)
Broker abstraction (Flattrade first; ICICI/FYERS/Dhan/Zerodha slots) + segment routing per account; multi-agent tree (CEO, 4 department heads, specialist bots) with plain-language mistake journal; watchlists (custom + sector/segment/futures, auto-rolling current/next/next-next months, formula columns, buy/sell imbalance filter 100/300/500 %, trigger history); multi-timeframe spread charts; strategy builder (plain English, Pine import, ready-made, backtest, paper); analytics + report builder (Excel primary, TXT, PDF); copy trading with profit-share commission; dark/light UI with Stop / Restart; `.bat` scripts; local data vault (1-minute OHLC, Bhavcopy).
### v0.2
Heikin-Ashi chart type; indicators; OI support/resistance on charts (OI-profile idea); big chart beside watchlist; depth hover popup (depth + previous day OHLC + today O/H/L); import symbols from API and from files, no symbol limit; folding menu; coloured light-mode menu; option chain with distinct strike column and row lines; derivatives list by exchange; spread opportunity finder (F1-F2, F2-F3, F1-F3, F1-Spot, F2-Spot); news + X posts + events on one page; one AI page per agent; Sensibull-style option strategy library (43) + builder with payoff/POP/Greeks; advanced orders (GTT, SL, trailing SL/profit, profit booking, target, underlying-price exits); download on every table; OHLC export; trader-friendly extras (Ctrl+K search, P&L badge, quick order, position-size calculator).
### v0.3
Module 1 crude inventory edge (EIA actual vs forecast, TankerTrackers link, Kayrros, auto-sync scheduler, five-level AI signal, Bar/Line/Pie chart); Module 2 Chart Studio (1-8 charts, full screen, watchlist sidebar, crosshair, drawings), full option chain (all strikes), per-chart Stock Insight bot; Module 3 agent folders (`agent_folders/`), add agents manually, auto-start (Task Scheduler/PM2/systemd), roles documented (`AGENTS_GUIDE.md`); Module 4 trade log with AI reasoning, Telegram/Email/WhatsApp alerts, X monitor (default @realDonaldTrump + custom handles).
### v0.4
Analytics & Probabilities: tag every logged trade with 1H SMA9/SMA20/RSI14 at the exact timestamp; profit-target hit-rate matrix (+20/+50/+100/+200 points) by indicator condition (Pandas); bar chart, RSI>50 vs <50 win/loss pie, SMA x RSI heatmap; Recommended Algo Rules; React + Recharts version in `analytics_react/`.
### v0.5
Slide toggle for the Chart Studio watchlist; 53 drawing tools; pivot points (Standard, Fibonacci, Woodie, Classic, Camarilla, DeMark); AI Team agent boxes; TankerTrackers sentiment sign; X Monitor as its own menu page; hide/show symbol box in watchlists; screens dropdown visible in full screen.
### v0.6
Yahoo Finance data for symbols Indian brokers lack (USOIL, WTIOIL, BRENTOIL, XAUUSD, XAGUSD, USDX, GBPUSD, EURUSD, crypto, indices) usable in charts/watchlists/backtests/paper trading; Fyers API v3 adapter and saved broker logins (once, token reused all day, survives restarts); Trade Guard (profit-lock ladder such as "profit Rs 10,000 -> SL to entry +100 points", break-even/cost-to-cost, last-2/3-candle stop, trailing, in points / % / rupees) and entry/SL/target lines drawn on the chart with **drag to modify**; Strategy Studio (plain English -> editable strategy -> backtest with full trade details and trades plotted on the chart -> paper run, optional AI check); Heikin-Ashi Smoother indicator (owner's Pine v5 script ported); TradingView-style icon bar for drawing tools with a small hide/show button; Agent-N / DepN names, department boxes and a tree diagram shown on click; Algo Trading Guide page.
### Standing requirements (apply to everything)
Demo-first; labelled simulated data; risk limits are plain code that no agent can override; every trade attempt logged with reasoning; changes delivered as patches; nothing new to install without being told.

---
## 3. What the system is (one paragraph)
A local web application (Python FastAPI backend + a single-page UI served from `frontend/index.html`) started by `start.bat` and opened at `http://localhost:8000`. It simulates the Indian market (or uses Yahoo/Fyers/Flattrade data), lets the owner chart, scan, research with AI "departments", build and backtest strategies, place paper trades with advanced protection rules, and log/alert everything. Live broker trading is wired but untested and needs a static IP.

---
## 4. Runtime architecture
Single Python process (`run.py` -> uvicorn -> `app.main:app`). On startup `app/core.py:Ctx` builds the shared objects and starts background threads:
| Thread | Cadence | Job |
|---|---|---|
| `Ctx.loop` | 1 s | `Market.step()` (advance simulated time), `Router.tick()` (fill pending paper orders), `Watchlists.scan()` (imbalance action list), `LiveRunner.tick()`, `Brain.autopilot_tick()`, `Smart.tick()` (SL/targets/guards/GTT), `StudioRunner.tick()`, risk watch (max daily loss closes positions) |
| `Ctx.heart` | 25 s | `Brain.heartbeat()` runs every bot so each agent page shows live activity; `Kit.tick()` runs custom agents |
| `Ctx.extloop` | 2 s check | refreshes Yahoo (every 15 s) / Fyers / Flattrade (every 4 s) instruments |
| `EIA.start` | 30 s check | EIA / TankerTrackers / Kayrros scheduled sync (US Eastern schedule) |
Objects on `Ctx`: `market`, `router`, `copy`, `watch`, `runner`, `brain`, `smart`, `eia`, `xmon`, `studio`.
Frontend polls the API every 2.5 s (`tick()`), no websockets.

---
## 5. Market model and symbol conventions
- **DEMO mode (default, `MODE=DEMO`)**: `app/market.py` simulates ~100 instruments with a **virtual clock**: sessions 09:15-15:30 IST (375 one-minute candles/day), 10 days of history generated at start, `DEMO_SPEED=6` (one market minute per 10 real seconds). Drivers (equities, indices, global `*_SIM`) do random walks; MCX, currency and futures are *derived* from parents (so MCX crude follows `WTI_SIM x USDINR_G` with occasional divergence shocks). Regimes (pump / spoof wall / circuit) are injected to create scanner signals. Candles are lists `[datetime, o, h, l, c, v, oi]`; `candles_tf(sym, tf, limit)` resamples (buckets anchored at 09:15; `1D` by date).
- **Symbol tokens**: plain `RELIANCE`; futures auto-rolling `NIFTY:CUR | :NEXT | :NEXT2` (resolved by `Market.resolve`) or explicit `NIFTY26DECFUT`; options `NIFTY01DEC2624500CE` (underlying + ddMONyy + strike + CE/PE; registered lazily, priced by Black-Scholes with IV smile in `options.py`); simulated globals renamed `WTI_SIM, BRENT_SIM, XAUUSD_SIM, XAGUSD_SIM, EURUSD_SIM, GBPUSD_SIM, SPX_SIM`, `USDINR_G, NATGAS_US, COPPER_US` (drive MCX/CDS); **external real-data tokens**: Yahoo aliases (`USOIL, WTIOIL, BRENTOIL, XAUUSD, XAGUSD, USDX/DXY, EURUSD, GBPUSD, BTCUSD, ETHUSD, SPX500, NAS100 ...` or raw tickers `CL=F`, `AAPL`, `YF:^GSPC`), `FYERS:NSE:SBIN-EQ`, `FLAT:NSE:SBIN-EQ`. External instruments are `kind="GLOBAL"`, `segment="GLOBAL"`, are **not** in `Market.order`, can be paper traded, and are rejected in LIVE mode (not tradable at Indian brokers).
- `Market.ensure(name)` creates a simulated stock on demand (watchlists have no symbol limit). `register_ext()` pulls history (Yahoo 1m x 7d + daily 2y) and `refresh_ext()` merges live candles.
- Lot sizes, expiry rules and Bhavcopy are demo values (NSE monthly = last Tuesday; MCX ~19th; index weekly = Tuesday).

---
## 6. Backend module reference (`app/`)
- `main.py` all endpoints (list in section 9) + serves `frontend/index.html`. `core.py` wiring/threads. `config.py` `.env` loader, `VAULT` path, `load_json/save_json`. `store.py` SQLite helpers (`add_journal`, `add_decision`, `next_order_id`, `CLOSES`).
- `market.py` simulation + ext instruments + option instruments + `day_ohlc`, `quote`, `depth`, `buildup`, `candles_tf`, `daily_volumes`, `latest_bhav`.
- `extfeed.py` providers: Yahoo (`yahoo_get`, `parse_yahoo`, `yahoo_search`), Fyers (`fyers_history`, `fyers_quote`), Flattrade (`flattrade_history`, `flattrade_quote`), `ALIASES`, `is_ext_token`, `split`, `history`, `recent`. Written from public docs; **Yahoo/Fyers/Flattrade untested live**.
- `credentials.py` saved broker details `data_vault/credentials.json` (base64-obfuscated, not encrypted), `save`, `get`, `save_token`, `token` (valid for the same calendar day), `masked`. Fyers can renew via refresh token + PIN.
- `brokers/base.py` adapter contract; `demo.py` paper broker (ledger, fills, positions, per-account JSON, tags SMA/RSI at entry, MFE/MAE at exit); `flattrade.py` (OAuth request-code flow, REST calls, websocket with heartbeat); `fyers.py` (API v3: generate-authcode, validate-authcode, refresh, orders/sync, positions, funds, quotes/history/depth); `stubs.py` (ICICI, Dhan, Zerodha slots); `router.py` (**Router**: account/segment routing with backup account, **RiskGuard** (kill switch, max order value, max daily loss, max open positions, orders/sec), `place()` logs every attempt to `trade_log` with reasoning + tags and sends alerts; `close_all`; `reason` override).
- `copytrade.py` master -> child paper accounts with multiplier, per-user P&L, commission.
- `smart.py` **Smart orders and GTT**: groups of legs with rules; price levels `levels{sl,tp}` for the first leg; `_guard()` = break-even, profit-lock ladder, last-N-candle stop, exit when level touched; P&L-based trailing SL/profit/profit-booking; underlying-price exits; `set_levels()` (used by chart drag); GTT single/OCO persisted in `data_vault/smart_orders.json`.
- `watchlist.py` watchlists, safe Excel-style formula evaluator (AST), action-list filter + trigger history, `spread()` for A-B charts. `spreads.py` calendar/basis opportunity finder (z-score of spread %, annualised carry vs fair carry).
- `options.py` chain (default +/-40 strikes), Black-Scholes, IV smile, `oi_profile` (support/resistance), expiries, `quote_option`. `optlib.py` 43 strategies (Bullish/Bearish/Neutral/Volatile/Hedging), `build`, `analyze` (payoff, T+0, POP, breakevens, Greeks, margin estimate).
- `strategy.py` older rule DSL (series class `S`, English parser, Pine importer for simple scripts, prebuilt algos, `backtest`, `LiveRunner`). `studio.py` **Strategy Studio** (section 8.4). `hasmooth.py` Heikin-Ashi smoother port. `indicators.py` small toolkit.
- `agents.py` bots, heads, CEO, learning bot, stock insight, `directory/section/diagram`, numbering (`NUM`, `DEPT`, `HEADS`). `agentkit.py` agent folders, skills library, custom agents (skills or code mode), `Kit`. `feeds.py` simulated news/X/events and event advice. `eia.py` crude inventory module. `xmonitor.py` X monitor (demo posts clearly labelled SIMULATED SAMPLE). `notify.py` Telegram/Email/WhatsApp (untested). `analytics.py` Pandas analytics (tagging, hit-rate matrix, Wilson bounds, heatmap, rules). `reports.py` exports (xlsx/csv/txt/pdf, OHLC export, config export/import). `catalog.py` instrument master (demo) + live scrip-master hook.

---
## 7. Data stored on the owner's PC (`data_vault/`, never ship real contents)
Files: `command_center.db` (SQLite), `credentials.json`, `routing.json`, `risk.json`, `watchlists.json`, `copy_users.json`, `smart_orders.json`, `paper_<ACCOUNT>.json`, `agent_rules.json`, `eia_state.json`, `x_handles.json`, `notify.json`, `strategies/*.json` (Strategy Studio), `ohlc_1m/*.csv`, `bhavcopy/*.csv`, `reports/`, `exports/`, `backups/`, `tokens/`. Other folders: `agent_folders/<agent>/agent.json` (+ README, optional `agent.py`).
SQLite tables:
- **journal**: id INTEGER PRIMARY KEY, ts TEXT, bot TEXT, what_happened TEXT, why TEXT, fix TEXT
- **orders**: id INTEGER PRIMARY KEY, ts TEXT, account TEXT, symbol TEXT, side TEXT, qty INTEGER,
  price REAL, otype TEXT, status TEXT, fill_price REAL, tag TEXT, broker TEXT
- **trades**: id INTEGER PRIMARY KEY, ts TEXT, account TEXT, symbol TEXT, side TEXT, qty INTEGER,
  entry REAL, exit REAL, pnl REAL, strategy TEXT
- **trade_log**: id INTEGER PRIMARY KEY, ts TEXT, order_id INTEGER, account TEXT, broker TEXT, symbol TEXT, side TEXT, qty INTEGER, otype TEXT,
  price REAL, status TEXT, fill_price REAL, entry_price REAL, exit_price REAL, pnl REAL, source TEXT, reasoning TEXT, note TEXT, decision_id INTEGER
- **notifications**: id INTEGER PRIMARY KEY, ts TEXT, channel TEXT, status TEXT, message TEXT, error TEXT
- **decisions**: id INTEGER PRIMARY KEY, ts TEXT, symbol TEXT, decision TEXT, detail TEXT

Columns added at startup by `ALTER TABLE` (see `app/store.py`): `orders.product, orders.validity`; `trade_log.vt, tag_close, tag_sma9, tag_sma20, tag_rsi14, tag_tf`; `trades.entry_vt, exit_vt, tag_close, tag_sma9, tag_sma20, tag_rsi14, mfe, mae`.

---
## 8. Key mechanisms in detail
### 8.1 AI team (all rule-based, no LLM needed)
Every report = score -100..+100 + confidence + reasons. Agents:
| Agent | Key | Department | Role | Name |
|---|---|---|---|---|
| Agent-1 | ceo | Executive (CEO) (Dep0) | Head | CEO Decision-Maker Agent |
| Agent-2 | tech | Derivatives & Technical Analysis (Dep1) | Head | Derivatives & Technical Analysis Head |
| Agent-3 | scanner | Derivatives & Technical Analysis (Dep1) | Bot | Stock & Options Scanner Agent |
| Agent-4 | strike | Derivatives & Technical Analysis (Dep1) | Bot | Option Chain & Greeks Strike-Selector |
| Agent-5 | stockbot | Derivatives & Technical Analysis (Dep1) | Bot | Stock Insight Bot (one per chart) |
| Agent-6 | newshead | News, Tweets & Events (Dep2) | Head | News, Tweets & Event Intelligence Head |
| Agent-7 | news | News, Tweets & Events (Dep2) | Bot | News Reader Bot |
| Agent-8 | tweets | News, Tweets & Events (Dep2) | Bot | X & Institutional Tracker Bot |
| Agent-9 | events | News, Tweets & Events (Dep2) | Bot | International & Indian Event Calendar Bot |
| Agent-10 | xmon | News, Tweets & Events (Dep2) | Bot | X Sentiment Agent (@realDonaldTrump + your handles) |
| Agent-11 | flow | Sentiment & Order-Flow (Dep3) | Head | Market Sentiment & Order-Flow Head |
| Agent-12 | orderbook | Sentiment & Order-Flow (Dep3) | Bot | Order-Book & Buildup Bot |
| Agent-13 | us | Sentiment & Order-Flow (Dep3) | Bot | US Commodities / Forex / CFD Bot |
| Agent-14 | india | Sentiment & Order-Flow (Dep3) | Bot | MCX & NSE Commodity / Currency Bot |
| Agent-15 | compare | Sentiment & Order-Flow (Dep3) | Bot | Cross-Market Comparator Bot |
| Agent-16 | auditor | Sentiment & Order-Flow (Dep3) | Bot | Watchlist Signal & Manipulation Auditor |
| Agent-17 | eia | Sentiment & Order-Flow (Dep3) | Bot | EIA Crude Inventory Agent |
| Agent-18 | rnd | R&D & Learning (Dep4) | Head | R&D & Strategy Lab Head |
| Agent-19 | mistake | R&D & Learning (Dep4) | Bot | Mistake-Learning & Self-Evolution Bot |
Heads combine bots; CEO weights heads (defaults technical 1.0, news/event 0.8, flow 1.0, R&D 0.6, adjusted by the learning bot), acts only if |score| >= `min_score` (25) and `min_agree` (2) heads agree, with vetoes (high-impact event within 1 h, circuit lock, manipulation risk >= 55 %, kill switch). Size = risk % of capital (1 %) / max(1.5 x ATR, 0.4 % of price), target = 2R, capped by max order value. Autopilot (paper only) lets the CEO act on scanner candidates. `Brain._run` records status and activity per bot; disabled agents (`agent_folders/*/agent.json enabled=false`) are skipped. Custom agents: skills mode (average of chosen skills) or code mode (`agent.py` with `run(ctx, symbol)`); Tier-2 customs with weight > 0 join CEO decisions. Mistake bot reads losing trades, writes plain-language lessons, lowers weights of wrong departments.
### 8.2 Orders and Trade Guard (`smart.py`, `router.py`)
`Router.place()` -> RiskGuard -> account pick (segment routing, backup if margin short) -> adapter -> trade log + alert (+ copy-trading replication for master). Smart order rules: `sl`, `target`, `trail_sl`, `trail_profit`, `profit_booking`, `breakeven{at,unit,offset,offset_unit}`, `profit_lock[{at,unit,move_to,move_unit,mode}]`, `candle_sl{n,tf,buffer,trail}`, `underlying[{underlying,op,price,legs}]`. Units: points / percent / rupees. Price levels are tightened only (never loosened) by guards; the owner can drag SL/target on the chart (`PUT /api/smart/{id}/levels`; SL must stay on the losing side).
### 8.3 Charts (`dev_src/part2.js`)
`ChartBox` (canvas): chart types (candles, Heikin-Ashi, hollow, OHLC, line, area, bars, pie for series), indicators (SMA/EMA, Bollinger, VWAP, Supertrend, Heikin-Ashi smoother via API, Volume/RSI/MACD panes, previous-day levels, **pivot points** with type + period dropdown), OI support/resistance, zoom/pan/crosshair with labels, **drawing tools registry `TN` (53 tools) / groups `TG` / renderers `drawTool`**, icon bar `toolBar()` with `IC` SVG icons, selection/move/delete, magnet/stay/lock/hide, per-symbol persistence in `localStorage acc-draw-<symbol>`; `setStudy({overlays,panes,trades,candles,hideBase})` (used by Strategy Studio and the HA smoother); `setLevels()` entry/SL/target lines with drag. `ChartPanel` = toolbar (symbol/spread, timeframe, OHLC export, full screen, HA settings) + chart + optional `InsightBox` (Stock Insight bot). `HitBars`, `Heatmap` = analytics visuals.
### 8.4 Strategy Studio (`app/studio.py`, `Pages.studio`)
Spec JSON: `name, symbol, tf, bars, side, qty, indicators[{id,type,params,color,show}], long_entry/long_exit/short_entry/short_exit {mode:all|any, conds[{a,op,b}]}, risk{unit,sl,target,trail{dist,start},trail_profit{start,by},breakeven{at,offset},profit_lock[],candle_sl{n,buffer},time_exit,max_bars,eod,cost}`. Indicator types: SMA, EMA, WMA, HMA, RSI, ATR, VWAP, BOLL, MACD, SUPERTREND, HIGHEST, LOWEST, HEIKIN, HASMOOTH. Operands: price fields, numbers, `id` or `id.field`. Operators: `> < >= <= == crosses above/below rising falling turns true/false`. **Backtest rules**: signals on the closed bar, entry at next bar open, stop checked before target in the same bar, gap handling at open, levels tighten after the bar closes (break-even, profit lock, trailing, trailing profit, candle stop), exits: stop/target/exit signal/time/max bars/end of day/end of data. Each trade records entry/exit time and price, initial and final SL, target, trailing/break-even/profit-lock/trail-profit flags, points, %, rupees, best/worst move, bars, exit reason and the entry reason text. `english_to_spec()` converts plain English (patterns listed in code). `StudioRunner` deploys a spec on paper: on each closed candle it enters through Smart orders with the same risk rules and reasons; optional AI check (CEO score must agree and no veto).
### 8.5 Heikin-Ashi smoother (`app/hasmooth.py`)
Literal port of the owner's Pine v5 "Higher Timeframe Smoothed Heikin-Ashi Line + Cur HA + ST + Table": 15 MA types (kept as written, e.g. 'TEMA' returns the 3rd EMA), two-stage smoothing, current-TF smoothed candles + line, HTF line (HTF D/W/60m/240m) with no-repaint mapping (earlier bars of an HTF period see the previous completed HTF value). Supertrend/table from the script are not part of the port. HTF = D uses daily bars from the provider when available (Yahoo) else resamples the loaded bars (short history in demo).
### 8.6 Analytics & Probabilities (`app/analytics.py`)
`tag_at()` rebuilds 1H bars from 1-minute history up to the exact market timestamp; `Router.place` stores tags in `trade_log`; `DemoBroker` stores tags at entry and MFE/MAE at close in `trades`. `analyze()` builds hit rates for targets (points or percent) per condition, Wilson lower bounds, RSI win/loss, SMA-state x RSI heatmap, and recommended rules (stop distance chosen by conservative expectancy, stability check on first 60 % vs last 40 %).
### 8.7 EIA / X / alerts
`eia.py` weekly releases (Wednesday 10:30 ET), TankerTrackers (link https://tankertrackers.com/report/eia, latest two readings each with a sign from latest vs previous reading and vs forecast), Kayrros; five-level signal thresholds on composite z: <= -1.0 Extremely Bullish, <= -0.35 Bullish, < 0.35 Neutral, < 1.0 Bearish, else Extremely Bearish; background scheduler. `xmonitor.py` keyword sentiment -> impact on equities/crude/gold/USD; default handle realDonaldTrump (cannot be removed), user handles via `Pages.xmon`/Settings. `notify.py` alerts for agent/strategy/GTT/smart trades.

---
## 9. HTTP API (all routes, generated)
- `POST /api/agentkit/agent`
- `DELETE /api/agentkit/agent/{aid}`
- `GET /api/agentkit/agents`
- `GET /api/agentkit/skills`
- `GET /api/agents/autopilot`
- `POST /api/agents/autopilot`
- `GET /api/agents/ceo/{sym}`
- `GET /api/agents/diagram`
- `GET /api/agents/directory`
- `GET /api/agents/feeds`
- `GET /api/agents/global`
- `GET /api/agents/guide`
- `GET /api/agents/option/{sym}`
- `GET /api/agents/rules`
- `POST /api/agents/rules`
- `GET /api/agents/scanner`
- `GET /api/agents/section/{key}`
- `GET /api/agents/tree`
- `GET /api/analytics`
- `GET /api/analytics2`
- `POST /api/analytics2/strategy`
- `GET /api/analytics2/tags/{sym}`
- `GET /api/audit/{sym}`
- `GET /api/breadth`
- `GET /api/brokers`
- `POST /api/brokers`
- `GET /api/buildup`
- `GET /api/candles/{sym}`
- `GET /api/config/export`
- `POST /api/config/import`
- `GET /api/copy`
- `POST /api/copy`
- `GET /api/copy/{uid}`
- `GET /api/credentials`
- `POST /api/credentials/{broker}`
- `POST /api/credentials/{broker}/login`
- `GET /api/credentials/{broker}/login-url`
- `POST /api/credentials/{broker}/test`
- `GET /api/data-vault`
- `GET /api/depth/{sym}`
- `GET /api/depthcard/{sym}`
- `GET /api/derivatives`
- `GET /api/docs/{name}`
- `GET /api/eia`
- `POST /api/eia/sync`
- `GET /api/events`
- `POST /api/exit-all`
- `GET /api/export/download/{name}`
- `POST /api/export/ohlc`
- `POST /api/export/table`
- `POST /api/ext/add`
- `GET /api/ext/status`
- `POST /api/filter`
- `GET /api/filtered`
- `POST /api/flattrade/login`
- `GET /api/formula-check`
- `GET /api/gtt`
- `POST /api/gtt`
- `DELETE /api/gtt/{gid}`
- `GET /api/indicator/hasmooth`
- `GET /api/instruments/counts`
- `POST /api/instruments/import`
- `GET /api/instruments/search`
- `GET /api/journal`
- `POST /api/journal/review`
- `POST /api/kill-switch`
- `GET /api/notify`
- `POST /api/notify`
- `GET /api/notify/log`
- `POST /api/notify/test`
- `GET /api/oiprofile/{sym}`
- `GET /api/optionchain/{sym}`
- `POST /api/options/analyze`
- `GET /api/options/build`
- `GET /api/options/chain2/{sym}`
- `GET /api/options/expiries/{sym}`
- `GET /api/options/legprice`
- `GET /api/options/library`
- `GET /api/options/strikes/{sym}`
- `POST /api/order`
- `DELETE /api/order/{oid}`
- `PUT /api/order/{oid}`
- `GET /api/orderbook/{sym}`
- `GET /api/orders`
- `GET /api/overview`
- `GET /api/positions`
- `GET /api/quote/{sym}`
- `POST /api/report/build`
- `GET /api/report/datasets`
- `GET /api/report/download/{name}`
- `GET /api/risk`
- `POST /api/risk`
- `GET /api/smart`
- `POST /api/smart/attach`
- `POST /api/smart/place`
- `DELETE /api/smart/{gid}`
- `PUT /api/smart/{gid}/levels`
- `GET /api/spread`
- `GET /api/spreads`
- `GET /api/status`
- `GET /api/stockbot/{sym}`
- `POST /api/strategy/backtest`
- `POST /api/strategy/deploy`
- `GET /api/strategy/deployed`
- `DELETE /api/strategy/deployed/{i}`
- `POST /api/strategy/english`
- `GET /api/strategy/options`
- `POST /api/strategy/pine`
- `GET /api/strategy/prebuilt`
- `POST /api/studio/backtest`
- `POST /api/studio/deploy`
- `GET /api/studio/deployed`
- `DELETE /api/studio/deployed/{i}`
- `POST /api/studio/english`
- `GET /api/studio/list`
- `GET /api/studio/load/{name}`
- `GET /api/studio/meta`
- `POST /api/studio/save`
- `DELETE /api/studio/{name}`
- `GET /api/symbols`
- `POST /api/system/restart`
- `POST /api/system/stop`
- `GET /api/tradelog`
- `POST /api/watchlist`
- `POST /api/watchlist-columns`
- `POST /api/watchlist/import`
- `POST /api/watchlist/paste`
- `DELETE /api/watchlist/{name}`
- `GET /api/watchlist/{name}`
- `GET /api/watchlists`
- `GET /api/x`
- `POST /api/x/analyze`
- `POST /api/x/handles`
- `POST /api/x/poll`
- `GET /api/yahoo/search`

---
## 10. Frontend structure
`frontend/index.html` is **generated**. Source parts in `dev_src/`: `part1.html` (CSS + shell), `part2.js` (helpers, table download, chart engine, drawing tools, ChartPanel, analytics visuals), `part3a.js` (shared risk panel + quick order, dashboard, spread finder, watchlists, chart studio, options, EIA, HA settings), `part3b.js` (AI team, news, global, strategies library/builder, algo lab), `part3c.js` (orders, copy trading, reports), `part3d.js` (journal/analytics tabs, settings, X monitor, Strategy Studio, guide, app shell). Rebuild: `python build_frontend.py`. Menu order: `["dashboard", "watch", "charts", "spread", "options", "agents", "news", "xmon", "global", "eia", "|", "strategy", "studio", "orders", "copy", "reports", "journal", "guide", "|", "settings"]`.
Pages:
- `Pages.dashboard` = "Dashboard"
- `Pages.watch` = "Watchlists"
- `Pages.charts` = "Chart Studio"
- `Pages.spread` = "Spread Finder"
- `Pages.options` = "Option Chain"
- `Pages.eia` = "Crude Inventory (EIA)"
- `Pages.agents` = "AI Team"
- `Pages.news` = "News & Events"
- `Pages.global` = "Commodities & Forex"
- `Pages.strategy` = "Strategies"
- `Pages.orders` = "Orders & Positions"
- `Pages.copy` = "Copy Trading"
- `Pages.reports` = "Analytics & Reports"
- `Pages.journal` = "Trade Log & Journal"
- `Pages.settings` = "Settings"
- `Pages.xmon` = "X Monitor"
- `Pages.studio` = "Strategy Studio"
- `Pages.guide` = "Algo Trading Guide"
Conventions: `$`, `$$`, `esc`, `nf`, `api(path, {method, body})`, `table(heads, rows, {title, noscroll, tall, cls})` (adds a Download menu to every table), `modal()`, `toast()`, `Pages.<id>.init(el)` + `refresh()` (called every 2.5 s). Global state: `pendingOrder, pendingBasket, pendingAlgo, goChart`. localStorage keys: `acc-theme, acc-fold, acc-studio, acc-studio-slim, acc-studio-spec, acc-hide-symbox, acc-dbar-hide, acc-hasm, acc-draw-<symbol>`.

---
## 11. Configuration and scripts
`.env` (copy of `.env.example`): `MODE` (DEMO/LIVE), `PORT`, `DEMO_SPEED`, risk limits, `STATIC_IP_*`, broker keys (also savable in Settings), `ALPHAVANTAGE_KEY/FINNHUB_KEY` (unused hooks), `EXTDATA=ON|OFF`, `X_BEARER_TOKEN`. Scripts: `setup.bat` (venv + pip install), `start.bat`, `stop.bat`, `restart.bat`, `open_ui.bat`, `backup.bat/.ps1`, `install_autostart.bat`/`uninstall_autostart.bat` (+ `start_hidden.vbs`), `ecosystem.config.js` (PM2), `algo-command-center.service` (systemd). `requirements.txt`: fastapi, uvicorn, openpyxl, reportlab, requests, websocket-client, python-multipart, tzdata, pandas, numpy.

---
## 12. Testing recipes (what has been verified)
- Backend: FastAPI `TestClient` scripts (orders, copy trading, watchlists, spreads, option strategies, smart/GTT, reports, agents, EIA/X/notify, analytics, studio, credentials, levels).
- Frontend: Node + jsdom against the running server with a stubbed canvas (all pages, chart tools, icon bar, studio flow, settings, agent boxes). Drawing correctness was checked for "creates without error", not visually.
- Yahoo parsing verified with a mocked payload only (sandbox has no internet).
- Pine port verified for structure/shape (all 15 MA types run), **not numerically against TradingView**.

---
## 13. Known limitations and untested items
Untested live: Flattrade adapter (login/orders/websocket), Fyers adapter, Yahoo feed, Telegram/Email/WhatsApp senders, X API, EIA/TankerTrackers/Kayrros live fetch, scrip-master download. Demo prices/news/options/OI/Bhavcopy are simulated; backtests on demo data prove nothing. Smart orders/GTT work only while the program runs (no exchange-side GTT). Credentials file is obfuscated, not encrypted. HTF "D" smoothing needs daily history (short in demo). XAUUSD/XAGUSD use COMEX futures proxies. Option chain/OI in LIVE mode would need real broker data (not wired). Windows `.bat` files were not run on Windows by the author.
Possible next steps: test Fyers/Flattrade login and history on the owner's PC; broker-fed option chain/OI; exchange-side GTT/bracket orders; walk-forward / parameter optimisation in Strategy Studio; multi-timeframe strategy rules; broker symbol-master import for Fyers/Flattrade symbols.

---
## 14. Which files to share with an AI for which task (exact paths, relative to the project root `algo_command_center/`)
Always: `SYSTEM_MASTER_BRIEF.md` (this file). Then only what the task touches:
| Task | Share these files |
|---|---|
| Any UI/design change (menus, pages, tables, colours) | `dev_src/part1.html` + the part named below |
| Dashboard, Watchlists, Chart Studio, Option chain, EIA page, risk panel / quick order | `dev_src/part3a.js` |
| Chart engine, drawing tools, indicators, pivots, SL/target lines on chart | `dev_src/part2.js` |
| AI Team page, News, Commodities, Strategies library/builder, algo lab | `dev_src/part3b.js` |
| Orders & positions, copy trading, reports | `dev_src/part3c.js` |
| Trade log/journal/analytics tab, Settings (brokers, alerts, X handles), Strategy Studio page, menu order | `dev_src/part3d.js` |
| Strategy Studio engine / backtester / English converter | `app/studio.py` (+ `app/hasmooth.py` for the Heikin-Ashi smoother) |
| SL, trailing, break-even, profit lock, candle stop, GTT | `app/smart.py` (+ `app/brokers/router.py`) |
| Broker login, credentials, Fyers/Flattrade | `app/credentials.py`, `app/brokers/fyers.py`, `app/brokers/flattrade.py`, `app/extfeed.py` |
| Yahoo / external data, symbols | `app/extfeed.py`, `app/market.py` |
| AI agents, CEO logic, numbering | `app/agents.py`, `app/agentkit.py` (+ `AGENTS_GUIDE.md`) |
| New API endpoint | `app/main.py` (+ the module it calls) |
| Analytics & probabilities | `app/analytics.py`, `dev_src/part3d.js` |
| Options, strategies library, spreads | `app/options.py`, `app/optlib.py`, `app/spreads.py` |
| Crude inventory, X monitor, alerts | `app/eia.py`, `app/xmonitor.py`, `app/notify.py` |
| Install / start problems | `setup.bat`, `start.bat`, `requirements.txt`, `.env.example`, `run.py` |
**Never share**: `frontend/index.html` (generated, very large), anything in `data_vault/` (it holds private logins), `__pycache__`, `analytics_react/node_modules`. Use `dev_src/*` instead of `frontend/index.html`.
Sizes (so you can judge the token cost):

| File | Size | Lines |
|---|---|---|
| `.env.example` | 1 KB | 28 |
| `app/__init__.py` | 0 KB | 0 |
| `app/agentkit.py` | 15 KB | 154 |
| `app/agents.py` | 55 KB | 596 |
| `app/analytics.py` | 15 KB | 183 |
| `app/brokers/__init__.py` | 0 KB | 0 |
| `app/brokers/base.py` | 1 KB | 38 |
| `app/brokers/demo.py` | 7 KB | 133 |
| `app/brokers/flattrade.py` | 6 KB | 114 |
| `app/brokers/fyers.py` | 5 KB | 65 |
| `app/brokers/router.py` | 10 KB | 147 |
| `app/brokers/stubs.py` | 1 KB | 15 |
| `app/catalog.py` | 5 KB | 67 |
| `app/config.py` | 1 KB | 47 |
| `app/copytrade.py` | 3 KB | 63 |
| `app/core.py` | 3 KB | 72 |
| `app/credentials.py` | 3 KB | 51 |
| `app/eia.py` | 9 KB | 138 |
| `app/extfeed.py` | 8 KB | 111 |
| `app/feeds.py` | 7 KB | 89 |
| `app/hasmooth.py` | 11 KB | 151 |
| `app/indicators.py` | 2 KB | 56 |
| `app/main.py` | 35 KB | 772 |
| `app/market.py` | 30 KB | 559 |
| `app/notify.py` | 4 KB | 71 |
| `app/options.py` | 7 KB | 118 |
| `app/optlib.py` | 12 KB | 129 |
| `app/reports.py` | 10 KB | 137 |
| `app/smart.py` | 15 KB | 207 |
| `app/spreads.py` | 4 KB | 58 |
| `app/store.py` | 3 KB | 54 |
| `app/strategy.py` | 21 KB | 303 |
| `app/studio.py` | 25 KB | 291 |
| `app/watchlist.py` | 10 KB | 172 |
| `app/xmonitor.py` | 8 KB | 96 |
| `build_frontend.py` | 0 KB | 6 |
| `crewai_adapter.py` | 2 KB | 26 |
| `dev_src/part1.html` | 16 KB | 192 |
| `dev_src/part2.js` | 82 KB | 531 |
| `dev_src/part3a.js` | 57 KB | 317 |
| `dev_src/part3b.js` | 45 KB | 236 |
| `dev_src/part3c.js` | 30 KB | 136 |
| `dev_src/part3d.js` | 53 KB | 254 |
| `frontend/index.html` | 283 KB | 1666 |
| `requirements.txt` | 0 KB | 10 |
| `run.py` | 1 KB | 8 |

---
## 15. Delivery protocol for the AI (how to answer this owner)
1. State the change in one line, then give blocks: **File path**, "Find the line starting: `...`", "Replace/insert with: ...". For UI edit `dev_src/<part>` and tell the owner to run `python build_frontend.py` (or provide an `apply_patch_*.py` that does exact-block replacement with `.bak` backups, as in `patch_v0.5/` and `patch_v0.6/`).
2. If a Python package is needed: say so explicitly, update `requirements.txt` and `setup.bat`.
3. After any change run: Python syntax check (`python -m py_compile app/*.py`), `node --check` on the assembled script, and the relevant API/jsdom test; report only pass/fail.
4. Update this brief (sections 2, 13) when features are added; keep it accurate.
5. Never invent API behaviour of brokers; mark untested.
