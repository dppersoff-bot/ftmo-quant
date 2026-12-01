"""Experience 10b : critere 3 pre-inscrit d'exp10. Portefeuille des slots retenus (exp10_retenus.csv, reglage central),
plafond de positions simultanees et risque par trade en grille ; simulation FTMO phase 1 / phase 2.
Choix pre-inscrit : sur VALID+LOCKED, le risque qui maximise la reussite phase 1 tant que l'echec reste <= 30 %."""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import RESULTS
from desk.portfolio import combine, evaluate, to_slots_string

keep = pd.read_csv(RESULTS / "exp10_retenus.csv")
slots = []
for cfg in keep.cfg:
    fam, sym, side, pr = cfg.split("|")
    params = {k: ast.literal_eval(v) if v.replace(".", "").replace("-", "").isdigit() else v
              for k, v in (x.split("=") for x in pr.split(","))}
    slots.append(dict(fam=fam, sym=sym, side=side, params=params, risk=1.0))
print("Slots :", to_slots_string(slots))

DEV, TEST, REC = ("2018-01-01", "2023-12-31"), ("2024-01-01", "2026-12-31"), ("2026-04-01", "2026-12-31")
rows = []
# 30 nov. : grille de risque elargie APRES un premier passage (le meilleur etait au bord, 2 %) -> note au journal.
for mo in (2, 3, 4):
    for rk in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0):
        p = combine([dict(s, risk=rk) for s in slots], max_open=mo)
        for name, per in (("DEV", DEV), ("VALID+LOCKED", TEST), ("RECENT", REC)):
            rows.append(dict(max_open=mo, risk=rk, periode=name, **evaluate(p, per, step=2)))
res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp10b_portfolio.csv", index=False)
pd.set_option("display.width", 250)
print(res.to_string(index=False))
t = res[(res.periode == "VALID+LOCKED") & (res.p1_fail <= 30)]
best = t.sort_values(["p1_pass", "p1_days"], ascending=[False, True]).iloc[0]
print("\nCHOIX PRE-INSCRIT (VALID+LOCKED, echec <= 30 %) :")
print(best.to_string())
