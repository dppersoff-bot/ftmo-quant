"""Experience 09 : surcouches de risque sur le candidat exp08 (FVG US100 1 % + nuit US100 0,5 % + nuit or 0,5 %).
Pre-inscrite dans docs/journal.md le 30 nov. 2026 avant le test.
A = risque selon la volatilite (Moreira & Muir 2017) ; B = coupe-circuit sur la courbe de resultats ; C = A + B.
Aucun signal n'est modifie : seul le risque de chaque trade est multiplie par un facteur connu avant l'entree."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd

from config import DATA_CLEAN, LOCKED, RESULTS
from engine.backtest import load, metrics, split
from engine.ftmo import challenge_sim

PRE = ("2021-06-01", "2025-06-30")
RECENT = ("2026-04-01", "2026-12-31")


def clean(tr, sym):
    start, bad = DATA_CLEAN[sym]
    t = tr.copy()
    t["entry_time"], t["exit_time"] = pd.to_datetime(t.entry_time), pd.to_datetime(t.exit_time)
    t = t[t.entry_time >= pd.Timestamp(start)]
    return t[~t.entry_time.dt.to_period("M").astype(str).isin(bad)].sort_values("entry_time").reset_index(drop=True)


fvg = clean(pd.read_csv(RESULTS / "exp03_fvg_trades.csv"), "US100.cash")
T = pd.read_parquet(RESULTS / "exp06_trades.parquet")
nus = clean(T[T.cfg == "overnight|US100.cash|trend=False,stop_atr=1.0"], "US100.cash")
nxau = clean(T[T.cfg == "overnight|XAUUSD|trend=False,stop_atr=1.0"], "XAUUSD")
LEGS = [("fvg", fvg, "US100.cash", 1.0), ("nuit_US100", nus, "US100.cash", 0.5), ("nuit_or", nxau, "XAUUSD", 0.5)]

_close = {}


def vol_mult(tr, sym, n):
    """Facteur cible / vol, connu la veille de l'entree (decale d'un jour), borne 0,5-1,5."""
    if sym not in _close:
        _close[sym] = load(sym).close.resample("1D").last().dropna()
    ret = _close[sym].pct_change()
    vol = ret.rolling(n).std().shift(1)
    target = vol.expanding(min_periods=60).median()
    m = (target / vol).clip(0.5, 1.5)
    day = tr.entry_time.dt.normalize()
    full = m.reindex(m.index.union(pd.DatetimeIndex(day.unique()))).ffill()
    return full.reindex(day).fillna(1.0).values


def curve_mult(tr, n, k):
    """Risque plein si le R cumule (trades fantomes compris, seulement ceux fermes avant l'entree)
    est au-dessus de sa moyenne mobile sur n trades, sinon risque x k."""
    by_exit = tr.sort_values("exit_time")
    cum = by_exit.r.cumsum().values
    sma = pd.Series(cum).rolling(n).mean().values
    ex = by_exit.exit_time.values
    idx = np.searchsorted(ex, tr.entry_time.values, side="right")   # nb de trades fermes avant l'entree
    out = np.ones(len(tr))
    for i, j in enumerate(idx):
        if j >= n and cum[j - 1] < sma[j - 1]:
            out[i] = k
    return out


def build(vol_n=None, curve=None):
    parts = []
    for name, tr, sym, w in LEGS:
        m = np.ones(len(tr))
        if vol_n:
            m = m * vol_mult(tr, sym, vol_n)
        if curve:
            m = m * curve_mult(tr, *curve)
        parts.append(tr.assign(r=tr.r * w * m, leg=name))
    return pd.concat(parts, ignore_index=True)


VARIANTS = {"base": {}}
for n in (10, 20, 40):
    VARIANTS[f"A vol n={n}"] = dict(vol_n=n)
for n in (20, 50, 100):
    for k in (0.0, 0.5):
        VARIANTS[f"B courbe N={n} k={k}"] = dict(curve=(n, k))
VARIANTS["C vol20 + courbe50/0.5"] = dict(vol_n=20, curve=(50, 0.5))

rows = []
for name, kw in VARIANTS.items():
    p = build(**kw)
    cp, cl = challenge_sim(split(p, PRE), 1.0), challenge_sim(split(p, LOCKED), 1.0)
    rec = split(p, RECENT)
    rows.append({"variante": name,
                 "avant reussite %": cp["pass_pct"], "avant echec %": cp["fail_pct"], "avant jours": cp["med_days"],
                 "avant pire jour %": cp["worst_day"], "avant PF": metrics(split(p, PRE))["PF"],
                 "LOCKED reussite %": cl["pass_pct"], "LOCKED echec %": cl["fail_pct"], "LOCKED pire jour %": cl["worst_day"],
                 "depuis avr. 2026 %": round(rec.r.sum(), 2),
                 "dont FVG %": round(rec[rec.leg == "fvg"].r.sum(), 2)})
res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp09_overlays.csv", index=False)
pd.set_option("display.width", 250)
print("Risque nominal 1 % (FVG) / 0,5 % (nuits). P/L en % du capital.")
print(res.to_string(index=False))
