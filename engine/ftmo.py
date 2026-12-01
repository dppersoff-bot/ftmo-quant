"""Simulation de challenges FTMO a partir d'une liste de trades (en R) et d'un risque par trade (%).
On lance un challenge a plusieurs dates de depart et on compte reussites / echecs."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import FTMO


def daily_series(tr, risk_pct):
    """Par jour FTMO : P/L du jour (%) et pire point intrajournalier estime (%)."""
    t = tr.sort_values("exit_time")   # le gain ou la perte compte le jour ou le trade se ferme (positions de plusieurs jours)
    day = (pd.to_datetime(t.exit_time) - pd.Timedelta(hours=FTMO["reset_hour"])).dt.normalize()
    pnl = t.r.astype(float) * risk_pct
    cum_after = pnl.groupby(day).cumsum()
    cum_before = cum_after - pnl
    worst = np.minimum(cum_before - risk_pct, cum_after).groupby(day).min()
    return pd.DataFrame({"pnl": pnl.groupby(day).sum(), "worst": worst})


def challenge_sim(tr, risk_pct, target=None, step=5, max_days=365):
    target = FTMO["target"] if target is None else target
    ds = daily_series(tr, risk_pct)
    days, pn, wo = ds.index, ds.pnl.values, ds.worst.values
    floor = -FTMO["max_loss"] * FTMO["guard"]
    res = []
    for s in range(0, len(days), step):
        eq, n, outcome = 0.0, 0, None
        for k in range(s, len(days)):
            if (days[k] - days[s]).days > max_days:
                outcome = ("timeout", None); break
            if wo[k] <= -FTMO["daily_loss"] or eq + min(wo[k], 0.0) <= floor:
                outcome = ("fail", (days[k] - days[s]).days); break
            eq += pn[k]; n += 1
            if eq >= target and n >= FTMO["min_days"]:
                outcome = ("pass", (days[k] - days[s]).days); break
        if outcome:
            res.append(outcome)
    if not res:
        return dict(starts=0, pass_pct=0, fail_pct=0, timeout_pct=0, med_days=None)
    kinds = [x[0] for x in res]
    pdays = [x[1] for x in res if x[0] == "pass"]
    n = len(res)
    return dict(starts=n, pass_pct=round(100 * kinds.count("pass") / n),
                fail_pct=round(100 * kinds.count("fail") / n),
                timeout_pct=round(100 * kinds.count("timeout") / n),
                med_days=int(np.median(pdays)) if pdays else None,
                worst_day=round(float(ds.worst.min()), 2))
