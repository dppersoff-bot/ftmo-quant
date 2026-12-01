"""Achat des replis RSI(2) (Connors), version du bot MT5. Decision chaque jour a 'dec' (juste avant la cloture US) :
achat si RSI(2) < rsi_lo et prix > moyenne 200 jours ; sortie a 'dec' si prix > plus haut de la veille, RSI > exit_rsi
ou apres max_hold jours ; stop dur a sl_atr x ATR. Renvoie les trades (en R), glissement et spread inclus."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SLIPPAGE
from engine.backtest import daily_atr
from signals.util import hm

COLS = ["entry_time", "exit_time", "dir", "entry", "stop", "exit", "r", "how", "tag"]


def rsi(p, n=2):
    d = p.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def mr_trades(m1, sym, dec="22:50", rsi_lo=15.0, exit_rsi=70.0, max_hold=5, sl_atr=2.0, ma=200):
    slip = SLIPPAGE.get(sym, 0.0)
    atr = daily_atr(m1)
    dd = m1.resample("1D").agg({"high": "max", "low": "min"}).dropna()
    t_dec = m1.index.normalize() + hm(dec) - pd.Timedelta(minutes=1)
    at = m1[m1.index == t_dec]
    P = pd.Series(at.close.values, index=at.index.normalize())
    SP = pd.Series(at.spread_px.values, index=P.index)
    R, M = rsi(P), P.rolling(ma).mean() if ma else P * 0
    prevH = dd.high.shift(1).reindex(P.index)
    t, lo, hi = m1.index.values, m1.low.values, m1.high.values
    out, pos = [], None
    for i, d in enumerate(P.index):
        now = d + hm(dec)
        if pos:
            a, b = np.searchsorted(t, np.datetime64(pos["t"])), np.searchsorted(t, np.datetime64(now))
            hit = np.where(lo[a:b] <= pos["stop"])[0]
            if len(hit):
                px = pos["stop"] - slip
                out.append((pos["t"], pd.Timestamp(t[a + hit[0]]), 1, pos["e"], pos["stop"], px, (px - pos["e"]) / pos["R"], "stop", "mr"))
                pos = None
            elif P.iloc[i] > prevH.iloc[i] or R.iloc[i] > exit_rsi or (d - pos["t"].normalize()).days >= max_hold:
                px = P.iloc[i] - slip
                out.append((pos["t"], now, 1, pos["e"], pos["stop"], px, (px - pos["e"]) / pos["R"], "exit", "mr"))
                pos = None
        a_ = atr.get(d, np.nan)
        if pos is None and not np.isnan(a_) and R.iloc[i] < rsi_lo and (not ma or P.iloc[i] > M.iloc[i]):
            e = P.iloc[i] + SP.iloc[i] + slip
            pos = dict(t=now, e=e, stop=e - sl_atr * a_, R=sl_atr * a_)
    return pd.DataFrame(out, columns=COLS)
