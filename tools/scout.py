"""SCOUT - controle des donnees M1 avant toute experience.

Son seul role : dire si les donnees sont fiables. Il ne teste aucune strategie.
Pour chaque symbole :
  0. densite   : mois avec trop peu de barres (historique pas vraiment en M1) -> date de debut propre
  1. structure : doublons, barres incoherentes (high < low, open/close hors barre), prix <= 0
  2. trous     : coupures en semaine hors pause quotidienne habituelle (sur la partie propre)
  3. spread    : part de barres a spread nul (couts sous-estimes) et pics de spread
  4. cotations : meches isolees tres au-dela des barres voisines (mauvais tick probable)
  5. horaires  : minute de l'ouverture cash semaine par semaine (saut du volume median),
                 pour reperer un decalage d'heure (changements d'heure US / Europe)
Memoire : results/scout_cache.json. Un fichier deja controle et inchange n'est pas recontrole.

Usage : python tools\\scout.py [SYMBOLE ...] [--force]
Sortie : results/scout_report.md + resume dans la console."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DATA, LOCKED, RESULTS, SYMBOLS, TRAIN, VALID

VERSION = 4   # changer ce numero invalide la memoire quand les controles evoluent
CACHE = RESULTS / "scout_cache.json"
REPORT = RESULTS / "scout_report.md"
CASH_OPEN = {"US100.cash": "16:30", "US500.cash": "16:30", "US30.cash": "16:30", "GER40.cash": "10:00"}
GAP_MIN = 15


def fingerprint(p):
    st = p.stat()
    return f"v{VERSION}-{st.st_size}-{int(st.st_mtime)}"


def period_of(ts):
    for name, (a, b) in (("TRAIN", TRAIN), ("VALID", VALID), ("LOCKED", LOCKED)):
        if pd.Timestamp(a) <= ts < pd.Timestamp(b) + pd.Timedelta(days=1):
            return name
    return "hors"


def check(sym):
    df = pd.read_parquet(DATA / f"{sym}_M1.parquet")
    df["time"] = pd.to_datetime(df.time)
    t = df.time
    res = {"symbole": sym, "barres": len(df), "debut": f"{t.min():%Y-%m-%d}", "fin": f"{t.max():%Y-%m-%d}"}
    problems, notes = [], []

    # 0. densite mensuelle
    per_month = t.groupby(t.dt.to_period("M")).size()
    full = per_month.iloc[1:-1] if len(per_month) > 2 else per_month   # 1er et dernier mois souvent partiels
    is_thin = per_month < 0.25 * full.median()
    is_thin.iloc[-1] = False
    lead = 0                                   # nombre de mois creux consecutifs au debut du fichier
    while lead < len(is_thin) - 1 and is_thin.iloc[lead]:
        lead += 1
    clean_start = per_month.index[lead].start_time if lead else t.min()
    inner = per_month[is_thin & (per_month.index >= per_month.index[lead])]
    res["debut_propre"] = f"{clean_start:%Y-%m-%d}"
    res["mois_creux_internes"] = {str(k): int(v) for k, v in inner.items()}
    if clean_start > pd.Timestamp(TRAIN[0]):
        problems.append(f"historique pas en vraie M1 avant {clean_start:%Y-%m-%d} (~{int(per_month.iloc[:lead].median())} "
                        f"barres/mois au lieu de ~{int(full.median())}) alors que TRAIN commence le {TRAIN[0]} : exclure cette partie")
    if len(inner):
        problems.append(f"mois sans vraie M1 au milieu de l'historique : {', '.join(map(str, inner.index))} "
                        f"(periode {', '.join(sorted({period_of(p.start_time) for p in inner.index}))}) : a exclure")
    df = df[df.time >= clean_start].reset_index(drop=True)
    if len(inner):
        df = df[~df.time.dt.to_period("M").isin(inner.index)].reset_index(drop=True)
    t = df.time

    # 1. structure
    dup = int(t.duplicated().sum())
    bad_hl = int((df.high < df.low).sum())
    bad_oc = int(((df.open > df.high) | (df.open < df.low) | (df.close > df.high) | (df.close < df.low)).sum())
    nonpos = int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    res.update(doublons=dup, high_lt_low=bad_hl, open_close_hors_barre=bad_oc, prix_nuls=nonpos)
    for k, v in (("doublons", dup), ("barres high<low", bad_hl), ("open/close hors barre", bad_oc), ("prix <= 0", nonpos)):
        if v:
            problems.append(f"{v} {k}")

    # 2. trous (partie propre)
    gap = t.diff().dt.total_seconds().div(60)
    g = pd.DataFrame({"start": t.shift(1), "minutes": gap})[(gap >= GAP_MIN) & (gap < 60 * 24 * 4)].dropna()
    dow = g.start.dt.dayofweek
    g = g[(dow < 4) | ((dow == 4) & (g.start.dt.hour < 20))]
    g["tod"] = g.start.dt.strftime("%H:%M")
    n_days = t.dt.normalize().nunique()
    usual = set(g.tod.value_counts()[lambda s: s > 0.2 * n_days].index)
    odd = g[~g.tod.isin(usual)]
    res["pause_quotidienne"] = ", ".join(sorted(usual)) or "aucune"
    res["trous_anormaux"] = len(odd)
    res["trous_par_periode"] = odd.start.map(period_of).value_counts().to_dict()
    res["mois_les_plus_troues"] = {str(k): int(v) for k, v in odd.start.dt.to_period("M").value_counts().head(4).items()}
    res["plus_gros_trous"] =[f"{r.start:%Y-%m-%d %H:%M} ({int(r.minutes)} min)" for r in odd.nlargest(5, "minutes").itertuples()]
    by_month = odd.start.dt.to_period("M").value_counts()
    holey = by_month[by_month > 50]                          # mois a moitie vides (souvent juste apres un mois creux)
    if len(holey):
        problems.append(f"mois incomplets (plus de 50 coupures) : {', '.join(map(str, holey.index))} : a exclure aussi")
    rest = len(odd) - int(holey.sum())
    if rest > 0.05 * n_days:
        problems.append(f"{rest} coupures anormales en semaine sur {n_days} jours")

    # 3. spread
    sp = df.spread_px
    zero = float((sp <= 0).mean())
    med_sp = float(sp.median())
    res.update(spread_median=round(med_sp, 5), spread_nul_pct=round(100 * zero, 1),
               spread_extreme=int((sp > 20 * med_sp).sum()) if med_sp > 0 else 0)
    if zero > 0.05:
        problems.append(f"spread nul sur {zero:.1%} des barres : couts sous-estimes sur ces barres")

    # 4. meches isolees (mauvais ticks)
    rng = (df.high - df.low)
    med = rng.rolling(600, min_periods=100).median()
    nb_hi = pd.concat([df.high.shift(k) for k in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)], axis=1).max(axis=1)
    nb_lo = pd.concat([df.low.shift(k) for k in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5)], axis=1).min(axis=1)
    vol_med = df.tick_volume.rolling(600, min_periods=100).median()
    # une vraie annonce (15:30, 16:00...) fait une grosse meche AVEC beaucoup de volume ; un mauvais tick, non
    thr = 8 * np.maximum(med, 3 * df.spread_px.median())    # plancher : 3 spreads (heures tres calmes)
    bad = df[((df.high - nb_hi > thr) | (nb_lo - df.low > thr)) & (med > 0) & (df.tick_volume < 3 * vol_med)]
    res["mauvais_ticks"] = len(bad)
    res["mauvais_ticks_par_periode"] = bad.time.map(period_of).value_counts().to_dict()
    res["exemples_ticks"] = [f"{x:%Y-%m-%d %H:%M}" for x in bad.time.head(5)]
    if len(bad) > 20:
        problems.append(f"{len(bad)} meches isolees suspectes (mauvais ticks)")

    # 5. heure d'ouverture cash, semaine par semaine
    if sym in CASH_OPEN:
        hh, mm = map(int, CASH_OPEN[sym].split(":"))
        x = df.set_index("time")
        x = x[(x.index.dayofweek < 5) & (x.index.hour >= hh - 2) & (x.index.hour < hh + 2)]
        wk = x.groupby([x.index.to_period("W"), x.index.strftime("%H:%M")]).tick_volume.median().unstack()
        after = wk.T.rolling(10).mean().shift(-9).T
        before = wk.T.rolling(10).mean().shift(1).T
        step = (after / before).idxmax(axis=1).dropna()
        mins = step.map(lambda s: int(s[:2]) * 60 + int(s[3:]))
        off = step[(mins - (hh * 60 + mm)).abs() >= 45]
        res["ouverture_attendue"] = CASH_OPEN[sym]
        res["semaines_conformes_pct"] = round(100 * (1 - len(off) / max(len(step), 1)), 1)
        res["semaines_decalees"] = {str(k.start_time.date()): v for k, v in off.items()}
        if len(off) > 0.1 * len(step):
            problems.append(f"ouverture cash decalee sur {len(off)} semaines : fenetres horaires fixes a revoir")
        elif len(off):
            notes.append(f"{len(off)} semaines ou le saut de volume n'est pas a {CASH_OPEN[sym]} "
                         "(souvent une grosse annonce macro, a regarder si ca tombe sur un changement d'heure)")
    res["problemes"], res["notes"] = problems, notes
    res["verdict"] = "OK" if not problems else "A VERIFIER"
    return res


def write_report(results):
    L = ["# Rapport Scout - qualite des donnees", "", f"Genere le {pd.Timestamp.now():%Y-%m-%d %H:%M}.", "",
         "| Symbole | Fichier | Debut propre | Trous anormaux | Spread nul | Mauvais ticks | Ouverture conforme | Verdict |",
         "|---|---|---|---|---|---|---|---|"]
    for r in results:
        L.append(f"| {r['symbole']} | {r['debut']} -> {r['fin']} | {r['debut_propre']} | {r['trous_anormaux']} | "
                 f"{r['spread_nul_pct']} % | {r['mauvais_ticks']} | {r.get('semaines_conformes_pct', '-')} % | **{r['verdict']}** |")
    for r in results:
        L += ["", f"## {r['symbole']}", ""]
        if r.get("mois_creux_internes"):
            L.append(f"- Mois sans vraie M1 au milieu de l'historique (barres) : {r['mois_creux_internes']}")
        L += [f"- Pause quotidienne : {r['pause_quotidienne']} ; trous anormaux par periode : {r['trous_par_periode'] or 'aucun'}",
              f"- Mois les plus troues : {r['mois_les_plus_troues'] or 'aucun'}",
              f"- Plus gros trous : {', '.join(r['plus_gros_trous']) or 'aucun'}",
              f"- Spread median {r['spread_median']} ; nul sur {r['spread_nul_pct']} % des barres ; extremes (>20x) : {r['spread_extreme']}",
              f"- Mauvais ticks : {r['mauvais_ticks']} {r['mauvais_ticks_par_periode'] or ''} (ex. {', '.join(r['exemples_ticks']) or '-'})"]
        if "ouverture_attendue" in r:
            L.append(f"- Ouverture cash {r['ouverture_attendue']} serveur : {r['semaines_conformes_pct']} % des semaines conformes")
            if r["semaines_decalees"]:
                L.append(f"  - Semaines a part : {r['semaines_decalees']}")
        L += [f"- **Probleme : {p}**" for p in r["problemes"]] + [f"- Note : {n}" for n in r["notes"]]
    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    force = "--force" in sys.argv
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    results = []
    for sym in args or SYMBOLS:
        p = DATA / f"{sym}_M1.parquet"
        if not p.exists():
            print(f"{sym}: fichier absent"); continue
        fp = fingerprint(p)
        if not force and cache.get(sym, {}).get("fp") == fp:
            r = cache[sym]["res"]; print(f"{sym}: deja controle, inchange -> {r['verdict']}")
        else:
            print(f"{sym}: controle en cours...", flush=True)
            r = check(sym)
            cache[sym] = {"fp": fp, "res": r}
            print(f"{sym}: {r['verdict']} | debut propre {r['debut_propre']} | {'; '.join(r['problemes']) or 'rien a signaler'}")
        results.append(r)
    CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    write_report(results)
    print(f"\nRapport : {REPORT}")


if __name__ == "__main__":
    main()
