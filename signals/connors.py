"""Corpus de strategies journalieres a regles publiees (un seul auteur principal : Larry Connors, + effets documentes).
Chaque fonction : f(df, **params) -> (entries: Series bool, exit_fn(k) -> bool, side).
Regles resumees d'apres les livres de Connors (Short Term Trading Strategies That Work, 2008 ; High Probability ETF
Trading, 2009 ; avec Alvarez) et la litterature (IBS : Pagonidis 2014 ; fin de mois : Lakonishok & Smidt 1988).
Variantes 'side=-1' = version vente symetrique (a verifier : Connors la jugeait plus faible sur indices)."""
import numpy as np
import pandas as pd

from engine.daily import rsi


def _trend(c, ma, side):
    if not ma:
        return pd.Series(True, index=c.index)
    m = c.rolling(ma).mean()
    return (c > m) if side > 0 else (c < m)


def rsi2(df, th=10, ma=200, exit_mode="ma5", side=1):
    """RSI(2) sous th (au-dessus de th' = 100-th en vente) dans le sens de la tendance 200 j.
    Sortie : cloture au-dessus de la moyenne 5 j (ma5) ou RSI(2) > 70 (rsi70)."""
    c = df.close
    r = rsi(c, 2)
    ent = ((r < th) if side > 0 else (r > 100 - th)) & _trend(c, ma, side)
    m5, cv, rv = c.rolling(5).mean().values, c.values, r.values
    if exit_mode == "ma5":
        ex = (lambda k: cv[k] > m5[k]) if side > 0 else (lambda k: cv[k] < m5[k])
    else:
        ex = (lambda k: rv[k] > 70) if side > 0 else (lambda k: rv[k] < 30)
    return ent, ex, side


def double7(df, n=7, ma=200, side=1):
    """Double 7s : cloture au plus bas de n jours (tendance haussiere) -> achat ; sortie a la cloture au plus haut de n jours."""
    c = df.close
    lo, hi = c.rolling(n).min(), c.rolling(n).max()
    ent = ((c <= lo) if side > 0 else (c >= hi)) & _trend(c, ma, side)
    cv, lov, hiv = c.values, lo.values, hi.values
    ex = (lambda k: cv[k] >= hiv[k]) if side > 0 else (lambda k: cv[k] <= lov[k])
    return ent, ex, side


def r3(df, th=10, ma=200, side=1):
    """R3 : RSI(2) en baisse 3 jours de suite, parti de moins de 60, finit sous th -> achat ; sortie RSI(2) > 70."""
    c = df.close
    r = rsi(c, 2)
    if side > 0:
        ent = (r < r.shift(1)) & (r.shift(1) < r.shift(2)) & (r.shift(2) < r.shift(3)) & (r.shift(3) < 60) & (r < th)
    else:
        ent = (r > r.shift(1)) & (r.shift(1) > r.shift(2)) & (r.shift(2) > r.shift(3)) & (r.shift(3) > 40) & (r > 100 - th)
    ent &= _trend(c, ma, side)
    rv = r.values
    ex = (lambda k: rv[k] > 70) if side > 0 else (lambda k: rv[k] < 30)
    return ent, ex, side


def cumrsi(df, th=35, days=2, ma=200, side=1):
    """RSI(2) cumule sur 'days' jours sous th -> achat ; sortie RSI(2) > 65."""
    c = df.close
    r = rsi(c, 2)
    cr = r.rolling(days).sum()
    ent = ((cr < th) if side > 0 else (cr > 100 * days - th)) & _trend(c, ma, side)
    rv = r.values
    ex = (lambda k: rv[k] > 65) if side > 0 else (lambda k: rv[k] < 35)
    return ent, ex, side


def pctb(df, th=0.2, days=3, ma=200, side=1):
    """%b de Bollinger (5 j, 1 ecart-type) sous th pendant 'days' jours -> achat ; sortie %b > 0.8."""
    c = df.close
    m, s = c.rolling(5).mean(), c.rolling(5).std()
    b = (c - (m - s)) / (2 * s)
    low = (b < th) if side > 0 else (b > 1 - th)
    ent = low.rolling(days).sum().eq(days) & _trend(c, ma, side)
    bv = b.values
    ex = (lambda k: bv[k] > 0.8) if side > 0 else (lambda k: bv[k] < 0.2)
    return ent, ex, side


