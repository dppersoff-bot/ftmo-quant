"""Strategies de Raschke & Connors, « Street Smarts » (1995), adaptees en barres D1 (entree et sortie a la cloture).
Pre-inscription : docs/journal.md, exp11. Fiche : docs/bibliotheque.md (veille 30 nov. 2026).
Signature commune : f(df, side=1, **params) -> (entries: Series bool, exit_fn(k) -> bool, side)."""
import numpy as np
import pandas as pd


def _trend(c, ma, side):
    if not ma:
        return pd.Series(True, index=c.index)
    m = c.rolling(ma).mean()
    return (c > m) if side > 0 else (c < m)


def tsoup1(df, n=20, g=3, ma=0, side=1):
    """Turtle Soup Plus One, version cloture.
    Jour 1 : cloture <= ancien plus bas de n jours (plus bas des n barres finissant la veille), plus bas vieux d'au moins g barres.
    Jour 2 : achat a la cloture si elle repasse au-dessus de cet ancien plus bas. Vente = miroir au plus haut.
    Sortie : cloture au-dessus du plus haut de la veille (au-dessous du plus bas de la veille en vente)."""
    c, h, l = df.close, df.high, df.low
    if side > 0:
        lvl = l.rolling(n).min().shift(1)
        pos = l.rolling(n).apply(np.argmin, raw=True).shift(1)
        day1 = c <= lvl
    else:
        lvl = h.rolling(n).max().shift(1)
        pos = h.rolling(n).apply(np.argmax, raw=True).shift(1)
        day1 = c >= lvl
    age = n - pos                       # 1 = extreme fait la veille du jour 1
    setup = day1 & (age >= g)
    back = (c > lvl.shift(1)) if side > 0 else (c < lvl.shift(1))
    ent = setup.shift(1, fill_value=False).astype(bool) & back & _trend(c, ma, side)
    cv, ph, pl = c.values, h.shift(1).values, l.shift(1).values
    ex = (lambda k: cv[k] > ph[k]) if side > 0 else (lambda k: cv[k] < pl[k])
    return ent.fillna(False), ex, side


def r8020(df, b=0.2, f=1, ma=0, side=1):
    """80-20, version cloture (exp12).
    Jour 1 : ouverture dans les b hauts du range, cloture dans les b bas (miroir en vente), range > moyenne 20 j precedents si f.
    Jour 2 : le plus bas casse celui du jour 1 et la cloture revient au-dessus -> achat a la cloture.
    Sortie : cloture au-dessus du plus haut de la veille (au-dessous du plus bas de la veille en vente)."""
    o, h, l, c = df.open, df.high, df.low, df.close
    rng = (h - l).replace(0, np.nan)
    po, pc = (o - l) / rng, (c - l) / rng
    day1 = ((po >= 1 - b) & (pc <= b)) if side > 0 else ((po <= b) & (pc >= 1 - b))
    if f:
        day1 &= rng > rng.rolling(20).mean().shift(1)
    if side > 0:
        day2 = (l < l.shift(1)) & (c > l.shift(1))
    else:
        day2 = (h > h.shift(1)) & (c < h.shift(1))
    ent = day1.shift(1, fill_value=False).astype(bool) & day2 & _trend(c, ma, side)
    cv, ph, pl = c.values, h.shift(1).values, l.shift(1).values
    ex = (lambda k: cv[k] > ph[k]) if side > 0 else (lambda k: cv[k] < pl[k])
    return ent.fillna(False), ex, side


FUNCS = dict(tsoup1=tsoup1, r8020=r8020)
# Grilles fixees AVANT le test (pre-inscriptions exp11, exp12). Reglage central en premier.
GRIDS = dict(tsoup1=dict(n=[20, 10, 30], g=[3, 4], ma=[0, 200]),
             r8020=dict(b=[0.2, 0.25, 0.15], f=[1, 0], ma=[0, 200]))
