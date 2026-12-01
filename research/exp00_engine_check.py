"""Controle du moteur : l'ORB 5 min sur US100 doit ressembler au resultat du testeur MT5
(PF ~1,15 en 2022-2024 et ~1,14 en 2025-2026)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import RESULTS
from engine.backtest import load, metrics, resample, simulate, yearly
from engine.ftmo import challenge_sim
from signals.orb import orb_signals

sym = sys.argv[1] if len(sys.argv) > 1 else "US100.cash"
m1 = load(sym)
tr = simulate(m1, orb_signals(resample(m1, "5min")), sym, "orb5")
tr.to_csv(RESULTS / f"exp00_orb5_{sym}.csv", index=False)
for name, (a, b) in {"2022-2024": ("2022-01-01", "2024-12-31"), "2025-2026": ("2025-01-01", "2026-12-31")}.items():
    x = tr[(tr.entry_time >= a) & (tr.entry_time <= pd.Timestamp(b) + pd.Timedelta(days=1))]
    print(name, metrics(x))
print("par annee (R):", yearly(tr))
for rk in (0.3, 0.5):
    print(f"challenge risque {rk}% :", challenge_sim(tr, rk))