def hilo3(df, days=3, ma=200, side=1):
    """3-day high/low : 'days' plus hauts ET plus bas descendants de suite -> achat ; sortie cloture > moyenne 5 j."""
    c = df.close
    if side > 0:
        step = (df.high < df.high.shift(1)) & (df.low < df.low.shift(1))
    else:
        step = (df.high > df.high.shift(1)) & (df.low > df.low.shift(1))
    ent = step.rolling(days).sum().eq(days) & _trend(c, ma, side)
    m5, cv = c.rolling(5).mean().values, c.values
    ex = (lambda k: cv[k] > m5[k]) if side > 0 else (lambda k: cv[k] < m5[k])
    return ent, ex, side


def downdays(df, days=4, ma=200, side=1):
    """Plusieurs clotures en baisse de suite -> achat ; sortie cloture > moyenne 5 j."""
    c = df.close
    step = (c < c.shift(1)) if side > 0 else (c > c.shift(1))
    ent = step.rolling(days).sum().eq(days) & _trend(c, ma, side)
    m5, cv = c.rolling(5).mean().values, c.values
    ex = (lambda k: cv[k] > m5[k]) if side > 0 else (lambda k: cv[k] < m5[k])
    return ent, ex, side


def ibs(df, th=0.2, ma=0, side=1):
    """IBS = (cloture - bas) / (haut - bas). IBS < th -> achat ; sortie quand IBS > 1 - th ou cloture > plus haut de la veille."""
    c = df.close
    v = (c - df.low) / (df.high - df.low)
    ent = ((v < th) if side > 0 else (v > 1 - th)) & _trend(c, ma, side)
    vv, cv, ph, pl = v.values, c.values, df.high.shift(1).values, df.low.shift(1).values
    ex = (lambda k: vv[k] > 1 - th or cv[k] > ph[k]) if side > 0 else (lambda k: vv[k] < th or cv[k] < pl[k])
    return ent, ex, side


def tom(df, enter_before=1, exit_day=3, side=1):
    """Fin / debut de mois : achat a la cloture du 'enter_before'-ieme dernier jour de bourse du mois,
    revente a la cloture du 'exit_day'-ieme jour de bourse du mois suivant."""
    idx = df.index
    per = idx.to_period("M")
    pos_from_end = pd.Series(1, index=idx).groupby(per).transform("size") - pd.Series(1, index=idx).groupby(per).cumsum() + 1
    pos_from_start = pd.Series(1, index=idx).groupby(per).cumsum()
    ent = pos_from_end.eq(enter_before)
    ps = pos_from_start.values
    ex = lambda k: ps[k] == exit_day
    return ent, ex, side


FUNCS = dict(rsi2=rsi2, double7=double7, r3=r3, cumrsi=cumrsi, pctb=pctb, hilo3=hilo3, downdays=downdays, ibs=ibs, tom=tom)
# Grilles fixees AVANT le test (pre-inscription exp10). Le reglage central est le premier de chaque liste.
GRIDS = dict(
    rsi2=dict(th=[10, 5, 15], ma=[200, 0], exit_mode=["ma5", "rsi70"]),
    double7=dict(n=[7, 5, 10], ma=[200, 0]),
    r3=dict(th=[10, 15], ma=[200, 0]),
    cumrsi=dict(th=[35, 45, 25], ma=[200, 0]),
    pctb=dict(th=[0.2, 0.3], days=[3, 2], ma=[200, 0]),
    hilo3=dict(days=[3, 4], ma=[200, 0]),
    downdays=dict(days=[4, 3, 5], ma=[200, 0]),
    ibs=dict(th=[0.2, 0.15, 0.25], ma=[0, 200]),
    tom=dict(enter_before=[1, 4], exit_day=[3, 1]),
)
