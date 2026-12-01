"""Familles de signaux pour le tri large (exp06). Chaque famille : f(ctx, **params) -> DataFrame de signaux
pour engine.backtest.simulate. ctx = make_ctx(m1, open_, flat) : barres 5 min + infos journalieres.
Aucune information du futur : niveaux de la veille, ATR decale d'un jour, decisions a la cloture d'une bougie."""
import numpy as np
import pandas as pd

from engine.backtest import daily_atr, resample
from signals.util import hm

COLS = ["time", "dir", "entry_type", "entry_px", "stop", "target", "expiry", "exit_time"]
FIVE = pd.Timedelta("5min")


def make_ctx(m1, open_, flat):
    b = resample(m1, "5min")
    day = b.index.normalize()
    tod = b.index - day
    o_, f_ = hm(open_), hm(flat)
    at_open = b.open[tod == o_]
    at_open.index = at_open.index.normalize()
    valid = at_open.index
    full = b.groupby(day).agg(high=("high", "max"), low=("low", "min")).reindex(valid)
    sess = b[(tod >= o_) & (tod < f_)]
    sclose = sess.close.groupby(sess.index.normalize()).last().reindex(valid)
    info = pd.DataFrame({"open": at_open, "pdh": full.high.shift(1), "pdl": full.low.shift(1),
                         "rng": full.high - full.low, "pclose": sclose.shift(1), "close": sclose,
                         "atr": daily_atr(m1).reindex(valid)})
    after = np.asarray(tod >= o_)
    v = b.tick_volume.values.astype(float)
    tp = (b.high.values + b.low.values + b.close.values) / 3 * v
    num = pd.Series(np.where(after, tp, 0.0)).groupby(day).cumsum().values
    den = pd.Series(np.where(after, v, 0.0)).groupby(day).cumsum().values
    with np.errstate(divide="ignore", invalid="ignore"):
        vwap = np.where(den > 0, num / den, np.nan)
    return dict(b=b, day=day, tod=tod, info=info, vwap=vwap, o=o_, f=f_, valid=set(valid))


def _df(rows):
    return pd.DataFrame(rows, columns=COLS)


def _first_per_day(mask, ctx, n=1):
    idx = np.where(mask)[0]
    if not len(idx):
        return idx
    s = pd.Series(idx, index=ctx["day"][idx])
    return s.groupby(level=0).head(n).values


def _day_col(ctx, col):
    return ctx["info"][col].reindex(ctx["day"]).values


def pdhl_break(ctx, wend_min=120, stop_atr=0.5, target_r=2.0):
    """Cassure du plus haut / plus bas de la veille, dans le sens de la cassure."""
    b, tod = ctx["b"], ctx["tod"]
    c, pc = b.close.values, b.close.shift(1).values
    pdh, pdl, atr = _day_col(ctx, "pdh"), _day_col(ctx, "pdl"), _day_col(ctx, "atr")
    win = ((tod + FIVE) > ctx["o"]) & ((tod + FIVE) <= ctx["o"] + pd.Timedelta(minutes=wend_min))
    up, dn = (c > pdh) & (pc <= pdh), (c < pdl) & (pc >= pdl)
    rows = []
    for i in _first_per_day(win & (up | dn) & ~np.isnan(atr), ctx):
        d = 1 if up[i] else -1
        st = c[i] - d * stop_atr * atr[i]
        rows.append((b.index[i] + FIVE, d, "market", None, st, c[i] + d * target_r * stop_atr * atr[i], None,
                     ctx["day"][i] + ctx["f"]))
    return _df(rows)


def pdhl_sweep(ctx, wend_min=120, buf_atr=0.05, target_r=2.0):
    """Prise de liquidite : la bougie depasse le plus haut (bas) de la veille puis cloture en dessous (dessus) -> sens inverse."""
    b, tod = ctx["b"], ctx["tod"]
    h, l, c = b.high.values, b.low.values, b.close.values
    pdh, pdl, atr = _day_col(ctx, "pdh"), _day_col(ctx, "pdl"), _day_col(ctx, "atr")
    win = ((tod + FIVE) > ctx["o"]) & ((tod + FIVE) <= ctx["o"] + pd.Timedelta(minutes=wend_min))
    sh, sl = (h > pdh) & (c < pdh), (l < pdl) & (c > pdl)
    rows = []
    for i in _first_per_day(win & (sh | sl) & ~np.isnan(atr), ctx):
        d = -1 if sh[i] else 1
        st = (h[i] if d < 0 else l[i]) - d * buf_atr * atr[i]
        risk = abs(c[i] - st)
        rows.append((b.index[i] + FIVE, d, "market", None, st, c[i] + d * target_r * risk, None, ctx["day"][i] + ctx["f"]))
    return _df(rows)


