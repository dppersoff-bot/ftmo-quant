# FTMO_Quant - consignes pour Claude

Laboratoire de recherche pour trouver, valider puis automatiser (bot MT5) une stratégie qui passe le challenge FTMO 2-Step.
Lire `README.md` et `docs/organisation_fr.md` (organisation et règles de validation) et `docs/journal.md` (tout ce qui a déjà été testé) avant toute recherche.

## L'équipe d'agents (`agents/`)

Pour Claude Code, copier ces fichiers dans `.claude/agents/` (commande dans le README). Ailleurs, demander simplement « fais le travail du sceptique » : chaque fichier décrit le rôle.

Chaque agent a un seul rôle. Une idée suit toujours ce chemin, dans cet ordre :

1. **scout** : contrôle les données (`python tools\scout.py`). Si un symbole est « A VERIFIER », on corrige `DATA_CLEAN` dans `config.py` avant de tester quoi que ce soit dessus.
2. **bibliothecaire** : propose la prochaine idée à tester depuis `docs/bibliotheque.md` (stratégies documentées : papiers, traders connus), vérifie qu'elle n'a pas déjà été testée dans le journal, et écrit sa **fiche de pré-inscription** (règle, marchés, réglage central, grille, critère de réussite) dans le journal AVANT le test.
3. **balayeur** : écrit `research/expNN_*.py`, balaie la grille sur TRAIN puis VALID, vérifie que les réglages voisins tiennent, sauvegarde les trades dans `results/expNN_*_trades.csv`.
4. **sceptique** : essaie de tuer le résultat (`python tools\skeptic.py results\expNN_..._trades.csv --symbole ...`), relit le code pour le regard vers le futur, et rend un verdict : REJETÉ / À SURVEILLER / ACCEPTÉ. Il a un droit de veto.

Seule une stratégie acceptée par le sceptique passe au test vierge (voir ci-dessous), puis au bot MT5.

## Règles qui ne se discutent pas

- TRAIN pour chercher, VALID pour vérifier. **LOCKED n'est plus vierge** : il a servi à choisir entre candidats (exp04-exp08). On peut le regarder, mais il ne prouve plus rien à lui seul.
- Le seul test encore vierge est le **forward sur le compte démo FTMO** depuis `FORWARD_START` (config). On ne retouche pas un réglage pendant son forward.
- Coûts toujours inclus (spread + `SLIPPAGE`). Pour les positions de nuit, le swap compte (le moteur Python ne le calcule pas encore : le chiffre MT5 fait foi).
- Une expérience = un fichier `research/expNN_nom.py` + ses résultats dans `results/` + une ligne dans `docs/journal.md` (testé, résultat, décision).
- Jamais d'ordre réel envoyé depuis Python : `data/export_mt5.py` est en lecture seule.

## Commandes (Windows, Anaconda)

```
python tools\scout.py                 # contrôle des données (mémoire : ne recontrôle pas un fichier inchangé)
python tools\skeptic.py <trades.csv> --symbole US100.cash [--depuis AAAA-MM-JJ]
python research\expNN_xxx.py
```

## Le desk (depuis le 30 nov. 2026)

Objectif de Dorian pour ce compte : **passer le challenge vite, sans le faire sauter tout de suite**. Guide complet : `docs/lancement_fr.md`.

- **Bot live** : `mql5/FTMO_Quant_Desk.mq5` (multi-marches, un seul graphique), strategies decrites dans `InpSlots` ; reglages dans `mql5/FTMO_Quant_Desk_*.set`. Parite verifiee avec le testeur MT5 (287 trades / +36 % contre 293 / +39 % en Python, 2024-2026).
- **Pipeline** : `python desk\run.py cycle` (tache Windows quotidienne « FTMO_Quant_Desk » a 20:05). Il ne lance JAMAIS MT5 (le lancer demarre les bots attaches) et n'envoie aucun ordre.
- **Moteur journalier** : `engine/daily.py` + `signals/connors.py` ; portefeuille et simulation FTMO realiste : `desk/portfolio.py` (`challenge_sim_w`).
- **Agents** : `chef` (orchestre un cycle), `veilleur` (web), `bibliothecaire`, `codeur` (Python + MQL5 + parite), `sceptique` (veto), `messager` (Telegram), `scout`. Quand Dorian dit « lance le desk », suis `agents/chef.md`.
- Le bot live ne change que sur decision de Dorian : une proposition = un `.set` dans `mql5/proposals/` + verdict du sceptique.
