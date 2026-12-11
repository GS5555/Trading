ALGO COMMAND CENTER  -  Demo build v0.6
=======================================
NEW IN v0.6 (read PROJECT_STATE.md for the architecture and how to continue cheaply)
- Real data: Yahoo Finance for USOIL, WTIOIL, BRENTOIL, XAUUSD, XAGUSD, USDX, EURUSD, GBPUSD, crypto, indices, world stocks (search box in Watchlists). Charts, backtests and PAPER trading only.
- Settings > Broker logins: Flattrade and Fyers details are saved on this PC (data_vault/credentials.json); the daily token is reused all day through restarts and page refreshes. Fyers can renew by itself if you save the PIN.
  Use FYERS:NSE:SBIN-EQ or FLAT:NSE:SBIN-EQ as symbols for real broker data. Written from the broker docs, UNTESTED against the real servers.
- Trade Guard (every order screen): break-even, profit-lock ladder (e.g. profit Rs 10,000 -> SL to entry + 100 points), candle-based SL (last 2/3 candles), trailing SL/profit, in points, % or rupees.
  Entry, SL and target are drawn on the chart; drag the SL or target line to change it while in the trade.
- Strategy Studio: plain English -> editable strategy (indicators, rules, risk), backtest with every trade detail, trades and indicators plotted on the chart, save/load, paper run (optionally asking the AI team first).
- Heikin-Ashi Smoother indicator (your Pine script) in chart Indicators and in Strategy Studio.
- Chart drawing tools are now a TradingView-style icon bar with a small Hide/Show button. AI Team: Agent-N / DepN names, boxes by department, tree diagram on click. Algo Trading Guide page.
- Simulated global names are now WTI_SIM, BRENT_SIM, XAUUSD_SIM, ... so the real Yahoo names are free.

ALGO COMMAND CENTER  -  Demo build v0.6
=======================================
NEW IN v0.6 (read PROJECT_STATE.md for the architecture and how to continue cheaply)
- Real data: Yahoo Finance for USOIL, WTIOIL, BRENTOIL, XAUUSD, XAGUSD, USDX, EURUSD, GBPUSD, crypto, indices, world stocks (search box in Watchlists). Charts, backtests and PAPER trading only.
- Settings > Broker logins: Flattrade and Fyers details are saved on this PC (data_vault/credentials.json); the daily token is reused all day through restarts and page refreshes. Fyers can renew by itself if you save the PIN.
  Use FYERS:NSE:SBIN-EQ or FLAT:NSE:SBIN-EQ as symbols for real broker data. Written from the broker docs, UNTESTED against the real servers.
- Trade Guard (every order screen): break-even, profit-lock ladder (e.g. profit Rs 10,000 -> SL to entry + 100 points), candle-based SL (last 2/3 candles), trailing SL/profit, in points, % or rupees.
  Entry, SL and target are drawn on the chart; drag the SL or target line to change it while in the trade.
- Strategy Studio: plain English -> editable strategy (indicators, rules, risk), backtest with every trade detail, trades and indicators plotted on the chart, save/load, paper run (optionally asking the AI team first).
- Heikin-Ashi Smoother indicator (your Pine script) in chart Indicators and in Strategy Studio.
- Chart drawing tools are now a TradingView-style icon bar with a small Hide/Show button. AI Team: Agent-N / DepN names, boxes by department, tree diagram on click. Algo Trading Guide page.
- Simulated global names are now WTI_SIM, BRENT_SIM, XAUUSD_SIM, ... so the real Yahoo names are free.

ALGO COMMAND CENTER  -  Demo build v0.4
=======================================
NEW IN v0.4: ANALYTICS & PROBABILITIES (menu: Trade Log & Journal > "Analytics & probabilities")
1. Data tagging: every logged trade is tagged automatically with the 1-hour SMA 9, SMA 20 and RSI 14 at its exact (market) timestamp. The 1-minute history up to that
   moment is rebuilt into 1-hour bars (no look-ahead; the hour in progress uses data up to the trade). Tags appear in the Trade log; closed trades also store the
   maximum favourable and adverse move (in points) between entry and exit.
2. Profit target matrix (Pandas, app/analytics.py): probability that price reaches +20 / +50 / +100 / +200 points (or percent; targets are editable) by indicator
   condition: price vs 9 SMA, price vs 20 SMA, 9 vs 20 SMA, RSI above/below 50, RSI extremes and combinations. Shows trade counts and a 95% lower bound.
