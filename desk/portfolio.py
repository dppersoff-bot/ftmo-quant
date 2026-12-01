"""Outils communs du desk : un 'slot' = (famille, symbole, sens, reglages, risque %), comme dans InpSlots du bot MT5.
- slot_trades : trades backtestes d'un slot (moteur journalier, memes regles que le bot)
- combine     : portefeuille avec plafond de positions simultanees (comme InpMaxOpen dans le bot)
- evaluate    : simulation FTMO phase 1 (10 %) et phase 2 (5 %) sur une periode
- to_slots_string / write_set : produit la ligne InpSlots et le fichier .set du bot"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from engine.backtest import metrics, split
from engine.daily import load_d1, run
from engine.ftmo import challenge_sim

SIGNAL_MODULES = ["signals.connors", "signals.raschke"]          # le codeur ajoute ici tout nouveau module de strategies journalieres
EA_FAMILIES = {"rsi2", "double7", "r3", "cumrsi", "pctb", "hilo3", "downdays", "ibs", "tom", "night"}  # familles codees dans le bot
_cache = {}


def families():
    out = {}
    for m in SIGNAL_MODULES:
        mod = importlib.import_module(m)
        out.update({k: (f, getattr(mod, "GRIDS", {}).get(k, {})) for k, f in mod.FUNCS.items()})
    return out


def key(s):
    return f"{s['fam']}|{s['sym']}|{s['side']}|" + ",".join(f"{k}={v}" for k, v in s["params"].items())


def slot_trades(s, stop_atr=3.0, max_hold=10):
    k = (key(s), stop_atr, max_hold)
    if k not in _cache:
        df = load_d1(s["sym"])
        f = families()[s["fam"]][0]
        ent, ex, sd = f(df, side=1 if s["side"] == "L" else -1, **s["params"])
        _cache[k] = run(df, s["sym"], ent, ex, side=sd, stop_atr=stop_atr, max_hold=max_hold, tag=key(s))
    return _cache[k]


def combine(slots, max_open=4, scale=1.0):
    """Trades de tous les slots, r pondere par risque_slot (challenge_sim prend ensuite risk_pct = 1),
    en refusant une entree quand max_open positions sont deja ouvertes (ordre chronologique, comme le bot)."""
    allt = []
    for s in slots:
        t = slot_trades(s)
        if len(t):
            allt.append(t.assign(w=s["risk"] * scale, slot=key(s)))
    if not allt:
        return pd.DataFrame(columns=["entry_time", "exit_time", "r", "slot"])
    t = pd.concat(allt).sort_values("entry_time").reset_index(drop=True)
    keep, open_exits = [], []
    for row in t.itertuples():
        open_exits = [e for e in open_exits if e > row.entry_time]
        if len(open_exits) >= max_open:
            continue
        open_exits.append(row.exit_time)
        keep.append(row.Index)
    out = t.loc[keep].copy()
    out["r"] = out.r * out.w
    return out


def challenge_sim_w(tr, target=10.0, step=3, max_days=365, daily=5.0, total=10.0, guard=0.8, min_days=4):
    """Comme engine.ftmo.challenge_sim, avec une pire journee plus realiste pour des positions gardees plusieurs jours :
    resultat realise du jour (s'il est negatif) moins un recul intrajournalier de 1 ATR (= 1/3 du risque, stop a 3 ATR)
    sur CHAQUE position ouverte ce jour-la, toutes en meme temps (positions correlees). w = risque du trade en % du capital."""
    import numpy as np
    t = tr.sort_values("exit_time")
    ex = (pd.to_datetime(t.exit_time) - pd.Timedelta(hours=1)).dt.normalize()
    en = (pd.to_datetime(t.entry_time) - pd.Timedelta(hours=1)).dt.normalize()
    w = t.w.astype(float).values if "w" in t else np.ones(len(t))
    pnl = t.r.astype(float).groupby(ex).sum()
    if not len(pnl):
        return dict(pass_pct=0, fail_pct=0, med_days=None, worst_day=None)
    days = pd.bdate_range(min(pnl.index.min(), en.min()), pnl.index.max())   # tous les jours de bourse, avec ou sans cloture
    pnl = pnl.reindex(days, fill_value=0.0)
    expo = pd.Series(0.0, index=days)
    for e0, e1, wi in zip(en.values, ex.values, w):
        expo[(days > e0) & (days <= e1)] += wi / 3.0
    pn = pnl.values
    wo = np.minimum(pn, 0.0) - expo.values
    floor = -total * guard
    res = []
    for s in range(0, len(days), step):
        eq, n, out = 0.0, 0, None
        for k in range(s, len(days)):
            if (days[k] - days[s]).days > max_days:
                out = ("timeout", None); break
            # Coupe-circuit du bot : a -guard*daily (4 %) dans la journee, il ferme tout -> la journee finit a -4 %.
            # Echec FTMO seulement si la cloture realisee depasse -5 % (gap) ou si le total touche la garde (-8 %, le bot s'arrete).
            day_res = -guard * daily if wo[k] <= -guard * daily else pn[k]
            if pn[k] <= -daily or eq + min(day_res, wo[k], 0.0) <= floor:
                out = ("fail", (days[k] - days[s]).days); break
            eq += day_res; n += 1
            if eq >= target and n >= min_days:
                out = ("pass", (days[k] - days[s]).days); break
        if out:
            res.append(out)
    if not res:
        return dict(pass_pct=0, fail_pct=0, med_days=None, worst_day=None)
    kinds = [x[0] for x in res]
    pd_ = [x[1] for x in res if x[0] == "pass"]
    return dict(pass_pct=round(100 * kinds.count("pass") / len(res)), fail_pct=round(100 * kinds.count("fail") / len(res)),
                med_days=int(np.median(pd_)) if pd_ else None, worst_day=round(float(wo.min()), 2))


def evaluate(port, period, step=3):
    p = split(port, period)
    c1, c2 = challenge_sim_w(p, step=step), challenge_sim_w(p, target=5.0, step=step)
    m = metrics(p)
    return dict(n=m["n"], PF=m["PF"], pnl_pct=round(float(p.r.sum()), 1),
                p1_pass=c1["pass_pct"], p1_fail=c1["fail_pct"], p1_days=c1["med_days"],
                p2_pass=c2["pass_pct"], p2_fail=c2["fail_pct"], p2_days=c2["med_days"],
                both=round(c1["pass_pct"] * c2["pass_pct"] / 100), worst_day=c1.get("worst_day"))


def to_slots_string(slots):
    parts = []
    for s in slots:
        pr = ",".join(f"{'exit' if k == 'exit_mode' else k}={v}" for k, v in s["params"].items())
        parts.append(f"{s['fam']}:{s['sym']}:{s['side']}:{pr}:{s['risk']:.2f}")
    return ";".join(parts)


def write_set(slots, path, target=10.0, max_open=4, scale=1.0, extra=None):
    lines = [f"InpSlots={to_slots_string(slots)}", f"InpTargetPct={target}", f"InpMaxOpen={max_open}",
             f"InpRiskScale={scale}", "InpPush=true"]
    for k, v in (extra or {}).items():
        lines.append(f"{k}={v}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
