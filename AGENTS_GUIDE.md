# AI Team: roles, responsibilities and how it works

Agent names: every agent is numbered (Agent-1 to Agent-19, then your own) and belongs to a department: Exec (CEO), Dep1 Derivatives & Technical, Dep2 News/Tweets/Events, Dep3 Sentiment & Order-Flow, Dep4 R&D & Learning. AI Team > "Show tree diagram" draws the structure.

## The idea in one paragraph
Think of a small trading firm. **Specialist bots (Tier 3)** each look at one thing. **Department heads (Tier 2)** combine several bots into one opinion for their department. The **CEO (Tier 1)** weighs the four departments, applies hard risk rules, and decides. Agents only *advise*: every order still passes through plain-code risk limits (max daily loss, max order value, max positions, orders per second, kill switch) that no agent can override.

Every agent has its own folder: `agent_folders/<agent>/agent.json` (+ `README.md`). Built-in agents can be switched on/off or have their role text edited; you can add new ones (AI Team > Manage agents).

## Scoring language used everywhere
Each report has a **score from -100 (very bearish) to +100 (very bullish)** and a **confidence %**.
Five-level recommendation: Extremely Bearish (<= -60), Bearish (-60..-20), Neutral (-20..+20), Bullish (+20..+60), Extremely Bullish (>= +60).

## Tier 1: CEO Decision-Maker
**Responsibility:** final call: BUY / SELL / HOLD / SKIP / EXIT, with quantity, stop and target.
**How:** weighted average of department scores (weights start at Technical 1.0, News/Event 0.8, Sentiment/Flow 1.0, R&D 0.6, and are adjusted by the learning bot). Acts only if |score| >= minimum score (default 25) **and** at least N departments agree (default 2).
**Vetoes (always win):** high-impact event within 1 hour; stock locked in circuit; manipulation risk above 55%; kill switch ON.
**Sizing:** risk per trade (default 1% of capital) / stop distance (1.5 x ATR, minimum 0.4%); target = reward:risk x stop (default 2R); capped by max order value.
**Tweak:** AI Team > CEO > "CEO rules and autopilot".

## Tier 2: Department heads
| Head | Responsibility | Uses |
|---|---|---|
| Derivatives & Technical Analysis | trend (5/15 min), RSI, VWAP, breakouts, option chain | Scanner, Strike-Selector |
| News, Tweets & Event Intelligence | news tone, official posts, X monitor, scheduled events; **can veto** | News bot, X bot, Event bot |
| Market Sentiment & Order-Flow | buyers vs sellers, buildup, MCX-vs-global, manipulation, **EIA inventory for crude** | Order-book bot, Comparator, Auditor, EIA agent |
| R&D & Strategy Lab | back-tests every ready-made strategy on the symbol, reports the best and whether it signals now | Strategy library |
You can also add your own Tier-2 head with a **weight** greater than 0: the CEO then includes it in the decision.

## Tier 3: Specialist bots
- **Stock & Options Scanner**: ranks stocks/futures by trend, breakouts, RSI extremes, volume surges, imbalance.
- **Option Chain & Greeks Strike-Selector**: PCR, max pain, highest/lowest OI strikes, change in OI, ITM/ATM/OTM IV, delta/gamma/theta/vega; recommends a strike.
- **Order-Book & Buildup Bot**: total buyers vs sellers; Long Buildup, Short Buildup, Long Unwinding, Short Covering.
- **News Reader Bot**, **X & Institutional Tracker Bot** (OPEC, regulators, governments, brokers + your monitored handles).
- **Event Calendar Bot**: India and global events with severity; advises enter / avoid / hold / exit; raises the entry veto.
- **US Commodities/Forex/CFD Bot**, **MCX & NSE Commodity/Currency Bot**, **Cross-Market Comparator Bot** (MCX vs global x USDINR: divergence or confirmation).
- **Watchlist Signal & Manipulation Auditor**: BUY / DO NOT BUY / WATCH; checks circuit lock, far-away depth walls, volume, delivery, follow-through.
- **Stock Insight Bot (one per chart)**: reads chart (intraday + daily), option chain, OI and change in OI, intraday and daily futures buildup; gives the five-level recommendation, support and resistance.
- **EIA Crude Inventory Agent**: actual vs forecast (+ TankerTrackers, Kayrros). Draw much bigger than forecast = bullish; build much bigger = bearish. Auto-syncs: EIA Wed 10:30 ET, TankerTrackers Tue 2 pm ET, Kayrros Tue 4 pm ET.
- **X Sentiment Agent**: default @realDonaldTrump plus your handles; keyword analysis -> impact on equities, crude, gold, USD.
- **Mistake-Learning & Self-Evolution Bot**: reads losing trades and bot errors; writes a plain-language lesson; lowers the weight of departments that were wrong; raises minimum score or required agreement.

## What happens when you press "Analyse" on the CEO page
1. Each head runs its bots (a bot that crashes is skipped and written to the Mistake Journal).
2. Heads return score + reasons. 3. CEO weights them, checks vetoes and agreement. 4. Sizes the trade. 5. Saves the decision. 6. If you chose "place paper trade": order -> Risk guard -> broker router -> **trade log (with the reasoning)** -> **Telegram / Email / WhatsApp alert**.

## Adding or tweaking agents
- **Switch off / edit text:** AI Team > Manage agents. Switching a bot off removes it from decisions.
- **New agent without code ("skills" mode):** pick skills (technical_trend, stock_insight, oi_analysis, news_sentiment, x_sentiment, order_flow, eia_inventory, volume_surge, rsi_extremes), focus symbols, schedule. The agent averages the skills.
- **New agent with code ("code" mode):** edit `agent_folders/<id>/agent.py`: `def run(ctx, symbol)` returning `{"score": -100..100, "reasons": [...]}`. Code runs on your PC: only use code you trust.
- Folder `agent_folders/_template` is a ready copy-paste starting point.
- Optional CrewAI bridge: `crewai_adapter.py` (needs `pip install crewai` and an LLM key; untested here). The built-in agents are rule-based and need no LLM.