3. Bar chart of hit rates, win/loss pies for RSI > 50 vs < 50, and a heatmap of SMA state x RSI zone (win rate or target hit rate; highest combinations listed).
4. Recommended Algo Rules: e.g. "Set Take Profit to 50 points when entering above 9 SMA because the hit rate is 80%", with a suggested stop-loss, conservative expectancy
   and a stability check (earlier vs later data). "Test in backtester" sends the rule to the Strategies backtester.
Data sources: "Historical simulation" (an entry at every completed 1H bar, long and short, on the stored history) or "My logged trades". Your own trades need to be numerous
(dozens+) before the statistics mean anything; the tab warns when the sample is small.
React/Recharts version of the same tab: analytics_react/ (npm install && npm run dev; it calls the same /api/analytics2).
Honesty: the statistics are in-sample on limited demo history. A rule with a high hit rate can still lose money in the backtester (stops, costs, bar timing), so always
back-test and paper trade a rule before using it. Points are instrument-specific: analyse one symbol at a time, or switch targets to percent for mixed symbols.

EARLIER (v0.3) NOTES
RUN: install Python 3.10+ -> setup.bat (once) -> start.bat. Browser opens at http://localhost:8000. All data is SIMULATED in demo mode.
Also: stop.bat, restart.bat, open_ui.bat, backup.bat, install_autostart.bat / uninstall_autostart.bat.

