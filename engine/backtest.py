"""Moteur de backtest : simule des signaux sur barres M1 (prix bid + spread historique)
et mesure le resultat en multiples de R (R = distance au stop).

Un signal = une ligne avec : time (debut de validite), dir (+1/-1), entry_type ('market'|'limit'),
entry_px (pour 'limit'), stop, target, expiry (fin de validite d'un ordre limite), exit_time (sortie forcee).
Hypotheses prudentes : si stop et objectif sont touches dans la meme minute -> stop ;
l'objectif ne compte pas dans la minute d'entree ; glissement ajoute sur ordres au marche et stops."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import DATA, DATA_CLEAN, SLIPPAGE

NONE = 10 ** 9


def load(sym, raw=False):
    """Barres M1 du symbole. Par defaut, seule la partie propre (config.DATA_CLEAN) est gardee ; raw=True = fichier brut."""
    df = pd.read_parquet(DATA / f"{sym}_M1.parquet")
    df = df.set_index("time").sort_index()
    if not raw and sym in DATA_CLEAN:
        start, bad = DATA_CLEAN[sym]
        df = df[df.index >= pd.Timestamp(start)]
        if bad:
            df = df[~df.index.to_period("M").astype(str).isin(bad)]
    return df


def resample(m1, tf):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last",
           "tick_volume": "sum", "spread_px": "mean"}
    return m1.resample(tf, label="left", closed="left").agg(agg).dropna(subset=["open"])


def daily_atr(m1, n=14):
    """ATR journalier connu au debut de chaque jour (decale d'un jour : pas de regard vers le futur)."""
    d = m1.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    pc = d.close.shift(1)
    tr = np.maximum(d.high - d.low, np.maximum((d.high - pc).abs(), (d.low - pc).abs()))
    return tr.rolling(n).mean().shift(1)


def simulate(m1, sig, sym, tag=""):
    cols = ["entry_time", "exit_time", "dir", "entry", "stop", "exit", "r", "how", "tag"]
    if sig is None or len(sig) == 0:
        return pd.DataFrame(columns=cols)
    slip = SLIPPAGE.get(sym, 0.0)
    t = m1.index.values
    o, h, l, sp = (m1[c].values for c in ("open", "high", "low", "spread_px"))
    last = len(t) - 1
    out = []
    for s in sig.itertuples(index=False):
        i = np.searchsorted(t, np.datetime64(s.time))
        j_end = min(np.searchsorted(t, np.datetime64(s.exit_time)), last)
        if i >= j_end:
            continue
        d = int(s.dir)
        if s.entry_type == "market":
            j = i
            entry = o[i] + (sp[i] if d > 0 else 0.0) + d * slip
        elif s.entry_type == "stop":   # ordre stop (cassure) : declenche quand le prix depasse entry_px
            k_end = min(np.searchsorted(t, np.datetime64(s.expiry)), j_end)
            if k_end <= i:
                continue
            touch = (h[i:k_end] + sp[i:k_end] >= s.entry_px) if d > 0 else (l[i:k_end] <= s.entry_px)
            if not touch.any():
                continue
            j = i + int(np.argmax(touch))
            entry = (max(s.entry_px, o[j] + sp[j]) if d > 0 else min(s.entry_px, o[j])) + d * slip
        else:
            k_end = min(np.searchsorted(t, np.datetime64(s.expiry)), j_end)
            if k_end <= i:
                continue
            touch = (l[i:k_end] + sp[i:k_end] <= s.entry_px) if d > 0 else (h[i:k_end] >= s.entry_px)
            if not touch.any():
                continue
            j = i + int(np.argmax(touch))
            entry = s.entry_px
        risk = (entry - s.stop) * d
        if risk <= 0:
            continue
        hh, ll, ss = h[j:j_end], l[j:j_end], sp[j:j_end]
        if d > 0:
            stop_hit, tgt_hit = ll <= s.stop, hh >= s.target
        else:
            stop_hit, tgt_hit = hh + ss >= s.stop, ll + ss <= s.target
        tgt_hit = tgt_hit.copy(); tgt_hit[0] = False
        ks = int(np.argmax(stop_hit)) if stop_hit.any() else NONE
        kt = int(np.argmax(tgt_hit)) if tgt_hit.any() else NONE
        if ks == NONE and kt == NONE:
            px = o[j_end] + (sp[j_end] if d < 0 else 0.0) - d * slip
            k, how = j_end - j, "time"
        elif ks <= kt:
            px, k, how = s.stop - d * slip, ks, "stop"
        else:
            px, k, how = s.target, kt, "target"
        out.append((t[j], t[j + k] if j + k <= last else t[last], d, entry, s.stop, px,
                    (px - entry) * d / risk, how, tag))
    return pd.DataFrame(out, columns=cols)


def split(tr, period):
    a, b = (pd.Timestamp(x) for x in period)
    return tr[(tr.entry_time >= a) & (tr.entry_time <= b + pd.Timedelta(days=1))]


def metrics(tr):
    if len(tr) == 0:
        return dict(n=0, win=0, avgR=0, totR=0, PF=0, maxDD_R=0)
    r = tr.r.values.astype(float)
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r)
    return dict(n=len(r), win=round(float((r > 0).mean()) * 100, 1), avgR=round(float(r.mean()), 3),
                totR=round(float(r.sum()), 1), PF=round(float(gains / losses), 2) if losses > 0 else 99.0,
                maxDD_R=round(float((np.maximum.accumulate(eq) - eq).max()), 1))


def yearly(tr):
    return tr.groupby(tr.entry_time.dt.year).r.sum().round(1).to_dict()
