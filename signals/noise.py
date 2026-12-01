"""Momentum intraday 'zone de bruit' (Zarattini, Aziz, Barbon 2024), version du bot MT5.
Decision toutes les 30 min : achat si le prix sort au-dessus de la zone de bruit ET du VWAP, vente symetrique ;
sortie quand le prix revient dans la zone ou repasse le VWAP ; stop dur a sl_atr x ATR ; tout ferme a 'flat'.
Renvoie directement les trades (en R, R = stop dur), glissement et spread inclus."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SLIPPAGE
from engine.backtest import daily_atr
from signals.util import hm

COLS = ["entry_time", "exit_time", "dir", "entry", "stop", "exit", "r", "how", "tag"]


def noise_trades(m1, sym, open_="16:30", close_="23:00", first="17:00", last_entry="22:00", flat="22:55",
                 step=30, lookback=14, mult=1.0, sl_atr=0.6, max_trades=4):
    slip = SLIPPAGE.get(sym, 0.0)
    atr = daily_atr(m1)
    day = m1.index.normalize()
    mins = ((m1.index - day) / pd.Timedelta(minutes=1)).astype(int)
    o0, cl, fl = int(hm(open_).total_seconds() // 60), int(hm(close_).total_seconds() // 60), int(hm(flat).total_seconds() // 60)
    keep = (mins >= o0) & (mins <= cl)
    x = m1[keep].copy(); x["d"] = day[keep]; x["m"] = mins[keep]
    tab = {c: x.pivot_table(index="d", columns="m", values=c) for c in ("open", "high", "low", "close", "spread_px")}
    tv = x.assign(tp=(x.high + x.low + x.close) / 3 * x.tick_volume).pivot_table(index="d", columns="m", values=["tp", "tick_volume"])
    cum_tp, cum_v = tv["tp"].fillna(0).cumsum(axis=1), tv["tick_volume"].fillna(0).cumsum(axis=1)
    days = tab["open"].index
    if o0 not in tab["open"].columns:
        return pd.DataFrame(columns=COLS)
    dopen = tab["open"][o0]
    prev_close = tab["close"].loc[:, :cl - 1].ffill(axis=1).iloc[:, -1].shift(1)
    cks = list(range(int(hm(first).total_seconds() // 60), fl, step))
    move = pd.DataFrame({k: (tab["close"].get(k - 1) / dopen - 1).abs() for k in cks})
    sigma = move.rolling(lookback, min_periods=lookback // 2).mean().shift(1) * mult
    H, L, C, S = (tab[c].values for c in ("high", "low", "close", "spread_px"))
    col = {m: i for i, m in enumerate(tab["close"].columns)}
    out = []
    for di, d in enumerate(days):
        a = atr.get(d, np.nan)
        if np.isnan(a) or np.isnan(dopen.iloc[di]) or np.isnan(prev_close.iloc[di]):
            continue
        hi_ref, lo_ref = max(dopen.iloc[di], prev_close.iloc[di]), min(dopen.iloc[di], prev_close.iloc[di])
        pos, entry, stop, t_in, last_m, n = 0, 0.0, 0.0, None, None, 0
        for k in cks + [fl]:
            j = col.get(k - 1)
            if j is None or np.isnan(C[di, j]):
                continue
            c, sp = C[di, j], (S[di, j] if not np.isnan(S[di, j]) else 0.0)
            if pos:
                a0, b0 = col.get(last_m, j), j + 1
                hh, ll, ss = H[di, a0:b0], L[di, a0:b0], np.nan_to_num(S[di, a0:b0])
                hit = (ll <= stop) if pos > 0 else (hh + ss >= stop)
                if np.nanmax(hit) if len(hit) else False:
                    px = stop - pos * slip
                    out.append((t_in, d + pd.Timedelta(minutes=k), pos, entry, stop, px, (px - entry) * pos / (sl_atr * a), "stop", "noise"))
                    pos = 0
            sg = sigma.iloc[di].get(k, np.nan) if k != fl else np.nan
            up, lo = hi_ref * (1 + sg), lo_ref * (1 - sg)
            v = cum_v.iloc[di].get(k - 1, 0.0)
            vw = cum_tp.iloc[di].get(k - 1, 0.0) / v if v > 0 else np.nan
            if pos and (k == fl or (pos > 0 and not c >= max(up, vw)) or (pos < 0 and not c <= min(lo, vw))):
                px = c - slip if pos > 0 else c + sp + slip
                out.append((t_in, d + pd.Timedelta(minutes=k), pos, entry, stop, px, (px - entry) * pos / (sl_atr * a), "exit", "noise"))
                pos = 0
            if not pos and k != fl and k <= int(hm(last_entry).total_seconds() // 60) and n < max_trades and not np.isnan(sg):
                dr = 1 if (c > up and c > vw) else (-1 if (c < lo and c < vw) else 0)
                if dr:
                    entry = c + sp + slip if dr > 0 else c - slip
                    pos, stop, t_in, n = dr, entry - dr * sl_atr * a, d + pd.Timedelta(minutes=k), n + 1
            last_m = k
    return pd.DataFrame(out, columns=COLS)
