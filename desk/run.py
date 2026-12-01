"""DESK FTMO_Quant - le pipeline automatique (sans IA, gratuit, deterministe). Lance-le quand le PC est allume :
    python desk\\run.py cycle    # tout : donnees -> compte FTMO -> tests -> sceptique -> proposition -> rapport + message
    python desk\\run.py status   # etat du challenge seulement (lecture seule)
Etapes (une par role de l'equipe) :
  1. DONNEES     (scout)       met a jour l'historique D1 depuis MT5 (lecture seule)
  2. COMPTE      (superviseur) progression FTMO, trades du bot, ecart avec le backtest des memes jours
  3. TESTS       (testeur)     reteste TOUTES les familles de signals/ sur tous les marches, regles pre-inscrites d'exp10
  4. SCEPTIQUE   (sceptique)   la strategie en place est-elle sortie de son historique ? (fenetres glissantes)
  5. PROPOSITION (chef)        un portefeuille nettement meilleur ? -> .set pret dans mql5/proposals/ (jamais applique seul)
  6. RAPPORT     (messager)    desk/reports/AAAA-MM-JJ.md + Telegram si configure (desk/settings.json)
Aucun ordre n'est jamais envoye depuis ce script."""
import itertools
import json
import sys
import traceback
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from desk.portfolio import EA_FAMILIES, combine, evaluate, families, key, slot_trades, write_set
from engine.backtest import metrics, split
from engine.daily import D1, load_d1, run

DESK = ROOT / "desk"
SETTINGS = DESK / "settings.json"
DEFAULT = {"live_set": "mql5/FTMO_Quant_Desk_EQUILIBRE.set", "telegram_token": "", "telegram_chat": "",
           "promote_margin_pts": 5, "magic": 26113000, "phase_target_pct": 10.0,
           "periods": {"DEV": ["2018-01-01", "2023-12-31"], "VALID": ["2024-01-01", "2025-06-30"],
                       "LOCKED": ["2025-07-01", "2026-12-31"], "TEST": ["2024-01-01", "2026-12-31"]}}
NOW = datetime.now()
OUT = []                       # lignes du rapport


def say(line=""):
    print(line, flush=True)
    OUT.append(line)


def settings():
    if not SETTINGS.exists():
        SETTINGS.write_text(json.dumps(DEFAULT, indent=2), encoding="utf-8")
    s = {**DEFAULT, **json.loads(SETTINGS.read_text(encoding="utf-8"))}
    return s


def parse_set(path):
    """Lit InpSlots / InpMaxOpen d'un .set du bot -> liste de slots."""
    txt = dict(l.split("=", 1) for l in Path(path).read_text(encoding="utf-8-sig").splitlines() if "=" in l)
    slots = []
    for it in txt.get("InpSlots", "").split(";"):
        if not it.strip():
            continue
        fam, sym, side, pr, rk = it.split(":")
        params = {}
        for kv in pr.split(","):
            if "=" in kv:
                k, v = kv.split("=")
                k = "exit_mode" if k == "exit" else k
                try:
                    params[k] = int(v) if v.lstrip("-").isdigit() else float(v)
                except ValueError:
                    params[k] = v
        slots.append(dict(fam=fam, sym=sym, side=side, params=params, risk=float(rk)))
    return slots, int(txt.get("InpMaxOpen", 2)), float(txt.get("InpRiskScale", 1.0))


def mt5_running():
    """Le desk ne LANCE jamais MT5 (le lancer demarrerait aussi les bots attaches aux graphiques) : il lit seulement
    un terminal que Dorian a deja ouvert."""
    import subprocess
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq terminal64.exe"], capture_output=True, text=True).stdout
        return "terminal64.exe" in out
    except Exception:
        return False


