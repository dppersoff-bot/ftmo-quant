# FTMO_Quant

Laboratoire de recherche pour trouver et valider des stratégies avant de les mettre sur le challenge FTMO.

## Dossiers

| Dossier | Contenu |
|---|---|
| `config.py` | Tous les réglages communs : symboles, découpage des périodes, coûts, règles FTMO |
| `data/` | `export_mt5.py` (export de l'historique depuis MT5, lecture seule) et les fichiers `*_M1.parquet` |
| `engine/` | `backtest.py` (simulation des trades sur barres 1 minute, résultats en R) et `ftmo.py` (simulation de challenges) |
| `signals/` | Une stratégie par fichier : `orb.py` (range d'ouverture), `fvg.py` (Fair Value Gaps) |
| `research/` | Une expérience par fichier, numérotée : `exp00_...`, `exp01_...` |
| `results/` | Résultats bruts en CSV, un fichier par expérience |
| `mql5/` | Copie du bot MT5 (`FTMO_Quant_Breakout.mq5`) et des préréglages |
| `docs/journal.md` | Ce qui a été testé, ce qui a marché, ce qui a été rejeté |
| `docs/bibliotheque.md` | Stratégies documentées (papiers, traders connus) : testées et à tester |
| `tools/` | `scout.py` (contrôle des données) et `skeptic.py` (essaie de tuer une stratégie à partir de ses trades) |
| `agents/` + `CLAUDE.md` | L'équipe d'agents : scout, bibliothecaire, balayeur, sceptique (voir `CLAUDE.md`) |

## Commandes

Depuis ce dossier, avec Anaconda :

```
python data\export_mt5.py              # met à jour les données (MT5 doit être ouvert)
python tools\scout.py                  # contrôle des données (à relancer après chaque export)
python research\exp00_engine_check.py  # contrôle du moteur
python research\exp01_fvg.py US100.cash
```

Pour utiliser les agents dans Claude Code : `xcopy agents .claude\agents\ /I /Y` (une fois, puis après chaque modification).

## Règles de validation (à ne jamais contourner)

1. **TRAIN** (juin 2021 → déc. 2023) : on cherche et on règle.
2. **VALID** (janv. 2024 → juin 2025) : on vérifie que ça tient sur une période non utilisée pour régler.
3. **LOCKED** (juil. 2025 → aujourd'hui) : ouvert **une seule fois** par stratégie, avec `--final`, pour la décision finale. Si on règle à nouveau après l'avoir vu, il ne prouve plus rien.
   **Depuis le 25 nov. 2026, LOCKED n'est plus vierge** (il a servi à choisir entre candidats). Test vierge = forward sur le compte démo depuis `FORWARD_START`.
4. Coûts inclus : spread historique + glissement (`SLIPPAGE` dans `config.py`).
5. Données : seule la partie propre (`DATA_CLEAN` dans `config.py`, établie par `tools/scout.py`) est utilisée.
6. Une stratégie n'est retenue que si elle tient sur TRAIN **et** VALID, avec assez de trades (80+), et que les réglages voisins marchent aussi.

Note : l'ORB et le momentum intraday ont déjà été regardés sur 2025-2026 dans MT5, donc LOCKED n'est plus vierge pour eux.
Il l'est pour toute nouvelle stratégie (FVG, etc.).
