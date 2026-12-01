"""Experience 08 : FVG US100 (seance) + derive de nuit (hors seance). Combinaison decidee APRES LOCKED (exp07),
donc le chiffre LOCKED est optimiste. Variantes de marches pour la nuit et de dosage."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS
from engine.backtest import metrics, split
from engine.ftmo import challenge_sim

T = pd.read_parquet(RESULTS / "exp06_trades.parquet")
T["exit_time"] = pd.to_datetime(T.exit_time)
fvg = T[T.cfg == "fvg|US100.cash|bias=vwap"]
night = {s: T[T.cfg == f"overnight|{s}|trend=False,stop_atr=1.0"] for s in ["US100.cash", "US500.cash", "XAUUSD", "GER40.cash"]}
for s, x in night.items():
    print(f"nuit {s:10} PF 2022 {metrics(split(x, ('2022-01-01', '2022-12-31')))['PF']} | avant {metrics(split(x, ('2021-06-01', '2025-06-30')))['PF']} | LOCKED {metrics(split(x, LOCKED))['PF']}")
dj = pd.concat({"fvg": fvg.groupby(fvg.exit_time.dt.normalize()).r.sum(),
                "nuit_US100": night["US100.cash"].groupby(night["US100.cash"].exit_time.dt.normalize()).r.sum()}, axis=1).fillna(0)
print("correlation journaliere FVG / nuit US100 :", round(dj.corr().iloc[0, 1], 2))

pre = ("2021-06-01", "2025-06-30")
y22 = ("2022-01-01", "2022-12-31")
VARIANTS = {
    "FVG seul": [(fvg, 1.0)],
    "nuit US100 seule": [(night["US100.cash"], 1.0)],
    "FVG + nuit US100": [(fvg, 1.0), (night["US100.cash"], 0.5)],
    "FVG + nuit US100 + or": [(fvg, 1.0), (night["US100.cash"], 0.5), (night["XAUUSD"], 0.5)],
    "FVG + nuit 4 marches": [(fvg, 1.0)] + [(x, 0.3) for x in night.values()],
}
rows = []
for name, parts in VARIANTS.items():
    port = pd.concat([x.assign(r=x.r * w) for x, w in parts])
    row = dict(variante=name)
    for rk in (0.75, 1.0):
        cp, c22, cl = (challenge_sim(split(port, p), rk) for p in (pre, y22, LOCKED))
        row[f"{rk}% avant"] = f"{cp['pass_pct']}%/{cp['fail_pct']}%"
        row[f"{rk}% 2022"] = f"{c22['pass_pct']}%/{c22['fail_pct']}%"
        row[f"{rk}% LOCKED"] = f"{cl['pass_pct']}%/{cl['fail_pct']}% ({cl['med_days']} j)"
        row[f"{rk}% pire jour"] = min(cp["worst_day"], cl["worst_day"])
    rows.append(row)
pd.set_option("display.width", 250)
print("\nreussite / echec des challenges (jours medians pour reussir) :")
print(pd.DataFrame(rows).to_string(index=False))
