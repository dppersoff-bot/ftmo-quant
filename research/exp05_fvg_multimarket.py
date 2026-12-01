"""Experience 05 : la regle FVG centrale (fixee en exp03 sur US100) appliquee TELLE QUELLE a tous les marches.
Regle de selection decidee AVANT de voir LOCKED : on garde les marches ou PF VALID > 1,0.
Puis portefeuille multi-marches (meme risque par trade) : challenges sur TRAIN+VALID et sur LOCKED."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS, TRAIN, VALID
from engine.backtest import daily_atr, load, metrics, resample, simulate, split
from engine.ftmo import challenge_sim
from signals.fvg import fvg_signals

RULE = dict(session=("16:35", "18:30"), entry="edge", stop_mode="c1", bias="vwap", target_r=2.0,
            expiry_bars=6, min_gap_atr=0.03, max_per_day=2)
trades, kept = {}, []
for sym in ["US100.cash", "GER40.cash", "XAUUSD", "US500.cash", "US30.cash", "EURUSD"]:
    m1 = load(sym)
    tr = simulate(m1, fvg_signals(resample(m1, "15min"), daily_atr(m1), "15min", **RULE), sym, sym)
    tr.to_csv(RESULTS / f"exp05_fvg_{sym}.csv", index=False)
    mv = metrics(split(tr, VALID))
    if mv["PF"] > 1.0:
        kept.append(sym); trades[sym] = tr
    print(f"{sym:11} TRAIN {metrics(split(tr, TRAIN))['PF']:.2f} | VALID {mv['PF']:.2f} (n={mv['n']}) | "
          f"LOCKED {metrics(split(tr, LOCKED))['PF']:.2f} | {'GARDE' if sym in kept else 'exclu'}")

port = pd.concat(trades.values()).sort_values("entry_time")
dj = pd.concat({k: v.groupby(v.entry_time.dt.normalize()).r.sum() for k, v in trades.items()}, axis=1).fillna(0)
import numpy as np
cm = dj.corr().values
print("marches gardes :", kept, "| correlation moyenne :", round(float(cm[~np.eye(len(kept), dtype=bool)].mean()), 2) if len(kept) > 1 else "-")
pre = (TRAIN[0], VALID[1])
print("portefeuille | TRAIN+VALID", metrics(split(port, pre)), "| LOCKED", metrics(split(port, LOCKED)))
for rk in (0.4, 0.5, 0.75):
    print(f"challenge risque {rk}%/trade | TRAIN+VALID {challenge_sim(split(port, pre), rk)} | LOCKED {challenge_sim(split(port, LOCKED), rk)}")