def vwap_pullback(ctx, wstart_min=30, wend_min=120, stop_atr=0.3, target_r=2.0, slope_bars=6, per_day=2):
    """Repli sur le VWAP dans une seance orientee (prix et pente du VWAP dans le meme sens) - sans FVG."""
    b, tod, vw = ctx["b"], ctx["tod"], ctx["vwap"]
    h, l, c = b.high.values, b.low.values, b.close.values
    atr = _day_col(ctx, "atr")
    same = ctx["day"] == np.roll(ctx["day"], slope_bars)
    vslope = vw - np.roll(vw, slope_bars)
    t1 = tod + FIVE
    win = (t1 >= ctx["o"] + pd.Timedelta(minutes=wstart_min)) & (t1 <= ctx["o"] + pd.Timedelta(minutes=wend_min)) & same
    up = (c > vw) & (vslope > 0) & (l <= vw)
    dn = (c < vw) & (vslope < 0) & (h >= vw)
    rows = []
    for i in _first_per_day(win & (up | dn) & ~np.isnan(atr), ctx, per_day):
        d = 1 if up[i] else -1
        st = c[i] - d * stop_atr * atr[i]
        rows.append((b.index[i] + FIVE, d, "market", None, st, c[i] + d * target_r * stop_atr * atr[i], None,
                     ctx["day"][i] + ctx["f"]))
    return _df(rows)


def gap(ctx, mode="fade", lo=0.05, hi=0.3, k=1.0):
    """Gap d'ouverture (ouverture vs cloture de la veille). fade : vers la cloture de la veille ; go : dans le sens du gap."""
    rows = []
    for d0, x in ctx["info"].dropna().iterrows():
        g = x.open - x.pclose
        if not (lo * x.atr <= abs(g) <= hi * x.atr):
            continue
        sgn = np.sign(g)
        if mode == "fade":
            dr, st, tg = -sgn, x.open + sgn * k * abs(g), x.pclose
        else:
            dr, st = sgn, x.open - sgn * k * abs(g)
            tg = x.open + sgn * 2 * k * abs(g)
        rows.append((d0 + ctx["o"], int(dr), "market", None, st, tg, None, d0 + ctx["f"]))
    return _df(rows)