def telegram(cfg, text):
    if not cfg["telegram_token"] or not cfg["telegram_chat"]:
        return False
    try:
        data = urllib.parse.urlencode({"chat_id": cfg["telegram_chat"], "text": text[:4000]}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{cfg['telegram_token']}/sendMessage", data, timeout=15)
        return True
    except Exception as e:                                   # pas de reseau : le rapport reste sur le disque
        print("Telegram : echec", e)
        return False


# ---------------------------------------------------------------- 1. DONNEES
def step_data():
    say("## 1. Donnees")
    if not mt5_running():
        say("MT5 est ferme sur ce PC : donnees non mises a jour (le desk ne l'ouvre pas lui-meme). On continue avec les donnees existantes.")
        return False
    try:
        from data import export_d1
        export_d1.main()
        last = {p.stem: pd.read_parquet(p).time.iloc[-1].date() for p in D1.glob("*.parquet")}
        stale = [s for s, d in last.items() if (NOW.date() - d).days > 5]
        say(f"Historique D1 a jour ({len(last)} marches)." + (f" En retard : {', '.join(stale)}." if stale else ""))
        return True
    except Exception as e:
        say(f"MT5 indisponible, donnees non mises a jour ({e.__class__.__name__}). On continue avec les donnees existantes.")
        return False


# ---------------------------------------------------------------- 2. COMPTE
def step_account(cfg, slots):
    say("\n## 2. Compte FTMO")
    if not mt5_running():
        say("MT5 est ferme sur ce PC : pas de suivi du compte ici. Le bot sur le VPS envoie ses propres notifications.")
        return None
    try:
        import MetaTrader5 as mt5
        from config import TERMINAL
        if not mt5.initialize(path=TERMINAL):
            raise RuntimeError(mt5.last_error())
        a = mt5.account_info()
        deals = mt5.history_deals_get(datetime(2020, 1, 1), NOW + timedelta(days=1)) or ()
        pos = mt5.positions_get() or ()
        mt5.shutdown()
    except Exception as e:
        say(f"Compte illisible ({e}). Ouvre MT5 sur ce PC pour avoir le suivi.")
        return None
    d = pd.DataFrame([x._asdict() for x in deals]) if deals else pd.DataFrame()
    init = float(d[d.type == 2].profit.iloc[0]) if len(d) and (d.type == 2).any() else a.balance
    m = cfg["magic"]
    ours = d[(d.magic >= m) & (d.magic < m + 1000)] if len(d) else d
    entries = ours[ours.entry == 0] if len(ours) else ours
    days = pd.to_datetime(entries.time, unit="s").dt.date.nunique() if len(entries) else 0
    total = (a.equity - init) / init * 100
    tgt = cfg["phase_target_pct"]
    say(f"Compte {a.login} ({a.name}) | capital initial {init:,.0f} $ | solde {a.balance:,.2f} $ | equity {a.equity:,.2f} $")
    say(f"**Progression : {total:+.2f} % sur +{tgt:.0f} %** ({max(0.0, min(100.0, total / tgt * 100)):.0f} % du chemin) | jours de trading du bot : {days}/4 | positions ouvertes : {len(pos)}")
    if total <= -6:
        say("ALERTE : le compte est a moins de 2 % de l'arret de securite du bot (-8 %).")
    closed = ours[ours.entry == 1] if len(ours) else ours
    if len(closed):
        pnl = closed.profit + closed.swap + closed.commission
        say(f"Bot : {len(closed)} trades clotures, {pnl.sum():+,.2f} $, {(pnl > 0).mean():.0%} gagnants.")
        first = pd.to_datetime(entries.time.min(), unit="s")
        exp = combine([s for s in slots if s["fam"] in EA_FAMILIES], max_open=99)
        exp_n = len(exp[exp.entry_time >= first])
        say(f"Ecart live / backtest depuis le premier trade ({first.date()}) : {len(entries)} entrees reelles contre {exp_n} attendues par le backtest.")
    else:
        say("Le bot n'a encore cloture aucun trade sur ce compte.")
    return dict(total=total, init=init, days=days)


# ---------------------------------------------------------------- 3. TESTS
def screen(per):
    rows, fams = [], families()
    syms = sorted(p.stem for p in D1.glob("*.parquet"))
    for sym in syms:
        df = load_d1(sym)
        if len(df) < 900:
            continue
        for fam, (f, grid) in fams.items():
            grid = grid or {}
            central = {k: v[0] for k, v in grid.items()}
            for combo in itertools.product(*grid.values()) if grid else [()]:
                p = dict(zip(grid.keys(), combo))
                ent, ex, sd = f(df, side=1, **p)
                tr = run(df, sym, ent, ex, side=sd, tag=fam)
                mm = {n: metrics(split(tr, per[n])) for n in ("DEV", "VALID", "LOCKED")}
                rows.append(dict(fam=fam, sym=sym, params=json.dumps(p), central=(p == central),
                                 **{f"{n}_{k}": mm[n][k] for n in mm for k in ("n", "PF")}))
    return pd.DataFrame(rows)


def step_tests(cfg, live_slots, live_open):
    say("\n## 3. Tests (toutes les familles de signals/, regles pre-inscrites d'exp10)")
    per = cfg["periods"]
    res = screen(per)
    res.to_csv(DESK / "leaderboard.csv", index=False)
    ok = res[(res.VALID_n >= 10) & (res.LOCKED_n >= 5)]
    fam = ok.groupby("fam").agg(pos_val=("VALID_PF", lambda s: (s > 1).mean() * 100), pos_lock=("LOCKED_PF", lambda s: (s > 1).mean() * 100))
    real = fam[(fam.pos_val >= 60) & (fam.pos_lock >= 60)].index
    say("Familles avec un avantage general : " + (", ".join(f"{f} ({fam.pos_val[f]:.0f} % / {fam.pos_lock[f]:.0f} %)" for f in real) or "aucune"))
    c = res[res.central & res.fam.isin(real)]
    keep = c[(c.DEV_n >= 40) & (c.DEV_PF >= 1.15) & (c.VALID_PF >= 1.10) & (c.LOCKED_PF >= 1.0)]
    say(f"Marches retenus : {len(keep)} -> " + ", ".join(f"{r.fam} {r.sym}" for r in keep.itertuples()))
    cand = [dict(fam=r.fam, sym=r.sym, side="L", params=json.loads(r.params), risk=1.0) for r in keep.itertuples()]
    return cand


# ---------------------------------------------------------------- 4. SCEPTIQUE
def step_skeptic(live_slots):
    say("\n## 4. Sceptique (strategie en place)")
    alerts = []
    for s in live_slots:
        if s["fam"] not in families():
            continue
        r = slot_trades(s).r.values
        if len(r) < 120:
            continue
        win = 40
        roll = pd.Series(r).rolling(win).sum().dropna().values
        last, hist = roll[-1], roll[:-win]
        pct = (hist < last).mean() * 100
        flag = pct < 5
        say(f"- {s['fam']} {s['sym']} : 40 derniers trades {last:+.1f} R (pire que {100 - pct:.0f} % de l'historique)" + ("  **HORS NORME**" if flag else ""))
        if flag:
            alerts.append(f"{s['fam']} {s['sym']}")
    return alerts


# ---------------------------------------------------------------- 5. PROPOSITION
def best_config(slots, per):
    rows = []
    for mo in (2, 3):
        for rk in (1.0, 1.5, 2.0, 2.5, 3.0):
            p = combine([dict(s, risk=rk) for s in slots], max_open=mo)
            e = evaluate(p, per, step=3)
            rows.append(dict(max_open=mo, risk=rk, **e))
    r = pd.DataFrame(rows)
    ok = r[r.p1_fail <= 30]
    return (ok if len(ok) else r).sort_values(["p1_pass", "p1_days"], ascending=[False, True]).iloc[0]


def step_proposal(cfg, cand, live_slots, live_open, alerts):
    say("\n## 5. Proposition")
    per = cfg["periods"]["TEST"]
    live_eval = evaluate(combine(live_slots, max_open=live_open), per, step=3)
    say(f"En place : phase 1 {live_eval['p1_pass']} % reussis / {live_eval['p1_fail']} % echoues (mediane {live_eval['p1_days']} j), PF {live_eval['PF']}")
    cand = [s for s in cand if s["fam"] in EA_FAMILIES]
    if not cand:
        say("Aucun candidat codable dans le bot.")
        return None
    b = best_config(cand, per)
    say(f"Meilleur candidat : {len(cand)} marches, {b.max_open} positions max, {b.risk} % -> phase 1 {b.p1_pass} % / {b.p1_fail} % (mediane {b.p1_days} j), PF {b.PF}")
    same = sorted(key(s) for s in cand) == sorted(key(dict(s, risk=1.0)) for s in live_slots)
    better = b.p1_pass >= live_eval["p1_pass"] + cfg["promote_margin_pts"] and b.p1_fail <= live_eval["p1_fail"] + 5
    if (better and not same) or alerts:
        out = ROOT / "mql5" / "proposals"
        out.mkdir(exist_ok=True)
        f = out / f"FTMO_Quant_Desk_PROPOSITION_{NOW:%Y-%m-%d}.set"
        write_set([dict(s, risk=float(b.risk)) for s in cand], f, target=cfg["phase_target_pct"], max_open=int(b.max_open),
                  extra={"InpDayLossSlots": 1, "InpTotalLossSlots": 2})
        say(f"**PROPOSITION ECRITE : {f.relative_to(ROOT)}** (a valider par Dorian, puis charger dans le bot et resynchroniser le VPS).")
        return f
    say("Rien de nettement meilleur : on garde la strategie en place.")
    return None


# ---------------------------------------------------------------- 6. RAPPORT
def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "cycle"
    cfg = settings()
    live_slots, live_open, _ = parse_set(ROOT / cfg["live_set"])
    say(f"# Desk FTMO_Quant - {NOW:%Y-%m-%d %H:%M}")
    say(f"Strategie en place : {cfg['live_set']} ({len(live_slots)} slots, {live_open} positions max)\n")
    acc, prop, alerts = None, None, []
    try:
        if cmd == "cycle":
            step_data()
        acc = step_account(cfg, live_slots)
        if cmd == "cycle":
            cand = step_tests(cfg, live_slots, live_open)
            alerts = step_skeptic(live_slots)
            prop = step_proposal(cfg, cand, live_slots, live_open, alerts)
    except Exception:
        say("\nERREUR du desk :\n```\n" + traceback.format_exc() + "```")
    rep = DESK / "reports" / f"{NOW:%Y-%m-%d}.md"
    rep.parent.mkdir(exist_ok=True)
    rep.write_text("\n".join(OUT) + "\n", encoding="utf-8")
    short = [f"Desk FTMO {NOW:%d/%m %H:%M}"]
    if acc:
        short.append(f"Challenge {acc['total']:+.2f} % / +{cfg['phase_target_pct']:.0f} %, jours {acc['days']}/4")
    if alerts:
        short.append("Sceptique : hors norme -> " + ", ".join(alerts))
    if prop:
        short.append(f"Nouvelle proposition : {prop.name}")
    short.append(f"Rapport : desk/reports/{rep.name}")
    telegram(cfg, "\n".join(short))
    print("\n" + "\n".join(short))


if __name__ == "__main__":
    main()


