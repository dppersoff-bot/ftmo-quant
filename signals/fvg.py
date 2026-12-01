"""Fair Value Gaps (FVG), version objective.
FVG haussier sur la bougie i : plus bas(i) > plus haut(i-2) -> trou entre les deux.
Entree : ordre limite au bord du trou (edge) ou au milieu (mid), valable expiry_bars bougies.
Stop : sous la bougie 1 (c1) ou sous le trou (gap). Objectif : target_r x le risque. Sortie forcee a 'flat'.
Filtre de biais optionnel : 'vwap' (cote du VWAP de seance) ou 'open' (cote de l'ouverture de seance)."""
import numpy as np
import pandas as pd

from signals.util import hm

COLS = ["time", "dir", "entry_type", "entry_px", "stop", "target", "expiry", "exit_time"]


def fvg_signals(b, atr_d, tf, session=("16:30", "18:30"), flat="22:55", min_gap_atr=0.03,
                entry="edge", stop_mode="c1", target_r=2.0, expiry_bars=6, bias="none",
                max_per_day=2, sess_open="16:30"):
    td = pd.Timedelta(tf)
    day = b.index.normalize()
    close_t = b.index + td
    tod = close_t - day
    atr = atr_d.reindex(day).values
    h, l, c, v = b.high.values, b.low.values, b.close.values, b.tick_volume.values.astype(float)
    h2, l2 = np.roll(h, 2), np.roll(l, 2)
    same = day == np.roll(day, 2)
    bull = (l > h2) & same
    bear = (h < l2) & same
    in_sess = (tod >= hm(session[0])) & (tod <= hm(session[1]))

    if bias != "none":
        after = (b.index - day) >= hm(sess_open)
        if bias == "open":
            first = b.open[after].groupby(day[after]).first()
            ref = first.reindex(day).values
        else:  # vwap
            tp = (h + l + c) / 3 * v
            num = pd.Series(np.where(after, tp, 0.0)).groupby(day).cumsum().values
            den = pd.Series(np.where(after, v, 0.0)).groupby(day).cumsum().values
            with np.errstate(divide="ignore", invalid="ignore"):
                ref = np.where(den > 0, num / den, np.nan)
        bull &= c > ref
        bear &= c < ref

    rows = []
    for i in np.where((bull | bear) & in_sess & ~np.isnan(atr))[0]:
        d = 1 if bull[i] else -1
        near, far = (l[i], h2[i]) if d > 0 else (h[i], l2[i])   # bord proche du prix, bord oppose
        if abs(near - far) < min_gap_atr * atr[i]:
            continue
        ep = near if entry == "edge" else (near + far) / 2
        stop = (l2[i] if d > 0 else h2[i]) if stop_mode == "c1" else far
        risk = (ep - stop) * d
        if risk <= 0:
            continue
        t0 = close_t[i]
        rows.append((t0, d, "limit", ep, stop, ep + d * target_r * risk,
                     t0 + expiry_bars * td, day[i] + hm(flat)))
    df = pd.DataFrame(rows, columns=COLS)
    if max_per_day and len(df):
        df = df.groupby(df.time.dt.normalize()).head(max_per_day).reset_index(drop=True)
    return df
