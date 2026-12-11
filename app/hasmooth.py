"""Port of the user's Pine v5 script 'Higher Timeframe Smoothed Heikin-Ashi Line + Cur HA + ST + Table' (smoothed Heikin-Ashi candles on the current timeframe + a higher-timeframe smoothed HA line).
Ported literally, including its quirks: the 'TEMA' option returns the 3rd EMA (as in the script), FAMA is its own FRAMA code, T3 uses its own coefficients. The HTF line follows request.security(lookahead off):
within an HTF bar you see the previous completed HTF bar until that bar closes (no repainting). Supertrend and the info table from the script are not part of this port (Supertrend exists as a separate indicator)."""
import math
MA_TYPES = ['TRIMA', 'VIDYA', 'FAMA', 'AMA', 'HMA', 'TEMA', 'SMMA', 'WMA', 'EMA', 'SMA', 'T3', 'DEMA', 'ALMA', 'LSMA', 'DEFAULT']
DEFAULTS = dict(htf="D", show_htf=True, t1='T3', l1=8, vf1=.82, alma_off=.85, alma_sig=6.0, lsma_off=0, ama1=.181, fr2=1, fr3=168, single=False,
                t2='T3', l2=8, vf2=.82, alma_off2=.85, alma_sig2=6.0, lsma_off2=0, ama2=.181, efr2=1, efr3=168,
                cur_t1='T3', cur_l1=8, cur_single=False, cur_t2='T3', cur_l2=8, cur_vf1=.82, cur_vf2=.82)
nan = None
def _ok(*v): return all(x is not None for x in v)
def nz(x, d=0.0): return d if x is None else x

def sma(x, n):
    out = [None] * len(x); s = 0.0; cnt = 0
    for i, v in enumerate(x):
        if v is not None: s += v; cnt += 1
        if i >= n and x[i - n] is not None: s -= x[i - n]; cnt -= 1
        if cnt == n and i >= n - 1: out[i] = s / n
    return out
def ema(x, n):
    k = 2 / (n + 1); out = [None] * len(x); prev = None; buf = []
    for i, v in enumerate(x):
        if v is None: continue
        if prev is None:
            buf.append(v)
            if len(buf) == n: prev = sum(buf) / n; out[i] = prev
        else: prev = k * v + (1 - k) * prev; out[i] = prev
    return out
def wma(x, n):
    out = [None] * len(x); den = n * (n + 1) / 2
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if None in w: continue
        out[i] = sum((j + 1) * v for j, v in enumerate(w)) / den
    return out
def rnd(v): return int(math.floor(v + .5))
def hma(x, n):
    half = max(1, rnd(n / 2)); sq = rnd(math.sqrt(n)); a, b = wma(x, half), wma(x, n)
    return wma([None if not _ok(p, q) else 2 * p - q for p, q in zip(a, b)], sq)
def t3(x, n, vf):
    e = x
    for _ in range(6): e = ema(e, n)
    e3, e4, e5, e6 = [None] * 4 and None, None, None, None
    es = []; e = x
    for _ in range(6): e = ema(e, n); es.append(e)
    c1 = -vf ** 3; c2 = 3 * vf ** 2 + 3 * vf ** 3; c3 = -6 * vf ** 2 - 3 * vf - 3 * vf ** 3; c4 = 1 + 3 * vf + vf ** 3 + 3 * vf ** 2
    return [None if not _ok(es[5][i], es[4][i], es[3][i], es[2][i]) else c1 * es[5][i] + c2 * es[4][i] + c3 * es[3][i] + c4 * es[2][i] for i in range(len(x))]
def dema(x, n): e1 = ema(x, n); e2 = ema(e1, n); return [None if not _ok(a, b) else 2 * a - b for a, b in zip(e1, e2)]
def tema_script(x, n): return ema(ema(ema(x, n), n), n)            # the script returns e3 (the third EMA), kept as written
def smma(x, n):
    seed = sma(x, n); out = [None] * len(x); prev = None
    for i, v in enumerate(x):
        if prev is None: prev = seed[i]; out[i] = prev
        elif v is not None: prev = (prev * (n - 1) + v) / n; out[i] = prev
    return out
def ama(x, w):
    w2 = w * w; out = []; prev = None
    for v in x:
        if v is None: out.append(None); continue
        prev = v * w2 + 1 - w2 if prev is None else v * w2 + (1 - w2) * prev; out.append(prev)
    return out
