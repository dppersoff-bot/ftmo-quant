"""Experience 04 : les 4 strategies US100 dans le meme moteur (glissement inclus), puis recherche
du meilleur dosage. Le dosage est CHOISI sur TRAIN+VALID uniquement ; LOCKED est seulement affiche.
(Attention : LOCKED n'est vierge que pour les FVG ; momentum, ORB et replis ont deja ete vus dans MT5.)"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import LOCKED, RESULTS, TRAIN, VALID
from engine.backtest import daily_atr, load, metrics, resample, simulate, split
from engine.ftmo import challenge_sim
from signals.fvg import fvg_signals
from signals.mr import mr_trades
from signals.noise import noise_trades
from signals.orb import orb_signals

sym = "US100.cash"
m1 = load(sym)
S = {
    "fvg": simulate(m1, fvg_signals(resample(m1, "15min"), daily_atr(m1), "15min", session=("16:35", "18:30"),
                                    entry="edge", stop_mode="c1", bias="vwap", target_r=2.0, expiry_bars=6,
                                    min_gap_atr=0.03, max_per_day=2), sym, "fvg"),
    "noise": noise_trades(m1, sym),
    "mr": mr_trades(m1, sym),
    "orb": simulate(m1, orb_signals(resample(m1, "5min")), sym, "orb"),
}
pre = (TRAIN[0], VALID[1])
for k, tr in S.items():
    tr.to_csv(RESULTS / f"exp04_{k}.csv", index=False)
    print(f"{k:5} | TRAIN+VALID {metrics(split(tr, pre))} | LOCKED {metrics(split(tr, LOCKED))}")

dj = pd.concat({k: v.groupby(v.entry_time.dt.normalize()).r.sum() for k, v in S.items()}, axis=1).fillna(0)
print("correlations journalieres :\n" + dj.corr().round(2).to_string())

W = dict(fvg=[1.0], noise=[0, 0.5, 1.0, 1.5], mr=[0, 0.5, 1.0], orb=[0, 0.4])
rows = []
for combo in itertools.product(*W.values()):
    w = dict(zip(W.keys(), combo))
    port = pd.concat([S[k].assign(r=S[k].r * wk) for k, wk in w.items() if wk > 0]).sort_values("entry_time")
    for base in (0.75, 1.0):
        cp, cl = challenge_sim(split(port, pre), base), challenge_sim(split(port, LOCKED), base)
        rows.append(dict(**w, risk=base, pre_pass=cp["pass_pct"], pre_fail=cp["fail_pct"], pre_days=cp["med_days"],
                         locked_pass=cl["pass_pct"], locked_fail=cl["fail_pct"], locked_days=cl["med_days"],
                         worst_day=min(cp["worst_day"], cl["worst_day"])))
res = pd.DataFrame(rows).sort_values(["pre_pass", "pre_fail"], ascending=[False, True])
res.to_csv(RESULTS / "exp04_portfolio.csv", index=False)
print("\nmeilleurs dosages (choisis sur TRAIN+VALID, LOCKED affiche pour info) :")
print(res.head(10).to_string(index=False))
print("\nFVG seul pour comparaison :")
print(res[(res.noise == 0) & (res.mr == 0) & (res.orb == 0)].to_string(index=False))
