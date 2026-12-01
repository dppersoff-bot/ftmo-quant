"""Experience 02 : robustesse de la famille FVG retenue en exp01
(15 min, ouverture NY, entree au bord, stop bougie 1, filtre VWAP).
On fait varier les reglages voisins, le glissement (x1, x2) et le marche.
Sortie : une ligne par (marche, glissement) = part des voisins positifs + PF median. LOCKED non utilise."""
import importlib
import itertools
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

import config
from config import RESULTS, TRAIN, VALID

NEIGH = dict(target_r=[1.5, 2.0, 3.0], expiry_bars=[3, 6, 12], min_gap_atr=[0.0, 0.03, 0.06], max_per_day=[1, 2, 3])
BASE = dict(target_r=2.0, expiry_bars=6, min_gap_atr=0.03, max_per_day=2)
end_valid = pd.Timestamp(VALID[1]) + pd.Timedelta(days=1)
rows = []
for slip in ("1", "2"):
    os.environ["FQ_SLIP_MULT"] = slip
    importlib.reload(config)
    import engine.backtest as bt
    importlib.reload(bt)
    from signals.fvg import fvg_signals
    for sym in sys.argv[1:] or ["US100.cash", "US500.cash", "US30.cash"]:
        m1 = bt.load(sym); atr = bt.daily_atr(m1); b = bt.resample(m1, "15min")
        for combo in itertools.product(*NEIGH.values()):
            p = dict(zip(NEIGH.keys(), combo))
            sig = fvg_signals(b, atr, "15min", session=("16:35", "18:30"), entry="edge", stop_mode="c1", bias="vwap", **p)
            tr = bt.simulate(m1, sig[sig.time < end_valid], sym)
            mt, mv = bt.metrics(bt.split(tr, TRAIN)), bt.metrics(bt.split(tr, VALID))
            rows.append(dict(sym=sym, slip=slip, base=p == BASE, **p, tr_PF=mt["PF"], tr_n=mt["n"],
                             va_PF=mv["PF"], va_n=mv["n"]))
res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp02_fvg_robust.csv", index=False)
g = res.groupby(["sym", "slip"])
summ = pd.DataFrame({"voisins": g.size(), "TRAIN>1": g.tr_PF.apply(lambda s: f"{(s > 1).mean():.0%}"),
                     "VALID>1": g.va_PF.apply(lambda s: f"{(s > 1).mean():.0%}"),
                     "PF_tr_med": g.tr_PF.median(), "PF_va_med": g.va_PF.median()})
base = res[res.base].set_index(["sym", "slip"])[["tr_n", "tr_PF", "va_n", "va_PF"]]
print(summ.join(base, how="left").to_string())
