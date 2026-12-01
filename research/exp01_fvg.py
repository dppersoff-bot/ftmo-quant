"""Experience 01 : les FVG ont-ils un avantage, et dans quelles conditions ?
Grille de reglages testee sur TRAIN ; les meilleurs sont verifies sur VALID.
LOCKED n'est utilise qu'avec --final (une seule fois, pour la decision).
Usage : python research/exp01_fvg.py [SYMBOLE] [--final]"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS, TRAIN, VALID
from engine.backtest import daily_atr, load, metrics, resample, simulate, split, yearly
from engine.ftmo import challenge_sim
from signals.fvg import fvg_signals

args = [a for a in sys.argv[1:] if not a.startswith("--")]
FINAL = "--final" in sys.argv
sym = args[0] if args else "US100.cash"

SESSIONS = {"ny_open": ("16:35", "18:30"), "silver_bullet": ("17:00", "18:00"),
            "ny_full": ("16:35", "21:30"), "london": ("10:05", "13:00")}   # heure serveur = Paris + 1h
GRID = dict(tf=["5min", "15min"], session=list(SESSIONS), entry=["edge", "mid"], stop_mode=["c1", "gap"],
            target_r=[1.5, 2.0, 3.0], bias=["none", "vwap", "open"])

m1 = load(sym)
atr = daily_atr(m1)
bars = {tf: resample(m1, tf) for tf in GRID["tf"]}
end_valid = pd.Timestamp(VALID[1]) + pd.Timedelta(days=1)

rows, keep = [], {}
for k, combo in enumerate(itertools.product(*GRID.values())):
    p = dict(zip(GRID.keys(), combo))
    sess = SESSIONS[p["session"]]
    sig = fvg_signals(bars[p["tf"]], atr, p["tf"], session=sess, entry=p["entry"], stop_mode=p["stop_mode"],
                      target_r=p["target_r"], bias=p["bias"],
                      sess_open="10:00" if p["session"] == "london" else "16:30")
    if not FINAL:
        sig = sig[sig.time < end_valid]
    tr = simulate(m1, sig, sym, str(k))
    mt, mv = metrics(split(tr, TRAIN)), metrics(split(tr, VALID))
    rows.append({"id": k, **p, **{f"tr_{a}": b for a, b in mt.items()}, **{f"va_{a}": b for a, b in mv.items()}})
    keep[k] = tr

res = pd.DataFrame(rows)
res.to_csv(RESULTS / f"exp01_fvg_{sym}.csv", index=False)

ok = res[res.tr_n >= 80]
good_tr = ok[ok.tr_PF >= 1.10]
good_both = good_tr[good_tr.va_PF >= 1.10]
print(f"{sym} | reglages testes : {len(res)} | assez de trades : {len(ok)} | "
      f"PF>=1.10 sur TRAIN : {len(good_tr)} | et sur VALID : {len(good_both)}")
print(f"reglages positifs sur VALID (tous) : {(res.va_PF > 1).mean():.0%}  (vers 50% = pas d'avantage)")
cols = ["id", "tf", "session", "entry", "stop_mode", "target_r", "bias", "tr_n", "tr_PF", "tr_avgR", "va_n", "va_PF", "va_avgR"]
print(ok.sort_values("tr_PF", ascending=False)[cols].head(12).to_string(index=False))

if len(good_both):
    best = good_both.sort_values("va_PF", ascending=False).iloc[0]
    tr = keep[int(best.id)]
    print(f"\nmeilleur sur les deux : id {int(best.id)} | par annee (R) : {yearly(tr)}")
    for rk in (0.5, 1.0):
        print(f"  challenge TRAIN+VALID risque {rk}% :", challenge_sim(tr[tr.entry_time < end_valid], rk))
    if FINAL:
        print("  LOCKED :", metrics(split(tr, LOCKED)), challenge_sim(split(tr, LOCKED), 1.0))
