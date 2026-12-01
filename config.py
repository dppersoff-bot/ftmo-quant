"""Reglages communs du projet. Tout le reste importe ce fichier."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

TERMINAL = r"C:\Program Files\FTMO Global Markets MT5 Terminal\terminal64.exe"
SYMBOLS = ["US100.cash", "US500.cash", "GER40.cash", "US30.cash", "XAUUSD", "EURUSD"]
EXPORT_START = (2021, 1, 1)

# Decoupage des donnees (heure serveur FTMO = Paris + 1h).
# LOCKED ne s'ouvre qu'une fois, pour la decision finale (research/*.py --final).
TRAIN = ("2021-06-01", "2023-12-31")
VALID = ("2024-01-01", "2025-06-30")
LOCKED = ("2025-07-01", "2026-12-31")
# LOCKED a servi a choisir entre plusieurs candidats (exp04 a exp08) : il ne compte plus comme test vierge.
# Le seul test encore vierge est le FORWARD : le bot tourne sur le compte demo a partir de cette date, sans retouche.
FORWARD_START = "2026-11-25"

# Partie propre des donnees, d'apres tools/scout.py (25 nov. 2026). engine.backtest.load() applique ce filtre.
# Avant la date de debut, l'export MT5 ne contient qu'environ 1 barre par heure (pas de vraie M1).
# 2023-09 et 2023-10 sont dans le meme cas pour 4 symboles ; 2021-09 et 2023-11 sont a moitie vides.
DATA_CLEAN = {
    "US100.cash": ("2021-10-01", []),
    "US500.cash": ("2021-10-01", ["2023-09", "2023-10", "2023-11"]),
    "GER40.cash": ("2022-01-01", ["2023-09", "2023-10", "2023-11"]),
    "US30.cash": ("2021-01-01", ["2023-09", "2023-10", "2023-11"]),
    "XAUUSD": ("2021-01-04", ["2023-09", "2023-10", "2023-11"]),
    "EURUSD": ("2021-01-01", []),
}

# Glissement ajoute a chaque ordre au marche / stop, en prix (en plus du spread historique).
import os
_SLIP_MULT = float(os.environ.get("FQ_SLIP_MULT", "1"))   # FQ_SLIP_MULT=0 ou 2 pour tester la sensibilite
SLIPPAGE = {k: v * _SLIP_MULT for k, v in {"US100.cash": 1.0, "US500.cash": 0.25, "GER40.cash": 1.0,
                                           "US30.cash": 2.0, "XAUUSD": 0.10, "EURUSD": 0.00002}.items()}

# Regles FTMO 2-Step (en % du capital initial).
FTMO = dict(target=10.0, daily_loss=5.0, max_loss=10.0, min_days=4, guard=0.8, reset_hour=1)
