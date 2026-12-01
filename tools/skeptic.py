"""SCEPTIQUE - essaie de tuer une strategie a partir de sa liste de trades.

Il ne cherche pas a ameliorer quoi que ce soit : il cherche les raisons de NE PAS trader.
Entree : un CSV de trades produit par engine.backtest.simulate (colonnes entry_time, exit_time, dir, r, how).
Controles :
  1. donnees  : retire les trades tombant sur des mois signales par le Scout (results/scout_cache.json)
  2. periodes : PF / R moyen sur TRAIN, VALID, LOCKED
  3. regime   : la periode recente (--depuis AAAA-MM-JJ, sinon les 100 derniers trades) est-elle
                pire que tout ce qu'on a vu avant ? (fenetres glissantes + tirage au hasard)
  4. fragilite: PF sans les 5 % meilleurs trades ; PF avec un cout supplementaire de 0,05 R et 0,10 R par trade
  5. structure: resultats achat / vente, types de sortie (stop / objectif / temps) par periode, pire serie de pertes
Usage : python tools\\skeptic.py results\\exp03_fvg_trades.csv --symbole US100.cash [--depuis 2026-04-01]
Sortie : results/sceptique_<nom>.md"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import LOCKED, RESULTS, TRAIN, VALID

PERIODS = (("TRAIN", TRAIN), ("VALID", VALID), ("LOCKED", LOCKED))


def pf(r):
    g, l = r[r > 0].sum(), -r[r < 0].sum()
    return round(float(g / l), 2) if l > 0 else 99.0


def line(r):
    return f"{len(r)} trades | PF {pf(r)} | R moyen {r.mean():+.3f} | total {r.sum():+.1f} R | gagnants {(r > 0).mean():.0%}"


def worst_streak(r):
    best = cur = 0
    for x in r:
        cur = cur + 1 if x < 0 else 0
        best = max(best, cur)
    return best


def bad_months(symbol):
    cache = RESULTS / "scout_cache.json"
    if not symbol or not cache.exists():
        return set(), None
    res = json.loads(cache.read_text(encoding="utf-8")).get(symbol, {}).get("res")
    if not res:
        return set(), None
    months = set(res.get("mois_creux_internes", {}))
    for p in res.get("problemes", []):
        if p.startswith("mois incomplets"):
            months |= {m.strip() for m in p.split(":")[1].split(",")}
    return months, pd.Timestamp(res["debut_propre"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trades")
    ap.add_argument("--symbole", default=None)
    ap.add_argument("--depuis", default=None)
    a = ap.parse_args()
    path = Path(a.trades)
    tr = pd.read_csv(path, parse_dates=["entry_time", "exit_time"]).sort_values("entry_time").reset_index(drop=True)
    out, alerts = [f"# Sceptique - {path.stem}", "", f"Genere le {pd.Timestamp.now():%Y-%m-%d %H:%M}.", ""], []

    # 1. donnees
    months, start = bad_months(a.symbole)
    n0 = len(tr)
    if start is not None:
        tr = tr[tr.entry_time >= start]
    if months:
        tr = tr[~tr.entry_time.dt.to_period("M").astype(str).isin(months)]
    out += ["## 1. Donnees", f"- {n0 - len(tr)} trades retires sur {n0} (donnees signalees par le Scout : debut propre {start}, "
            f"mois exclus {sorted(months) or 'aucun'})." if a.symbole else "- Pas de symbole donne : aucun filtre Scout.", ""]
    r_all = tr.r.astype(float)

    # 2. periodes
    out.append("## 2. Periodes")
    per = pd.Series("hors", index=tr.index)
    for name, (x, y) in PERIODS:
        m = (tr.entry_time >= x) & (tr.entry_time < pd.Timestamp(y) + pd.Timedelta(days=1))
        per[m] = name
        out.append(f"- {name} : {line(tr.r[m])}" if m.any() else f"- {name} : aucun trade")
        if m.sum() and pf(tr.r[m]) < 1.05:
            alerts.append(f"PF {pf(tr.r[m])} sur {name} : pas d'avantage net")
    out.append("- Par annee (R) : " + ", ".join(f"{k} {v:+.1f}" for k, v in tr.groupby(tr.entry_time.dt.year).r.sum().items()))
    q = tr.groupby(tr.entry_time.dt.to_period("Q")).r.sum()
    out += ["- Par trimestre (R) : " + ", ".join(f"{k} {v:+.1f}" for k, v in q.items()), ""]
    neg_run = 0
    for v in q.values[::-1]:
        if v < 0:
            neg_run += 1
        else:
            break
    if neg_run >= 2:
        alerts.append(f"les {neg_run} derniers trimestres sont negatifs")

    # 3. regime recent
    out.append("## 3. La periode recente est-elle normale ?")
    rec = tr[tr.entry_time >= a.depuis] if a.depuis else tr.tail(100)
    old = tr.loc[tr.index < rec.index.min()]
    n, s = len(rec), rec.r.sum()
    if n >= 20 and len(old) > 2 * n:
        win = old.r.rolling(n).sum().dropna()
        rng = np.random.default_rng(0)
        boot = np.array([rng.choice(old.r.values, n).sum() for _ in range(20000)])
        p_hist, p_boot = float((win <= s).mean()), float((boot <= s).mean())
        out += [f"- Recent ({rec.entry_time.min():%Y-%m-%d} -> {rec.entry_time.max():%Y-%m-%d}) : {line(rec.r)}",
                f"- Avant : {line(old.r)}",
                f"- Pire fenetre de {n} trades avant : {win.min():+.1f} R ; part des fenetres passees aussi mauvaises : {p_hist:.1%}",
                f"- Tirage au hasard dans les trades passes : probabilite d'un resultat aussi mauvais = {p_boot:.2%}",
                "- Attention : si la date --depuis a ete choisie en regardant la courbe, cette probabilite est trop flatteuse ; "
                "la comparaison a la pire fenetre passee reste valable.", ""]
        if p_boot < 0.02:
            alerts.append(f"la periode recente ({s:+.1f} R sur {n} trades) est hors de ce que l'historique explique "
                          f"(p = {p_boot:.1%}) : changement de regime probable")
    else:
        out += ["- Pas assez de trades pour juger.", ""]

    # 4. fragilite
    top = r_all.nlargest(max(1, int(0.05 * len(r_all))))
    out += ["## 4. Fragilite",
            f"- PF sans les 5 % meilleurs trades : {pf(r_all.drop(top.index))} (au lieu de {pf(r_all)})",
            f"- PF avec 0,05 R de cout en plus par trade : {pf(r_all - 0.05)} ; avec 0,10 R : {pf(r_all - 0.10)}", ""]
    if pf(r_all - 0.05) < 1.05:
        alerts.append("l'avantage disparait avec 0,05 R de cout supplementaire par trade : tres sensible a l'execution")
    if pf(r_all.drop(top.index)) < 1.0:
        if r_all.max() > 3:   # gains non plafonnes : dependre de quelques coups est un vrai risque
            alerts.append("sans les 5 % meilleurs trades la strategie perd : elle depend de quelques coups")
        else:                 # objectif fixe (ex. 2R) : les meilleurs trades sont juste les objectifs atteints
            out.insert(-1, "- Note : gains plafonnes par un objectif fixe, retirer les meilleurs trades revient a retirer "
                           "les objectifs atteints ; ce test est peu parlant ici.")

    # 5. structure
    out.append("## 5. Structure")
    if "dir" in tr:
        out.append("- Achat : " + line(tr.r[tr.dir > 0]) + "  \n- Vente : " + line(tr.r[tr.dir < 0]))
    if "how" in tr:
        mix = pd.crosstab(per, tr.how, normalize="index").round(2)
        try:
            table = mix.to_markdown()
        except ImportError:
            table = "```\n" + mix.to_string() + "\n```"
        out.append("- Types de sortie par periode :\n\n" + table)
        if not rec.empty:
            out.append(f"\n- Types de sortie, periode recente : {rec.how.value_counts(normalize=True).round(2).to_dict()}")
    out += [f"- Pire serie de pertes : {worst_streak(r_all.values)} trades", ""]

    out += ["## Verdict du sceptique", ""]
    out += [f"- **{x}**" for x in alerts] or ["- Rien de bloquant trouve. Ca ne prouve pas que la strategie marche : seulement que ces tests ne l'ont pas tuee."]
    dest = RESULTS / f"sceptique_{path.stem}.md"
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[-len(alerts) - 3:]) if alerts else out[-1])
    print(f"\nRapport : {dest}")


if __name__ == "__main__":
    main()
