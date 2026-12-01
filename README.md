# FTMO_Quant

A systematic trading research lab built to find, validate and automate a strategy for the FTMO 2-Step prop-firm challenge.
It goes from raw MetaTrader 5 data to a live MQL5 bot, with strict out-of-sample rules and a "sceptic" that tries to kill every result before it is used.

Author: **Dorian Payet** (Financial Engineering, ESILV Paris). Working notes and the experiment journal are in French (`docs/`).

---

## What it does

```
MT5 data export ──► data quality scout ──► signal families ──► backtest engine (costs included)
                                                                        │
     live MQL5 bot  ◄── FTMO challenge simulator  ◄── sceptic (veto) ◄──┘
           ▲
           └── daily desk: refresh data, retest, monitor, propose (never trades on its own)
```

| Layer | Files | Role |
|---|---|---|
| Data | `data/export_mt5.py`, `data/export_d1.py`, `tools/scout.py` | Read-only export from MT5 to Parquet; the scout flags gaps and sparse months and sets the clean window per symbol (`DATA_CLEAN`) |
| Signals | `signals/*.py` | One file per family: opening-range breakout, fair value gaps, intraday momentum (noise zone), Connors-style mean reversion (RSI(2), IBS, R3, Double 7s, %b...), Raschke patterns |
| Engine | `engine/backtest.py`, `engine/daily.py` | Minute-bar and daily simulators, results in R multiples, historical spread plus slippage, conservative fills (stop wins if stop and target hit in the same minute) |
| Challenge simulation | `engine/ftmo.py`, `desk/portfolio.py` | Replays trade streams against FTMO rules (10 % target, 5 % daily loss, 10 % max loss, min trading days) and reports pass / fail rates and time to pass |
| Validation | `tools/skeptic.py` | Tries to break a strategy from its trade list: recent-window stress, rolling drawdowns, neighbour-parameter stability, lookahead review |
| Research | `research/expNN_*.py`, `results/` | One numbered experiment per file, its raw results in `results/`, and a line in `docs/journal.md` (tested, result, decision) |
| Live bot | `mql5/FTMO_Quant_Desk.mq5`, `mql5/*.set` | Multi-market MQL5 expert advisor on one chart, strategies declared in `InpSlots`, FTMO guardrails, push / Telegram reports |
| Desk | `desk/run.py` | Scheduled daily pipeline: data refresh, account check, retest of every family, sceptic, proposal, report |
| AI agents | `agents/`, `CLAUDE.md` | A team of Claude agents with one role each: scout, librarian, sweeper, sceptic, coder, watcher, messenger, chief |

## Validation rules

1. **TRAIN** (June 2021 to Dec 2023) to search and tune, **VALID** (Jan 2024 to June 2025) to check, **LOCKED** (July 2025 onwards) opened once for the final decision.
2. Every idea is **pre-registered** in the journal (rule, markets, central setting, grid, success criterion) before it is tested.
3. Costs are always included (historical spread plus slippage; swap taken from the MT5 tester for overnight positions).
4. A strategy is kept only if it holds on TRAIN **and** VALID, with 80+ trades, and if neighbouring settings also work.
5. Once LOCKED was used to choose between candidates, the only untouched test left is the **forward run** on a demo account.

## Key results

- **12+ strategy families screened** across up to 20+ markets (indices, FX, gold, oil).
- **Fair value gaps (Nasdaq, 15 min):** validated on history (PF 1.19 / 1.14 / 1.12 on TRAIN / VALID / LOCKED, 247 trades matched one for one between Python and the MT5 tester), then **rejected by the sceptic**: since April 2026, 106 trades at -19.2 R and PF 0.64, worse than any comparable window before.
- **Kept: IBS mean reversion** on CAC 40, Nasdaq, Dow Jones and WTI oil, 2 positions max, 2 % risk per trade: profit factor about **1.5**, simulated FTMO phase 1 **79 % passed / 12 % failed** on 2024-2026 (phase 2: 89 % / 11 %).
- **Python vs MT5 parity** on the live portfolio: 293 trades / +39 % in Python against 287 trades / +36 % in the MT5 strategy tester (2024-2026).

These are backtests and simulations, not a promise of future results.

## Live bot guardrails

- Stops opening trades at -2.5 % on the day, closes everything at **-4 %** on the day and stops at **-8 %** in total (80 % of the FTMO limits).
- Per-trade risk capped by the remaining daily and total margin; maximum number of open positions.
- Spread filter, catastrophe stop at 3 x daily ATR, forced exit after 10 trading days.
- The desk never launches MT5 and never sends orders: it writes proposals, a human decides.

## Run it

Windows, Anaconda, MetaTrader 5 with an FTMO account.

```
pip install -r requirements.txt
python data\export_mt5.py              # export history (MT5 must be open, read-only)
python tools\scout.py                  # data quality check
python research\exp00_engine_check.py  # engine sanity check
python research\exp10_connors_d1.py    # daily mean-reversion screen
python desk\run.py cycle               # full desk cycle
```

For Telegram reports, copy `desk/settings.example.json` to `desk/settings.json` and add your own bot token and chat id.
Market data files (`data/*.parquet`) are not included: export them from your own MT5 terminal.

## Repository layout

```
config.py            shared settings: symbols, periods, costs, FTMO rules
data/                MT5 export scripts (data files not included)
signals/             one strategy family per file
engine/              minute and daily backtest engines, FTMO simulator
research/            numbered experiments exp00 to exp10b
results/             experiment outputs (CSV), scout and sceptic reports
tools/               scout.py (data checks), skeptic.py (robustness)
desk/                daily pipeline, portfolio simulator, leaderboard, reports
mql5/                live expert advisors and presets
agents/, CLAUDE.md   AI agent team and its operating rules
docs/                journal, strategy library, setup notes (French)
```
