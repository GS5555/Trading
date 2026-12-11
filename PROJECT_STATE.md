# PROJECT STATE (hand-off file: read this instead of the old chat)

Algo Command Center v0.6: a local trading terminal (Python FastAPI backend + one-page web UI). Runs on Windows with setup.bat / start.bat. DEMO mode = simulated market; Yahoo Finance / Fyers / Flattrade add real data; paper trading and backtests need no static IP, live orders do.

## How to continue in a NEW chat (saves tokens)
Upload the latest `algo_command_center_demo_v0.6.zip` and this file, then say what to change. The assistant should read only this file plus the specific files named below, and answer with changed code only.

## Layout (what lives where)
- `run.py` start server. `app/main.py` all HTTP endpoints. `app/core.py` wires everything + background loops.
- Market: `app/market.py` (simulated engine, options, ext instruments), `app/extfeed.py` (Yahoo/Fyers/Flattrade data), `app/catalog.py`, `app/options.py`, `app/optlib.py` (43 option strategies), `app/spreads.py`, `app/watchlist.py`, `app/eia.py`, `app/xmonitor.py`, `app/feeds.py`.
- Trading: `app/brokers/` (`router.py` routing + RiskGuard + trade log + alerts, `demo.py` paper engine, `flattrade.py`, `fyers.py`, `stubs.py`), `app/smart.py` (SL/target/trailing/break-even/profit-lock/candle-SL + GTT; price levels are draggable), `app/credentials.py` (saved logins, daily token reuse).
- Strategies: `app/studio.py` (strategy spec, backtester, English converter, paper runner), `app/hasmooth.py` (Pine Heikin-Ashi smoother port), `app/strategy.py` (older rule DSL + algo lab), `app/analytics.py` (Pandas probability engine).
- AI team: `app/agents.py` (bots, heads, CEO, Agent-N / DepN numbering), `app/agentkit.py` + `agent_folders/` (one folder per agent, custom agents). Docs: `AGENTS_GUIDE.md`, `ALGO_TRADING_GUIDE.md`.
- Other: `app/reports.py`, `app/notify.py`, `app/store.py` (SQLite), `app/config.py` (.env + data_vault paths).
- Frontend: `frontend/index.html` is GENERATED from `dev_src/part1.html` (CSS), `part2.js` (helpers, chart engine, drawing tools, ChartPanel), `part3a.js` (dashboard, watchlists, chart studio, options, EIA), `part3b.js` (AI team, news, strategy lab/options), `part3c.js` (orders, copy, reports), `part3d.js` (journal, settings, Strategy Studio, shell). Edit a part, run `python build_frontend.py`.
- Data on the user's PC: `data_vault/` (credentials.json, strategies/, watchlists, paper accounts, reports, command_center.db). Never put a tester's data in a release.

## Conventions
Changes are delivered as patches (`patch_*/apply_patch_*.py` replaces exact blocks, makes .bak backups). Keep installation the same (no new software unless asked; then update requirements.txt and setup.bat). Demo data is simulated and must stay labelled. Risk limits are plain code. Everything unverified against a live broker is marked untested.

## Testing recipe used so far
API: FastAPI TestClient scripts; UI: Node + jsdom (stub canvas, fetch to localhost:8000). Backtest/strategy maths were checked on simulated data only.

## Known limits / untested
Fyers (API v3) and Flattrade adapters, Telegram/Email/WhatsApp, X API, EIA/TankerTrackers/Kayrros live fetch: written from docs, untested. Yahoo is an unofficial endpoint (may throttle). XAUUSD/XAGUSD use COMEX futures as proxies. Smart orders and GTT run inside this program (only while it is open).

## Version history
v0.1 base system; v0.2 charts/watchlists/options/orders; v0.3 EIA, agents folders, alerts, X monitor; v0.4 Analytics & Probabilities; v0.5 drawing tools, pivots, boxes, X monitor page; v0.6 Yahoo/Fyers/Flattrade data and saved logins, Trade Guard (profit-lock, break-even, candle SL, draggable SL/target on chart), Strategy Studio (editor, backtest with plotted trades, paper runner), Heikin-Ashi smoother, TradingView-style icon bar, Agent-N/DepN names and tree diagram.
