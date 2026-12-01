"""Export de l'historique JOURNALIER (D1) depuis MT5 (depuis dec. 2017), pour indices / metaux / grandes paires / petrole / crypto.
Lecture seule : aucun ordre. Ecrit data/D1/<symbole>.parquet et data/D1/specs.csv (spread, swap, contrat).
Un fichier deja present est seulement complete (jours manquants) ; --force retelecharge tout.
Usage : python -u data\\export_d1.py [--force]"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import MetaTrader5 as mt5
import pandas as pd

from config import DATA, TERMINAL

OUT = DATA / "D1"
OUT.mkdir(exist_ok=True)
WANT = ["US100.cash", "US500.cash", "US30.cash", "US2000.cash", "GER40.cash", "UK100.cash", "EU50.cash", "FRA40.cash",
        "JP225.cash", "AUS200.cash", "HK50.cash", "N25.cash", "SPN35.cash", "XAUUSD", "XAGUSD", "EURUSD", "GBPUSD",
        "USDJPY", "AUDUSD", "USOIL.cash", "UKOIL.cash"]
if "--crypto" in sys.argv:              # le telechargement D1 crypto est tres lent sur FTMO et les spreads y sont larges
    WANT += ["BTCUSD", "ETHUSD"]
COLS = ["time", "open", "high", "low", "close", "tick_volume", "spread_pts"]


def fetch(s, start):
    r = mt5.copy_rates_range(s, mt5.TIMEFRAME_D1, start, datetime.now() + timedelta(days=1))
    if r is None or len(r) == 0:
        return None
    d = pd.DataFrame(r)
    d["time"] = pd.to_datetime(d.time, unit="s")
    return d.rename(columns={"spread": "spread_pts"})[COLS]


def main():
    if not mt5.initialize(path=TERMINAL):
        sys.exit(f"MT5 init failed: {mt5.last_error()}")
    specs = []
    for s in WANT:
        info = mt5.symbol_info(s)
        if info is None:
            print(f"{s:12} absent", flush=True)
            continue
        mt5.symbol_select(s, True)
        f = OUT / f"{s}.parquet"
        if f.exists() and "--force" not in sys.argv:
            df = pd.read_parquet(f)
            new = fetch(s, df.time.iloc[-1].to_pydatetime())
            if new is not None:
                df = pd.concat([df[df.time < new.time.iloc[0]], new], ignore_index=True)
        else:
            df = fetch(s, datetime(2017, 12, 1))
        if df is None or not len(df):
            print(f"{s:12} pas d'historique D1 ({mt5.last_error()})", flush=True)
            continue
        df.to_parquet(f, index=False)
        specs.append(dict(symbol=s, point=info.point, digits=info.digits, contract=info.trade_contract_size,
                          swap_mode=info.swap_mode, swap_long=info.swap_long, swap_short=info.swap_short,
                          swap_3day=info.swap_rollover3days, tick_value=info.trade_tick_value, tick_size=info.trade_tick_size,
                          vol_min=info.volume_min, vol_step=info.volume_step, currency=info.currency_profit,
                          spread_now=info.spread, first=df.time.iloc[0].date(), last=df.time.iloc[-1].date(), bars=len(df)))
        print(f"{s:12} {len(df):5} barres {df.time.iloc[0].date()} -> {df.time.iloc[-1].date()} | swap L {info.swap_long} S {info.swap_short}", flush=True)
    mt5.shutdown()
    pd.DataFrame(specs).to_csv(OUT / "specs.csv", index=False)


if __name__ == "__main__":
    main()
