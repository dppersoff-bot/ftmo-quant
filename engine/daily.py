"""Moteur de backtest JOURNALIER (barres D1 de MT5, historique long depuis 2018).
Decision a la cloture du jour t (le bot live agit ~10 min avant la cloture), entree au prix de cloture + spread + glissement.
Stop catastrophe a k x ATR(14) connu a t ; chaque jour suivant : ouverture sous le stop -> sortie a l'ouverture (gap),
sinon plus bas sous le stop -> sortie au stop, sinon regle de sortie evaluee a la cloture -> sortie a la cloture.
Le stop est teste AVANT la sortie a la cloture (prudent). Swap MT5 compte pour chaque nuit (week-end compris).
Resultat en R (R = distance au stop), colonnes compatibles avec engine.ftmo / engine.backtest.metrics."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DATA

D1 = DATA / "D1"
_specs = None


def specs():
    global _specs
    if _specs is None:
        _specs = pd.read_csv(D1 / "specs.csv").set_index("symbol")
    return _specs


def load_d1(sym):
    df = pd.read_parquet(D1 / f"{sym}.parquet").set_index("time").sort_index()
    df = df[df.high > df.low]                     # barres vides / jours feries partiels
    return df


def costs(sym):
    """(cout d'entree, cout de sortie) en prix, et swap par nuit en prix pour (achat, vente).
    Spread = mediane du spread D1 enregistre, au moins le spread actuel ; glissement = 1/2 spread de chaque cote."""
    sp = specs().loc[sym]
    d = load_d1(sym)
    spread = max(float(np.nanmedian(d.spread_pts.values[-500:])), float(sp.spread_now)) * sp.point
    slip = 0.5 * spread
    return spread, slip, sp.swap_long * sp.point, sp.swap_short * sp.point


# ---------- indicateurs (tous connus a la cloture du jour, aucun regard vers le futur) ----------
def rsi(c, n=2):
    d = c.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    au = up.ewm(alpha=1 / n, adjust=False).mean()
    ad = dn.ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + au / ad.replace(0, np.nan))


def atr(df, n=14):
    pc = df.close.shift(1)
    tr = np.maximum(df.high - df.low, np.maximum((df.high - pc).abs(), (df.low - pc).abs()))
    return tr.rolling(n).mean()


def run(df, sym, entries, exit_fn, side=1, stop_atr=3.0, max_hold=10, tag=""):
    """entries : Series booleenne (signal a la cloture du jour). exit_fn(k) -> True si on sort a la cloture du jour k.
    side = +1 achat, -1 vente. Une seule position a la fois par (strategie, symbole)."""
    spread, slip, sw_l, sw_s = costs(sym)
    swap = sw_l if side > 0 else sw_s
    o, h, l, c = (df[x].values for x in ("open", "high", "low", "close"))
    a = atr(df).values
    t = df.index
    sig = entries.reindex(t).fillna(False).values
    out, k, n = [], 0, len(t)
    while k < n - 1:
        if not sig[k] or np.isnan(a[k]) or a[k] <= 0:
            k += 1
            continue
        e = c[k] + (spread if side > 0 else 0.0) + side * slip
        st = e - side * stop_atr * a[k]
        risk = abs(e - st)
        j, px, how = k + 1, None, "time"
        while j < n:
            if side * (o[j] - st) <= 0:
                px, how = o[j] - side * slip, "gap"
                break
            if (side > 0 and l[j] <= st) or (side < 0 and h[j] + spread >= st):
                px, how = st - side * slip, "stop"
                break
            if exit_fn(j) or j - k >= max_hold:
                px = c[j] + (spread if side < 0 else 0.0) - side * slip
                how = "rule" if j - k < max_hold else "time"
                break
            j += 1
        if px is None:
            break                                  # position encore ouverte a la fin des donnees
        nights = (t[j].normalize() - t[k].normalize()).days
        pnl = side * (px - e) + swap * nights
        out.append((t[k] + pd.Timedelta(hours=22, minutes=50), t[j] + pd.Timedelta(hours=22, minutes=50),
                    side, e, st, px, pnl / risk, how, tag))
        k = j + 1 if how in ("rule", "time") else j  # apres un stop on peut reprendre a la cloture du meme jour
    return pd.DataFrame(out, columns=["entry_time", "exit_time", "dir", "entry", "stop", "exit", "r", "how", "tag"])