def vidya(x, n):
    out = []; prev = None; diff = [None] + [None if not _ok(x[i], x[i - 1]) else x[i] - x[i - 1] for i in range(1, len(x))]; f = 2 / (n + 1)
    for i in range(len(x)):
        w = diff[max(0, i - n + 1):i + 1]; up = sum(d for d in w if d is not None and d >= 0); dn = sum(-d for d in w if d is not None and d < 0)
        cmo = 0.0 if up + dn == 0 else (up - dn) / (up + dn); v = x[i]
        if v is None: out.append(None); continue
        prev = v * f * abs(cmo) + nz(prev) * (1 - f * abs(cmo)); out.append(prev)
    return out
def alma(x, n, off, sig):
    m = math.floor(off * (n - 1)); s = n / sig; out = [None] * len(x); ws = [math.exp(-((i - m) ** 2) / (2 * s * s)) for i in range(n)]; norm = sum(ws)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if None in w: continue
        out[i] = sum(ws[j] * w[n - 1 - j] for j in range(n)) / norm
    return out
def linreg(x, n, off):
    out = [None] * len(x); xs = list(range(n)); mx = sum(xs) / n; sxx = sum((a - mx) ** 2 for a in xs)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if None in w: continue
        my = sum(w) / n; sl = sum((xs[j] - mx) * (w[j] - my) for j in range(n)) / sxx; out[i] = my - sl * mx + sl * (n - 1 - off)
    return out
def highest(x, n): return [None if i < n - 1 or None in x[i - n + 1:i + 1] else max(x[i - n + 1:i + 1]) for i in range(len(x))]
def lowest(x, n): return [None if i < n - 1 or None in x[i - n + 1:i + 1] else min(x[i - n + 1:i + 1]) for i in range(len(x))]
def frama(hi, lo, src, n, in2, in3):
    half = max(1, rnd(n / 2)); nat = math.log(2 / (in3 + 1)) / math.log(2.718281828459045); h1, l1 = highest(hi, half), lowest(lo, half); h3, l3 = highest(hi, n), lowest(lo, n); res = []; prev = None; fd1p = None
    for i in range(len(src)):
        try:
            n1 = (h1[i] - l1[i]) / half; j = i - half; n2 = (h1[j] - l1[j]) / half if j >= 0 and _ok(h1[j], l1[j]) else None; n3 = (h3[i] - l3[i]) / n
            fd1 = (math.log(n1 + n2) - math.log(n3)) / math.log(2) if n1 > 0 and n2 and n2 > 0 and n3 > 0 else None
        except Exception: fd1 = None
        fd2 = fd1 if fd1 is not None else nz(fd1p); fd1p = fd1
        fes1 = math.exp(nat * (fd2 - 1)); fo = 1 if fes1 > 1 else .01 if fes1 < .01 else fes1; npo = (2 - fo) / fo; npv = (in3 - in2) * (npo - 1) / (in3 - 1) + in2; fes2 = 2 / (npv + 1)
        fes = 2 / (in3 + 1) if fes2 < 2 / (in3 + 1) else 1 if fes2 > 1 else fes2
        v = src[i]
        if v is None: res.append(None); continue
        prev = (1 - fes) * nz(prev) + fes * v; res.append(prev)
    return res
def apply_ma(t, src, n, vf, aoff, asig, loff, awt, fh, fl, f2, f3):
    return {'TRIMA': lambda: sma(sma(src, n), n), 'VIDYA': lambda: vidya(src, n), 'FAMA': lambda: frama(fh, fl, src, n, f2, f3), 'AMA': lambda: ama(src, awt), 'HMA': lambda: hma(src, n), 'TEMA': lambda: tema_script(src, n),
            'SMMA': lambda: smma(src, n), 'WMA': lambda: wma(src, n), 'EMA': lambda: ema(src, n), 'SMA': lambda: sma(src, n), 'T3': lambda: t3(src, n, vf), 'DEMA': lambda: dema(src, n), 'ALMA': lambda: alma(src, n, aoff, asig),
            'LSMA': lambda: linreg(src, n, loff), 'DEFAULT': lambda: list(src)}.get(t, lambda: list(src))()

