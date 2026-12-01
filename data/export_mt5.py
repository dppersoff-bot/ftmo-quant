"""Exporte l'historique M1 depuis le terminal MT5 ouvert (lecture seule, aucun ordre).
Usage : python data/export_mt5.py [SYMBOLE ...]"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DATA, EXPORT_START, SYMBOLS, TERMINAL


def export(sym):
    if not mt5.symbol_select(sym, True):
        print(f"{sym}: symbole introuvable"); return
    frames, t, end = [], datetime(*EXPORT_START), datetime.now() + timedelta(days=1)
    while t < end:
        t2 = min(t + timedelta(days=20), end)
        r = mt5.copy_rates_range(sym, mt5.TIMEFRAME_M1, t, t2)
        if r is not None and len(r):
            frames.append(pd.DataFrame(r))
        t = t2
    if not frames:
        print(f"{sym}: aucune donnee ({mt5.last_error()})"); return
    df = pd.concat(frames).drop_duplicates("time").sort_values("time")
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df["spread_px"] = df["spread"] * mt5.symbol_info(sym).point
    df = df[["time", "open", "high", "low", "close", "tick_volume", "spread_px"]]
    df.to_parquet(DATA / f"{sym}_M1.parquet", index=False)
    print(f"{sym}: {len(df)} barres M1, {df.time.min():%Y-%m-%d} -> {df.time.max():%Y-%m-%d}")


if __name__ == "__main__":
    if not mt5.initialize(path=TERMINAL):
        sys.exit(f"Connexion MT5 impossible : {mt5.last_error()}")
    try:
        for s in sys.argv[1:] or SYMBOLS:
            export(s)
    finally:
        mt5.shutdown()
