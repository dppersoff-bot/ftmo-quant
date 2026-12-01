"""Experience 10 : corpus Connors + effets documentes sur barres D1 longues, ~20 marches, achat et vente.
Pre-inscrite dans docs/journal.md (30 nov. 2026). Sorties : results/exp10_screen.csv, exp10_trades.parquet, exp10_retenus.csv."""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from config import RESULTS
from engine.backtest import metrics, split
from engine.daily import D1, load_d1, run
from signals.connors import FUNCS, GRIDS

DEV, VAL, LOCK, REC = ("2018-01-01", "2023-12-31"), ("2024-01-01", "2025-06-30"), ("2025-07-01", "2026-12-31"), ("2026-04-01", "2026-12-31")
SYMS = sorted(p.stem for p in D1.glob("*.parquet"))

rows, trades = [], []
for sym in SYMS:
    df = load_d1(sym)
    if len(df) < 900:
        continue
    for fam, grid in GRIDS.items():
        central = {k: v[0] for k, v in grid.items()}
        for combo in itertools.product(*grid.values()):
            p = dict(zip(grid.keys(), combo))
            for side in ((1,) if fam == "tom" else (1, -1)):
                ent, ex, sd = FUNCS[fam](df, side=side, **p)
                tr = run(df, sym, ent, ex, side=sd, tag=fam)
                cfg = f"{fam}|{sym}|{'L' if side > 0 else 'S'}|" + ",".join(f"{k}={v}" for k, v in p.items())
                m = {n: metrics(split(tr, per)) for n, per in (("dev", DEV), ("val", VAL), ("lock", LOCK), ("rec", REC))}
                rows.append(dict(cfg=cfg, fam=fam, sym=sym, side="L" if side > 0 else "S", central=(p == central),
                                 **{f"{n}_{k}": m[n][k] for n in m for k in ("n", "PF", "totR")}))
                if len(tr):
                    trades.append(tr.assign(cfg=cfg))
    print(sym, "fait", flush=True)

res = pd.DataFrame(rows)
res.to_csv(RESULTS / "exp10_screen.csv", index=False)
pd.concat(trades).to_parquet(RESULTS / "exp10_trades.parquet", index=False)
pd.set_option("display.width", 250)

# Critere 1 : la famille a-t-elle un avantage general ?
ok = res[(res.val_n >= 10) & (res.lock_n >= 5)]
fam = ok.groupby(["fam", "side"]).agg(combos=("cfg", "size"),
                                       pos_val=("val_PF", lambda s: round((s > 1).mean() * 100)),
                                       pos_lock=("lock_PF", lambda s: round((s > 1).mean() * 100)),
                                       pos_rec=("rec_PF", lambda s: round((s > 1).mean() * 100)),
                                       PF_val_med=("val_PF", "median"), PF_lock_med=("lock_PF", "median"))
fam["famille_reelle"] = (fam.pos_val >= 60) & (fam.pos_lock >= 60)
print("\nCRITERE 1 - part des combinaisons positives (%) :")
print(fam.sort_values(["famille_reelle", "pos_lock"], ascending=False).to_string())

# Critere 2 : marches retenus (reglage central)
real = set(fam[fam.famille_reelle].index)
c = res[res.central & res.apply(lambda x: (x.fam, x.side) in real, axis=1)]
keep = c[(c.dev_n >= 40) & (c.dev_PF >= 1.15) & (c.val_PF >= 1.10) & (c.lock_PF >= 1.0)]
keep.to_csv(RESULTS / "exp10_retenus.csv", index=False)
print(f"\nCRITERE 2 - {len(keep)} (famille, marche) retenus :")
print(keep[["cfg", "dev_n", "dev_PF", "val_n", "val_PF", "lock_n", "lock_PF", "rec_n", "rec_PF"]].to_string(index=False))
