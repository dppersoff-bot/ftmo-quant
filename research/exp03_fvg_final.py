"""Experience 03 : ouverture UNIQUE de la periode LOCKED pour le reglage central FVG fixe a l'avance
(15 min, ouverture NY 16:35-18:30, bord, stop bougie 1, VWAP, objectif 2R, validite 6 bougies, trou >= 0,03 ATR,
2 signaux max par jour). Inclut le glissement standard. Ne pas modifier le reglage apres avoir vu ce resultat."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS, TRAIN, VALID
from engine.backtest import daily_atr, load, metrics, resample, simulate, split, yearly
from engine.ftmo import challenge_sim
from signals.fvg import fvg_signals
from signals.orb import orb_signals

sym = "US100.cash"
m1 = load(sym)
sig = fvg_signals(resample(m1, "15min"), daily_atr(m1), "15min", session=("16:35", "18:30"), entry="edge",
                  stop_mode="c1", bias="vwap", target_r=2.0, expiry_bars=6, min_gap_atr=0.03, max_per_day=2)
fvg = simulate(m1, sig, sym, "fvg")
fvg.to_csv(RESULTS / "exp03_fvg_trades.csv", index=False)
for name, per in (("TRAIN", TRAIN), ("VALID", VALID), ("LOCKED", LOCKED)):
    print(f"{name:6}", metrics(split(fvg, per)))
print("par annee (R):", yearly(fvg))
locked = split(fvg, LOCKED)
for rk in (0.5, 0.75, 1.0):
    print(f"challenge risque {rk}% | tout : {challenge_sim(fvg, rk)} | LOCKED : {challenge_sim(locked, rk)}")

# Portefeuille FVG + ORB 5 min (ORB pese 0,4 fois le risque FVG). Correlation journaliere en R.
orb = simulate(m1, orb_signals(resample(m1, "5min")), sym, "orb")
dj = lambda t: t.groupby(t.entry_time.dt.normalize()).r.sum()
both = pd.concat([dj(fvg), dj(orb)], axis=1).fillna(0)
print(f"correlation journaliere FVG/ORB : {both.corr().iloc[0, 1]:.2f}")
orb_w = orb.assign(r=orb.r * 0.4)
port = pd.concat([fvg, orb_w]).sort_values("entry_time")
print("portefeuille FVG+ORB | tout :", metrics(port), "| LOCKED :", metrics(split(port, LOCKED)))
for rk in (0.75, 1.0):
    print(f"challenge portefeuille risque FVG {rk}% | tout : {challenge_sim(port, rk)} | LOCKED : {challenge_sim(split(port, LOCKED), rk)}")
