"""Cassure du range d'ouverture (Zarattini & Aziz 2023). Sert aussi de controle :
le moteur Python doit retrouver a peu pres ce que donnait le testeur MT5 (PF ~1,15 sur US100)."""
import pandas as pd

from signals.util import hm


def orb_signals(b5, minutes=5, open_="16:30", flat="22:55", target_r=10.0):
    """b5 : barres 5 min. Direction = sens de la premiere bougie, stop a l'autre extremite."""
    day = b5.index.normalize()
    tod = b5.index - day
    o_, c_ = hm(open_), hm(open_) + pd.Timedelta(minutes=minutes)
    win = b5[(tod >= o_) & (tod < c_)]
    g = win.groupby(win.index.normalize())
    rng = pd.DataFrame({"o": g.open.first(), "c": g.close.last(), "h": g.high.max(), "l": g.low.min(),
                        "n": g.size()})
    rng = rng[(rng.n == minutes // 5) & (rng.c != rng.o)]
    rows = []
    for d0, x in rng.iterrows():
        d = 1 if x.c > x.o else -1
        stop = x.l if d > 0 else x.h
        ref = x.c
        rows.append((d0 + c_, d, "market", None, stop, ref + d * target_r * abs(ref - stop),
                     None, d0 + hm(flat)))
    return pd.DataFrame(rows, columns=["time", "dir", "entry_type", "entry_px", "stop", "target",
                                       "expiry", "exit_time"])
