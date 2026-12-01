"""Experience 06 : tri large, toutes familles sur un pied d'egalite (meme moteur, meme glissement).
Les trades de TOUTES les periodes sont sauvegardes (pour la rotation, exp07), mais seuls TRAIN et VALID sont affiches.
Score = min(PF TRAIN, PF VALID) avec au moins 60 trades en TRAIN et 40 en VALID."""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import RESULTS, TRAIN, VALID
from engine.backtest import daily_atr, load, metrics, resample, simulate, split
from signals.families import FUNCS, GRIDS, make_ctx
from signals.fvg import fvg_signals
from signals.mr import mr_trades
from signals.noise import noise_trades
from signals.orb import orb_signals

MARKETS = {"US100.cash": ("16:30", "22:55"), "US500.cash": ("16:30", "22:55"),
           "XAUUSD": ("16:30", "22:55"), "GER40.cash": ("10:00", "18:25")}
all_tr, rows = [], []


def add(fam, sym, params, tr):
    cfg = f"{fam}|{sym}|" + ",".join(f"{k}={v}" for k, v in params.items())
    mt, mv = metrics(split(tr, TRAIN)), metrics(split(tr, VALID))
    score = min(mt["PF"], mv["PF"]) if mt["n"] >= 60 and mv["n"] >= 40 else 0
    rows.append(dict(cfg=cfg, fam=fam, sym=sym, params=str(params), tr_n=mt["n"], tr_PF=mt["PF"],
                     va_n=mv["n"], va_PF=mv["PF"], score=score))
    if len(tr):
        all_tr.append(tr.assign(cfg=cfg)[["cfg", "entry_time", "exit_time", "r"]])


for sym, (op, fl) in MARKETS.items():
    m1 = load(sym)
    ctx = make_ctx(m1, op, fl)
    for fam, grid in GRIDS.items():
        for combo in itertools.product(*grid.values()):
            p = dict(zip(grid.keys(), combo))
            add(fam, sym, p, simulate(m1, FUNCS[fam](ctx, **p), sym))
    b15, atr = resample(m1, "15min"), daily_atr(m1)
    s0 = (pd.Timedelta(op + ":00") + pd.Timedelta("5min")).components
    win = (f"{s0.hours:02d}:{s0.minutes:02d}", f"{int(op[:2]) + 2:02d}:{op[3:]}")
    for bias in ("vwap", "none"):
        p = dict(bias=bias)
        add("fvg", sym, p, simulate(m1, fvg_signals(b15, atr, "15min", session=win, flat=fl, sess_open=op, entry="edge",
                                                    stop_mode="c1", bias=bias, target_r=2.0, expiry_bars=6,
                                                    min_gap_atr=0.03, max_per_day=2), sym))
    add("orb5", sym, {}, simulate(m1, orb_signals(ctx["b"], open_=op, flat=fl), sym))
    if sym.startswith("US"):
        add("noise", sym, {}, noise_trades(m1, sym))
        add("mr", sym, {}, mr_trades(m1, sym))
    print(f"{sym} fait", flush=True)

res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp06_screen.csv", index=False)
pd.concat(all_tr).to_parquet(RESULTS / "exp06_trades.parquet", index=False)

fam_stats = res.groupby("fam").agg(reglages=("cfg", "size"), positifs_VALID=("va_PF", lambda s: f"{(s > 1).mean():.0%}"),
                                   PF_VALID_median=("va_PF", "median"))
print("\nPar famille (part des reglages positifs sur VALID ; ~50% ou moins = pas d'avantage general) :")
print(fam_stats.sort_values("PF_VALID_median", ascending=False).to_string())
best = res.sort_values("score", ascending=False).groupby("fam").head(1)
print("\nMeilleur reglage de chaque famille (score = min PF TRAIN / VALID) :")
print(best[["fam", "sym", "params", "tr_n", "tr_PF", "va_n", "va_PF", "score"]].to_string(index=False))
print("\nTop 12 tous confondus :")
print(res.sort_values("score", ascending=False).head(12)[["fam", "sym", "params", "tr_PF", "va_PF", "score"]].to_string(index=False))