def smoothed_ha(o, h, l, c, P, cur):
    """cur=True -> 'current timeframe' branch (uses cur_* settings and nz on the open); False -> HTF branch."""
    n = len(c); hc = [(o[i] + h[i] + l[i] + c[i]) / 4 for i in range(n)]; ho = []
    for i in range(n): ho.append((o[i] + c[i]) / 2 if i == 0 else (ho[i - 1] + hc[i - 1]) / 2)
    hh = [max(h[i], ho[i], hc[i]) for i in range(n)]; hl = [min(l[i], ho[i], hc[i]) for i in range(n)]
    t1, l1, vf1 = (P['cur_t1'], P['cur_l1'], P['cur_vf1']) if cur else (P['t1'], P['l1'], P['vf1'])
    t2, l2, vf2 = (P['cur_t2'], P['cur_l2'], P['cur_vf2']) if cur else (P['t2'], P['l2'], P['vf2'])
    A = lambda src, t, ln, vf, st, fh, fl: apply_ma(t, src, ln, vf, P['alma_off'] if st == 1 else P['alma_off2'], P['alma_sig'] if st == 1 else P['alma_sig2'], P['lsma_off'] if st == 1 else P['lsma_off2'], P['ama1'] if st == 1 else P['ama2'], fh, fl, P['fr2'] if st == 1 else P['efr2'], P['fr3'] if st == 1 else P['efr3'])
    s1 = [A(s, t1, l1, vf1, 1, hh, hl) for s in (ho, hh, hl, hc)]; s1o, s1h, s1l, s1c = s1
    s2c = [None if not _ok(s1o[i], s1h[i], s1l[i], s1c[i]) else (s1o[i] + s1h[i] + s1l[i] + s1c[i]) / 4 for i in range(n)]
    s2o = [None] * n
    for i in range(n):
        po, pc = (s1o[i - 1], s1c[i - 1]) if i > 0 else (None, None)
        if cur: po = s1o[i] if po is None else po; pc = s1c[i] if pc is None else pc
        s2o[i] = None if not _ok(po, pc) else (po + pc) / 2
    s2h = [None if not _ok(s1h[i], s1o[i], s1c[i]) else max(s1h[i], s1o[i], s1c[i]) for i in range(n)]; s2l = [None if not _ok(s1l[i], s1o[i], s1c[i]) else min(s1l[i], s1o[i], s1c[i]) for i in range(n)]
    single = P['cur_single'] if cur else P['single']
    if single: return s2o, s2h, s2l, s2c
    return tuple(A(s, t2, l2, vf2, 2, s2h, s2l) for s in (s2o, s2h, s2l, s2c))

def _group_keys(ts, htf):
    if htf in ("D", "1D"): return [t.date() for t in ts]
    if htf in ("W", "1W"): return [(t.date() - __import__("datetime").timedelta(days=t.weekday())) for t in ts]
    m = int(htf.rstrip("mH")) * (60 if htf.endswith("H") else 1); return [(t.date(), (t.hour * 60 + t.minute - 555) // m) for t in ts]

def compute(bars, P=None, daily=None):
    """bars: list of dicts (t,o,h,l,c). daily: optional list of daily bars (dicts with t,o,h,l,c) used for the HTF line when HTF = D (gives a long history). Returns arrays aligned to bars."""
    P = {**DEFAULTS, **(P or {})}; ts = [b["t"] for b in bars]; o, h, l, c = [[b[k] for b in bars] for k in "ohlc"]
    co, ch, cl_, cc = smoothed_ha(o, h, l, c, P, True)
    keys = _group_keys(ts, P["htf"]); groups = []; idx = []
    if daily and P["htf"] in ("D", "1D"):
        groups = [dict(k=d["t"].date(), i0=-1, i1=-1, o=d["o"], h=d["h"], l=d["l"], c=d["c"]) for d in daily]; pos = {g["k"]: gi for gi, g in enumerate(groups)}; last_of = {}
        for i, k in enumerate(keys): last_of[k] = i
        for i, k in enumerate(keys):
            gi = pos.get(k, max([v for kk, v in pos.items() if kk <= k], default=0)); idx.append(gi); groups[gi]["i1"] = last_of[k]
    else:
        for i, k in enumerate(keys):
            if not groups or groups[-1]["k"] != k: groups.append(dict(k=k, i0=i, i1=i, o=bars[i]["o"], h=bars[i]["h"], l=bars[i]["l"], c=bars[i]["c"]))
            else: g = groups[-1]; g["i1"] = i; g["h"] = max(g["h"], bars[i]["h"]); g["l"] = min(g["l"], bars[i]["l"]); g["c"] = bars[i]["c"]
            idx.append(len(groups) - 1)
    ho_, _, _, hc_ = smoothed_ha([g["o"] for g in groups], [g["h"] for g in groups], [g["l"] for g in groups], [g["c"] for g in groups], P, False)
    hto, htc = [], []
    for i in range(len(bars)):
        gi = idx[i]; use = gi if i == groups[gi]["i1"] else gi - 1          # last bar of an HTF period sees the closed value, earlier bars see the previous period
        hto.append(ho_[use] if use >= 0 else None); htc.append(hc_[use] if use >= 0 else None)
    bull = lambda a, b: [None if not _ok(x, y) else (1 if x < y else 0) for x, y in zip(a, b)]
    return dict(cur_open=co, cur_high=ch, cur_low=cl_, cur_close=cc, cur_bull=bull(co, cc), htf_open=hto, htf_close=htc, htf_bull=bull(hto, htc))
