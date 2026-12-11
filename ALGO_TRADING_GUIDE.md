# How to use this system for algo trading

## The path: idea -> backtest -> paper trade -> live
1. **Write the idea in plain English** (Strategy Studio > Plain English), for example: *"Buy when EMA 9 crosses above EMA 21 and RSI(14) is above 50. Sell when EMA 9 crosses below EMA 21. Stop loss 40 points, target 100 points, trail 30, break even at 25. When profit reaches 10000 rupees move stop loss to entry plus 100."*
2. **Convert** it. The studio turns the words into an editable strategy: indicators (with their parameters), condition rows (A operator B, ALL or ANY), and risk settings. Lines it could not understand are listed so you can fix them.
3. **Edit like a coder**: change indicator values (EMA 9 -> 12), swap an indicator for another type (EMA -> HMA, or the Heikin-Ashi smoother), add or remove conditions, or open the JSON view and edit the strategy directly.
4. **Backtest**: every trade is listed with date and time, symbol, side, entry, exit, SL (initial and final), target, trailing, break-even, profit lock, points, percent, profit or loss, and the reason for exit. Trades and indicators are drawn on the chart; click a row to jump to it. Change the strategy and run again.
5. **Paper trade**: Deploy. On every closed candle the strategy is checked; a signal opens a paper trade with the same risk rules, the reasons are saved in the Trade Log.
6. **Live**: only after paper results you trust. Needs MODE=LIVE, your broker login (Settings > Brokers) and your whitelisted static IP. Backtesting and paper trading do not need a static IP.

## How an AI agent "thinks" and turns research into a trade
- Research bots (technical, OI/option chain, news, X posts, events, order flow, EIA, commodities) each return a **score from -100 to +100 and reasons**.
- Each department head combines its bots. The **CEO** weights the departments, checks vetoes (high-impact event within an hour, circuit lock, manipulation risk, kill switch), sizes the trade from your risk % and the ATR stop, and decides BUY / SELL / HOLD / SKIP / EXIT.
- The order goes through the **Risk Guard** (daily loss, order value, positions, orders per second), then to the broker router. The decision text and every bot's reasons are written to the **Trade Log** and sent as an alert.
- **Your strategy and the AI together**: in Strategy Studio tick "Ask the AI team before entering". A signal then executes only if the CEO score points the same way and there is no veto; otherwise the log says why it was skipped.
- Where to give a strategy to the AI: Strategy Studio (rules you wrote) or AI Team > Manage agents (a custom agent with the skills you choose). The R&D head also back-tests the ready-made strategy library on a symbol and reports which one is signalling.

## Trade Guard: protecting a trade in profit
Available in every order screen (Risk management) and in Strategy Studio:
- **Stop-loss, target, trailing stop-loss, trailing profit, profit booking**, in points, percent or rupees.
- **Break-even**: when profit reaches X, move the stop to entry (cost to cost) plus an optional offset.
- **Profit-lock ladder**: "when profit reaches Rs 10,000, move the stop to entry + 100 points" (add several steps, e.g. Rs 20,000 -> entry + 400).
- **Candle stop**: stop at the low (long) or high (short) of the last 2 or 3 candles, optionally trailing candle by candle.
- **On the chart** the entry, stop and target lines are drawn while the trade is open. Drag the stop or target line to change it.

## Data and brokers
- Demo mode uses simulated prices. Yahoo Finance gives real prices for symbols Indian brokers do not carry (USOIL, WTIOIL, BRENTOIL, XAUUSD, XAGUSD, USDX, GBPUSD, EURUSD, crypto...). Yahoo symbols are for charts and paper trading only.
- Settings > Brokers: enter Fyers and Flattrade details once. They are saved on this PC and the daily login is reused all day, through restarts and page refreshes.
- Fyers can renew its token for several days if you also save your PIN (refresh token). Flattrade needs a fresh login code each day.

## Limits to remember
Backtests on demo or limited data are not proof. Costs, slippage and gaps matter. Start with paper trading and small size. Not investment advice.