WHAT'S NEW IN v0.3
Module 1 - Crude inventory edge (menu: Crude Inventory (EIA))
- EIA actual vs forecast (Wed 10:30 AM US Eastern), TankerTrackers latest 2 results with a clickable "TankerTrackers" link
  (https://tankertrackers.com/report/eia), Kayrros storage reports, auto-sync scheduler (EIA Wed, TankerTrackers Tue 2pm ET, Kayrros Tue 4pm ET).
- AI signal: draw much bigger than forecast = BUY bias; build much bigger = SELL bias. Five clickable tags (Extremely Bullish ... Extremely Bearish).
- Chart with a dropdown: Bar / Line / Pie (actual vs forecast, history, per product).
Module 2 - Charting
- Chart Studio: 1 to 8 charts on screen, full-screen workspace, watchlist sidebar inside the charting section, crosshair with price/time labels,
  scroll to zoom, drag to pan, drawing tools (trend line, horizontal/vertical line, rectangle, Fibonacci, measure; saved per symbol).
  Heikin-Ashi, indicators, OI support/resistance, full-screen button on every chart panel.
- Option chain shows ALL strikes (81 for NIFTY, no hiding or lazy loading) and now sits ABOVE the strike-selector bot.
- Every chart has an AI Insight bot (Stock Insight Bot): reads intraday and daily chart, option chain, OI and change in OI, intraday/daily futures buildup,
  then recommends Extremely Bullish / Bullish / Neutral / Bearish / Extremely Bearish with support and resistance.
Module 3 - Agents
- Every agent has its own folder: agent_folders/<agent>/agent.json + README.md. AI Team > "Manage agents" lets you switch agents on/off, edit roles/goals/tasks,
  and add your own agents (no-code "skills" mode, or your own Python in agent.py). Template in agent_folders/_template.
- AI Team > "Roles and how it works" shows the roles and responsibilities of the CEO, department heads and bots (also in AGENTS_GUIDE.md).
- Auto-start: install_autostart.bat (Windows Task Scheduler, at login or at boot), ecosystem.config.js (PM2), algo-command-center.service (systemd).
  All agents start their loops when the server starts. crewai_adapter.py is an optional, untested CrewAI bridge (needs crewai + an LLM key).
Module 4 - Logging, alerts, X sentiment
- Trade log (menu: Trade Log & Journal): every attempt (successful, rejected, blocked, failed) with time, entry/exit price, P&L and the AI reasoning.
- Alerts via Telegram, Email (SMTP) and WhatsApp (Twilio) when an agent attempts a trade. Set in Settings; each channel has a Send-test button.
- X monitor: default @realDonaldTrump plus your own handles (Settings). Keyword sentiment -> impact on equities, crude, gold, USD. Feed is on News & Events.

HONESTY NOTES (v0.3)
- Demo X posts are clearly labelled SIMULATED SAMPLES (topic descriptions, not real quotes). Real posts need MODE=LIVE and an X API bearer token (X_BEARER_TOKEN in .env, paid access); untested.
- EIA / TankerTrackers / Kayrros are simulated in demo mode. Live fetching is a hook only: Investing.com and others often block scrapers, and TankerTrackers/Kayrros may need subscriptions/API access.
- Telegram / Email / WhatsApp senders are written from the public APIs and untested here (no internet to those services in my test environment). Test each once before relying on it.
- I used my own chart engine (works offline) instead of the TradingView widget. It has crosshair, zoom/pan, drawing tools and indicators, but it is not the full TradingView product.
- The AI team is rule-based (no LLM needed). CrewAI/LangChain are optional extras, not wired in by default.

EARLIER (v0.2) FEATURES

Charts
- Heikin-Ashi added to the chart-type dropdown (with Candlesticks, Hollow, OHLC bars, Line, Area, Bars).
- Indicators menu: SMA 20/50/200, EMA 9/21, Bollinger, VWAP, Supertrend, Volume, RSI, MACD, previous-day high/low/close.
- Checkbox "OI support / resistance": top call-OI strikes (resistance) and put-OI strikes (support), fresh change-in-OI levels (dashed),
  plus an OI histogram on the chart. Works for any symbol with an option chain (index, stock, commodity, currency).
- Big chart beside the watchlist; Chart Studio page; spread charts on any timeframe.
Watchlists
- Chart icon on every row (opens the big chart), depth icon: hover shows 5-level depth, buyers/sellers, previous-day OHLC and today's O/H/L. B / S buttons for quick orders.
- Import symbols from API (stocks, MCX commodities, currency) and import a list from CSV / TXT / Excel, or paste. No symbol limit
  (unknown names are created as simulated instruments in demo mode).
- Derivatives tab with exchange dropdown (NSE F&O, BSE F&O, MCX, Currency) and contract month.
- Spread opportunity finder (also its own page "Spread Finder"): choose Future2-Future1, Future3-Future2, Future3-Future1,
  Future1-Spot, Future2-Spot; shows spread, annualised carry, fair carry, mispricing, z-score, percentile, verdict and idea; "Trade" makes a 2-leg basket.
Menu / look
- Fold button (top-left) hides the menu for a bigger screen. Light mode now has a coloured (navy) menu. Ctrl+K quick symbol search. Live P&L pill in the header.
Options
- Option chain: strike column in a different colour, lines between rows, ITM shading, expiry selector, click any option price to trade it.
- Strategies page like Sensibull: 43 readymade options strategies (Bullish, Bearish, Neutral, Volatile, Hedging) with payoff thumbnails and hover highlight;
  builder with editable legs, payoff at expiry and today (T+0), max profit/loss, breakevens, probability of profit, margin estimate, net Greeks, what-if slider.
  Algo strategies (plain English, Pine import, backtest) are on their own tab.
Orders
- Full ticket: MKT / LMT / SL-LMT / SL-MKT, MIS / NRML / CNC, DAY / IOC, lots, position-size calculator, option picker, modify and cancel.
- Risk rules (unit dropdown points / percent / rupees): stop-loss, trailing stop-loss, target, profit booking (partial), trailing profit.
- Future / underlying-price exits: e.g. exit the 20,000 CE when NIFTY reaches 21,000, exit everything if NIFTY falls to 20,000.
- Basket / strategy orders (from the builder or spread finder), GTT orders (single and OCO, price of the instrument or of an underlying), smart-order monitor,
  attach rules to open positions.
AI Team
- One page per agent (16 pages): purpose, running status, live output, recent activity log. Bots run automatically every ~25 s.
News, X posts and the event calendar are now ONE page.
Reports
- Every table has a Download menu (Excel, PDF, TXT, CSV). Report builder has more datasets. "Export OHLC" gives Excel (one sheet per symbol) or CSV
  for any symbol / whole watchlist / timeframe.

HONESTY NOTES
- Prices, option chains, OI, news, X posts, events, Bhavcopy, lot sizes, expiry days are simulated. Backtests on them prove nothing about real markets.
- OI support/resistance follows the common OI-profile idea (highest OI strikes and fresh OI additions); it is not a copy of Dhan's exact indicator.
- Strategy library and layout are inspired by Sensibull-style workflows, built from scratch; names are standard option strategy names.
- Smart orders and GTT run inside this program: they work only while it is running. In live mode, exchange-side GTT / bracket orders from your broker
  would be more reliable for overnight positions; that adapter work is not done.
- Flattrade live adapter is untested against the real server (needs your static IP). Other brokers are reserved slots. Live feeds (quotes, depth, option chain,
  news, Bhavcopy) must still be connected in LIVE mode. The "Import from API" button downloads the broker scrip master in LIVE mode (URLs editable in .env, untested).
- Risk limits and the kill switch are plain code. Not investment advice.

SWITCHING TO LIVE LATER: put static IP + Flattrade keys in .env, set MODE=LIVE, restart, log in once a day under Settings.
