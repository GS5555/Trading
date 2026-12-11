"""Small indicator toolkit (pure Python, lists with None for warm-up)."""
import math

def sma(x, n):
    out, s = [], 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n: s -= x[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out

def ema(x, n):
    k, out, e = 2 / (n + 1), [], None
    for v in x:
        e = v if e is None else v * k + e * (1 - k)
        out.append(e)
    return [None if i < n - 1 else v for i, v in enumerate(out)]

def rsi(x, n=14):
    out, ag, al = [None] * len(x), 0.0, 0.0
    for i in range(1, len(x)):
        ch = x[i] - x[i - 1]
        g, l = max(ch, 0), max(-ch, 0)
        if i <= n:
            ag += g / n; al += l / n
            if i == n: out[i] = 100 - 100 / (1 + ag / al) if al else 100
        else:
            ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n
            out[i] = 100 - 100 / (1 + ag / al) if al else 100
    return out

def stdev(x, n):
    out = []
    for i in range(len(x)):
        if i < n - 1: out.append(None); continue
        w = x[i - n + 1:i + 1]; m = sum(w) / n
        out.append(math.sqrt(sum((a - m) ** 2 for a in w) / n))
    return out

def highest(x, n):
    return [max(x[max(0, i - n + 1):i + 1]) if i >= n - 1 else None for i in range(len(x))]

def lowest(x, n):
    return [min(x[max(0, i - n + 1):i + 1]) if i >= n - 1 else None for i in range(len(x))]

def atr(h, l, c, n=14):
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    return ema(tr, n)

def vwap(h, l, c, v):
    out, pv, vv = [], 0.0, 0.0
    for i in range(len(c)):
        tp = (h[i] + l[i] + c[i]) / 3
        pv += tp * v[i]; vv += v[i]
        out.append(pv / vv if vv else tp)
    return out
