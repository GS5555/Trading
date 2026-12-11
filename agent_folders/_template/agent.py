"""Custom agent code. Return a dict: {"score": -100..100, "reasons": ["..."]}.
ctx gives you: ctx.quote(sym), ctx.candles(sym, tf, n), ctx.skill(name, sym) -> (score, reasons), ctx.brain (everything).
Orders must go through ctx.brain.router.place(...) so the risk limits apply."""

def run(ctx, symbol):
    score, reasons = ctx.skill("technical_trend", symbol)
    q = ctx.quote(symbol)
    reasons.append(f"Price {q['ltp']}")
    return {"score": score, "reasons": reasons}