def range_break(ctx, or_min=30, nr_only=True, target_r=2.0):
    """Cassure du range d'ouverture par ordres stop des deux cotes ; option : seulement apres une journee NR7 (amplitude la plus faible de 7 jours)."""
    b, tod, info = ctx["b"], ctx["tod"], ctx["info"]
    nr7 = (info.rng.shift(1) <= info.rng.shift(1).rolling(7).min())
    win = (tod >= ctx["o"]) & (tod < ctx["o"] + pd.Timedelta(minutes=or_min))
    w = b[win]
    g = w.groupby(w.index.normalize()).agg(h=("high", "max"), l=("low", "min"), n=("open", "size"))
    rows = []
    for d0, x in g[g.n == or_min // 5].iterrows():
        if nr_only and not nr7.get(d0, False):
            continue
        t0, rk = d0 + ctx["o"] + pd.Timedelta(minutes=or_min), x.h - x.l
        if rk <= 0:
            continue
        exp = d0 + ctx["f"] - pd.Timedelta(minutes=60)
        rows.append((t0, 1, "stop", x.h, x.l, x.h + target_r * rk, exp, d0 + ctx["f"]))
        rows.append((t0, -1, "stop", x.l, x.h, x.l - target_r * rk, exp, d0 + ctx["f"]))
    return _df(rows)


def overnight(ctx, trend=False, stop_atr=1.5):
    """Achat juste avant la cloture, revente juste avant l'ouverture suivante (derive de nuit des indices)."""
    info = ctx["info"].dropna()
    ma = info.close.rolling(50).mean()
    days = list(info.index)
    rows = []
    for k in range(len(days) - 1):
        d0, d1 = days[k], days[k + 1]
        x = info.loc[d0]
        if trend and not x.close > ma.iloc[k]:
            continue
        rows.append((d0 + ctx["f"] - pd.Timedelta(minutes=10), 1, "market", None, x.close - stop_atr * x.atr,
                     x.close + 100 * x.atr, None, d1 + ctx["o"] - pd.Timedelta(minutes=5)))
    return _df(rows)


def last_hour(ctx, thr_atr=0.0, stop_atr=0.3, first_min=30):
    """Momentum de fin de seance : le sens de la premiere demi-heure (vs cloture de la veille) predit la derniere demi-heure."""
    b, tod, info = ctx["b"], ctx["tod"], ctx["info"]
    at = b.close[tod == ctx["o"] + pd.Timedelta(minutes=first_min - 5)]
    at.index = at.index.normalize()
    rows = []
    for d0, x in info.dropna().iterrows():
        if d0 not in at.index:
            continue
        r = at[d0] - x.pclose
        if abs(r) <= thr_atr * x.atr or r == 0:
            continue
        dr = int(np.sign(r))
        t0 = d0 + ctx["f"] - pd.Timedelta(minutes=30)
        rows.append((t0, dr, "market", None, None, None, None, d0 + ctx["f"]))
    df = _df(rows)
    if len(df):
        # stop / objectif definis a l'entree a partir du prix de l'ATR : approximation via prix de cloture de la bougie precedente
        px = b.close.reindex(df.time - FIVE).values
        a = info.atr.reindex(df.time.dt.normalize()).values
        df["stop"] = px - df.dir * stop_atr * a
        df["target"] = px + df.dir * 100 * a
    return df.dropna(subset=["stop"])


def donchian(ctx, n=20, long_only=True, hold_days=10, stop_atr=2.0):
    """Suivi de tendance lent : cloture au-dessus du plus haut des n derniers jours -> achat, sortie a stop ou apres hold_days."""
    info = ctx["info"].dropna()
    hi_n, lo_n = info.close.rolling(n).max().shift(1), info.close.rolling(n).min().shift(1)
    days = list(info.index)
    rows = []
    for k in range(n, len(days) - hold_days):
        d0, x = days[k], info.iloc[k]
        dr = 1 if x.close > hi_n.iloc[k] else (-1 if (not long_only and x.close < lo_n.iloc[k]) else 0)
        if not dr:
            continue
        rows.append((d0 + ctx["f"] - pd.Timedelta(minutes=10), dr, "market", None, x.close - dr * stop_atr * x.atr,
                     x.close + dr * 100 * x.atr, None, days[k + hold_days] + ctx["f"] - pd.Timedelta(minutes=15)))
    return _df(rows)


GRIDS = {
    "pdhl_break": dict(wend_min=[120, 330], stop_atr=[0.25, 0.5], target_r=[2.0, 100.0]),
    "pdhl_sweep": dict(wend_min=[120, 330], buf_atr=[0.02, 0.1], target_r=[2.0, 100.0]),
    "vwap_pullback": dict(wend_min=[120, 330], stop_atr=[0.2, 0.4], target_r=[1.5, 3.0]),
    "gap": dict(mode=["fade", "go"], lo=[0.05, 0.3], k=[0.5, 1.0]),
    "range_break": dict(or_min=[15, 30], nr_only=[True, False], target_r=[2.0, 100.0]),
    "overnight": dict(trend=[False, True], stop_atr=[1.0, 2.0]),
    "last_hour": dict(thr_atr=[0.0, 0.1], stop_atr=[0.3, 0.6]),
    "donchian": dict(n=[20, 55], long_only=[True, False], hold_days=[5, 15]),
}
FUNCS = {"pdhl_break": pdhl_break, "pdhl_sweep": pdhl_sweep, "vwap_pullback": vwap_pullback, "gap": gap,
         "range_break": range_break, "overnight": overnight, "last_hour": last_hour, "donchian": donchian}
