"""Experience 07 : ouverture de LOCKED pour une liste de candidats FIXEE AVANT de la regarder (24 nov. 2026),
plus la rotation adaptative (idee de Dorian) qui choisit chaque mois les reglages qui ont le mieux marche recemment.
Candidats fixes :
  A  FVG US100 (reference)
  B  Cassure du range d'ouverture 30 min apres journee NR7, sortie a la cloture : US100 + US500 + or
  C  Tendance lente : cloture > plus haut 20 jours, achat seulement, sortie apres 15 jours ou stop : US100 + US500 + GER40
  D  Derive de nuit sans filtre, stop 1 ATR : 4 marches
  E  Portefeuille B + C + D
  R1 Rotation : chaque mois, les 3 reglages (parmi tous ceux de exp06) au meilleur total R sur 6 mois
  R2 Rotation : chaque mois, les 5 meilleurs sur 12 mois"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS
from engine.backtest import metrics, split
from engine.ftmo import challenge_sim

T = pd.read_parquet(RESULTS / "exp06_trades.parquet")
T["exit_time"] = pd.to_datetime(T.exit_time)
pick = lambda fam, syms, params: T[T.cfg.isin([f"{fam}|{s}|{params}" for s in syms])]
CAND = {
    "A FVG US100": pick("fvg", ["US100.cash"], "bias=vwap"),
    "B NR7 cassure": pick("range_break", ["US100.cash", "US500.cash", "XAUUSD"], "or_min=30,nr_only=True,target_r=100.0"),
    "C tendance 20j": pick("donchian", ["US100.cash", "US500.cash", "GER40.cash"], "n=20,long_only=True,hold_days=15"),
    "D derive de nuit": pick("overnight", ["US100.cash", "US500.cash", "XAUUSD", "GER40.cash"], "trend=False,stop_atr=1.0"),
}
CAND["E B+C+D"] = pd.concat([CAND["B NR7 cassure"], CAND["C tendance 20j"], CAND["D derive de nuit"]])


def rotation(top, look_m, min_n=8):
    out = []
    for m0 in pd.date_range("2022-01-01", "2026-11-01", freq="MS"):
        past = T[(T.exit_time < m0) & (T.exit_time >= m0 - pd.DateOffset(months=look_m))]
        g = past.groupby("cfg").r.agg(["sum", "size"])
        chosen = g[(g["size"] >= min_n) & (g["sum"] > 0)].sort_values("sum", ascending=False).head(top).index
        out.append(T[T.cfg.isin(chosen) & (T.entry_time >= m0) & (T.entry_time < m0 + pd.DateOffset(months=1))])
    return pd.concat(out)


CAND["R1 rotation 3/6m"] = rotation(3, 6)
CAND["R2 rotation 5/12m"] = rotation(5, 12)

pre = ("2022-01-01", "2025-06-30")
rows = []
for name, tr in CAND.items():
    tr = tr.sort_values("entry_time")
    mp, ml = metrics(split(tr, pre)), metrics(split(tr, LOCKED))
    yr = tr.groupby(tr.entry_time.dt.year).r.sum().round(0).astype(int).to_dict()
    row = dict(strategie=name, PF_2022_mi2025=mp["PF"], PF_LOCKED=ml["PF"], n_LOCKED=ml["n"],
               R_par_an=" ".join(f"{k % 100}:{v:+d}" for k, v in yr.items()))
    for rk in (0.5, 1.0):
        cp, cl = challenge_sim(split(tr, pre), rk), challenge_sim(split(tr, LOCKED), rk)
        row[f"reussite {rk}% avant/LOCKED"] = f"{cp['pass_pct']}% / {cl['pass_pct']}%"
        row[f"pire jour {rk}%"] = min(cp.get("worst_day") or 0, cl.get("worst_day") or 0)
        row[f"jours median LOCKED {rk}%"] = cl["med_days"]
    rows.append(row)
res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp07_final_vs_rotation.csv", index=False)
pd.set_option("display.width", 250)
print(res.to_string(index=False))
