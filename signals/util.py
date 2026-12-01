import pandas as pd


def hm(s):
    """'16:30' -> Timedelta(16h30)."""
    h, m = map(int, s.split(":"))
    return pd.Timedelta(hours=h, minutes=m)
