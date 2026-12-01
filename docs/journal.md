# Journal de recherche

Chaque ligne : date, ce qui a été testé, résultat, décision. Les chiffres viennent du testeur MT5 (15-16 nov.) ou du moteur Python (à partir du 24 nov.).

## Testé dans MT5 (15-16 nov. 2026)

| Stratégie | Marché | 2022-2024 | 2025-2026 | Décision |
|---|---|---|---|---|
| Cassure de range de session | Or | PF 1,06 | — | Rejetée |
| Momentum intraday (zone de bruit) | US100 | PF 1,41 | PF 1,04-1,08 | Gardée dans le portefeuille, affaiblie depuis 2025 |
| Momentum intraday | US500, US30, DAX | négatif ou incohérent | — | Rejetée |
| Achat des replis RSI(2), 1-5 jours | US100 | PF 1,51 | PF 1,19 | Gardée dans le portefeuille |
| ORB 5 min (Zarattini & Aziz) | US100 | PF 1,15 | PF 1,14 | Gardée : seule stable sur les deux périodes |
| ORB 15 / 30 min | US100 | PF 1,30 / 1,20 | PF 1,01 / 1,01 | Rejetées |
| **Portefeuille US100** (momentum 1,5 % + ORB 0,4 % + replis 1,0 %) | US100 | 9 réussis / 1 échoué | 4 réussis / 3 échoués | **Meilleur candidat actuel** — préréglage `FTMO_Quant_PORTFOLIO_US100` |

## Moteur Python (à partir du 24 nov. 2026)

Données : M1 de janv. 2021 au 24 nov. 2026 (US100, US500, US30, GER40). Glissement standard inclus sauf mention.

- **exp00 – contrôle du moteur (24 nov.)** : ORB 5 min sans glissement = PF 1,14 / 1,11, identique au testeur MT5 → moteur validé.
  Avec 1 point de glissement par ordre : PF 1,05 / 1,05. **L'ORB est très sensible à l'exécution** ; les résultats MT5 du portefeuille étaient optimistes.
- **exp01 – FVG, 288 réglages (24 nov.)** : seuls 20 % des réglages positifs sur VALID → les FVG en général n'ont pas d'avantage.
  Une famille cohérente ressort : 15 min, ouverture NY (16:35-18:30 serveur), entrée au bord, stop bougie 1, filtre VWAP.
- **exp02 – robustesse (24 nov.)** : US100 = 100 % des voisins positifs sur TRAIN, 75-83 % sur VALID, tient avec glissement x2.
  US500 et US30 : négatif → ne marche que sur le Nasdaq.
- **exp03 – LOCKED ouvert une fois (24 nov.)**, réglage central (2R, 6 bougies, trou ≥ 0,03 ATR, 2 max/jour) :
  PF 1,24 (TRAIN) / 1,14 (VALID) / **1,12 (LOCKED)** → validé. Par année (R) : 2021 +4,8 · 2022 +30,4 · 2023 +12,0 · 2024 +15,9 · 2025 +14,5 · 2026 −0,9.
  Challenges simulés, risque 1 % : 76 % réussis sur tout l'historique, **56 % sur la période LOCKED** (médiane 70 jours).
  Ajouter l'ORB n'améliore pas (corrélation 0,24, mais ORB trop faible après glissement).
  **Décision : FVG NY 15 min retenu comme stratégie principale candidate.** Reste à comparer avec momentum + replis repassés au même moteur.

- **exp04 – les 4 stratégies US100 au même moteur (24 nov.)** : TRAIN+VALID / LOCKED en PF — FVG 1,20 / 1,12 · momentum 1,30 / 0,99 · replis 1,61 / 1,29 (peu de trades) · ORB 1,02 / 1,11.
  Corrélations journalières faibles (−0,08 à 0,31). Toutes les combinaisons : ~95 % de challenges réussis sur TRAIN+VALID mais **45-56 % sur LOCKED**.
  Combiner les stratégies US100 n'améliore pas la période récente. Meilleur compromis : FVG seul, risque 0,75-1 %.
- **exp01 corrigé + DAX et or (24 nov.)** : fenêtre « Londres » corrigée (10:05-13:00 serveur). DAX : 53 % des réglages positifs sur VALID ; or : 14 %.
  La même famille FVG (15 min, ouverture NY, stop bougie 1) ressort en tête sur les deux.
- **exp05 – règle FVG US100 appliquée telle quelle à 6 marchés (24 nov.)** : PF LOCKED — US100 1,12 · GER40 0,85 · or 0,88 · US500 0,95 · EURUSD 0,81 · US30 0,72.
  **Échec hors Nasdaq** : la règle ne se généralise pas. Portefeuille multi-marchés = PF 0,92 sur LOCKED, et pire journée jusqu'à −8,6 % (trop de trades simultanés). **Rejeté.**
  **Décision : seul candidat restant = FVG US100, risque 0,75-1 %, ~50-56 % de réussite sur la période récente.**

- **exp06 – tri large, 12 familles x 4 marchés (24 nov.)**. Part des réglages positifs sur VALID : dérive de nuit 100 % · tendance lente 88 % · cassure après journée calme (NR7) 66 % · FVG 100 % (2 réglages) ·
  repli VWAP 22 % · cassure/rejet plus haut-bas de la veille 3-19 % · gaps 6 % · dernière heure 0 %. **Les FVG ne sont pas la meilleure famille en VALID.**
- **exp07 – LOCKED pour une liste fixée à l'avance + rotation adaptative (24 nov.)**. PF avant / LOCKED :
  dérive de nuit 1,15 / **1,21** · FVG US100 1,20 / **1,12** · tendance 20 j 1,58 / 1,00 · NR7 1,37 / 0,79 · portefeuille B+C+D 1,29 / 1,06 ·
  **rotation 3 meilleurs sur 6 mois 0,96 / 0,87 · rotation 5 sur 12 mois 1,02 / 0,97 → la rotation adaptative échoue** (elle achète ce qui vient de marcher, juste avant que ça s'arrête).
  Dérive de nuit 4 marchés à 0,5 % : 87 % de challenges réussis sur LOCKED, mais elle perd en marché baissier (PF 0,83-0,96 en 2022) : c'est surtout un pari que les indices montent.
- **exp08 – FVG + dérive de nuit (décidé après LOCKED, chiffre optimiste)** : corrélation 0,0. Réussite LOCKED ~50 % comme FVG seul, mais plus rapide (42 j au lieu de 70 j) ;
  2022 : 96 % de réussite (FVG porte le résultat). **Candidat retenu : FVG US100 1 % + nuit US100 0,5 % + nuit or 0,5 %.**

- **24 nov. – bot MT5 mis à jour** : mode `InpStrategy=6` (FVGN) = FVG 15 min US100 (1 %) + dérive de nuit (0,5 %). Compilé sans erreur.
  Préréglages : `FTMO_Quant_FVG_NUIT_US100` (graphique US100.cash) et `FTMO_Quant_NUIT_XAUUSD` (graphique XAUUSD, nuit seule).
  À faire : vérifier dans le testeur MT5 qu'il reproduit les trades du moteur Python (nécessite de fermer MT5 quelques minutes).
- **24 nov. – vérification MT5 vs Python (VALID, 2024 → juin 2025)** : FVG = 247 trades des deux côtés, PF 1,13 (MT5) vs 1,14 (Python) → **bot conforme**.
  Nuit US100 = 370 trades, PF 1,23 (MT5) vs 385 trades, PF 1,36 (Python) : écart dû surtout aux **frais de financement de nuit (swap)** que le moteur Python ne compte pas. Le chiffre MT5 est le plus réaliste ; la nuit reste positive.

## Équipe d'agents (25 nov. 2026)

Mise en place inspirée d'une vidéo « AI quant research team with Claude Code » : scout (données), bibliothécaire (idées documentées + pré-inscription), balayeur (grilles), sceptique (veto). Voir `CLAUDE.md`, `tools/`, `agents/`.

- **Scout – 25 nov.** : l'export MT5 n'est **pas en vraie M1** (≈ 1 barre/heure) avant sept. 2021 (US100, US500), avant janv. 2022 (GER40), et en sept.-oct. 2023 (US500, GER40, US30, XAUUSD) ; 2021-09 et 2023-11 à moitié vides.
  TRAIN contenait donc des mois faux. Corrigé : `DATA_CLEAN` dans `config.py`, appliqué par `engine.backtest.load()`.
  Heure serveur : l'ouverture US est bien à 16:30 toute l'année (pas de décalage pour les stratégies US100). Francfort passe à 11:00 serveur pendant les semaines de décalage d'heure US/Europe (fenêtres DAX à revoir si on y revient).
  Spread nul sur ~1-2 % des barres (14 % sur US30 et EURUSD) : coûts un peu sous-estimés sur ces deux-là.
- **exp03 relancé avec données propres** (aucun réglage changé) : FVG US100 PF 1,19 (TRAIN, au lieu de 1,24) / 1,14 / 1,12. Conclusion inchangée sur l'historique.
- **Sceptique – FVG US100 (25 nov.)** : **depuis avril 2026, 106 trades, −19,2 R, PF 0,64, 35 % de gagnants**. Avant, la pire série de 106 trades faisait −2,7 R :
  c'est hors de tout ce que l'historique a connu (tirage au hasard : ~0,5 %). Seulement 8 % d'objectifs atteints (18 % avant). Les 3 derniers trimestres sont négatifs.
  Le PF LOCKED de 1,12 vient de juil. 2025 → mars 2026 ; la partie la plus récente perd.
  **Verdict : À SURVEILLER, pas sur le vrai challenge pour l'instant.** À faire : le faire tourner sans retouche sur le compte démo (forward à partir du 25 nov.) et ne le remettre sur le vrai compte que si le forward redevient positif.
  LOCKED a servi à choisir entre candidats (exp04 à exp08) : il ne compte plus comme test vierge.
- **Prochaine idée (bibliothécaire)** : surcouches de risque (taille selon la volatilité, coupe-circuit après une série de pertes) sur les stratégies existantes, à pré-inscrire avant test. Voir `docs/bibliotheque.md`.

## Recherche communautaire (30 nov. 2026)

Tour de Reddit, MQL5, forums EA et avis Trustpilot / Forex Peace Army à la recherche d'un bot « qui passe FTMO ».
- Aucun bot vendu crédible : beaucoup de grid / martingale cachés, des historiques de quelques jours, et un risque de **corrélation de comptes** (FTMO prévient qu'un EA tiers est utilisé par d'autres traders ; des comptes ont été fermés pour ça).
- Le seul témoignage solide (r/Forex, 200k FTMO 2-Step passé) : EA **personnel**, ouverture US, 1 trade/jour max, risque fixe calé sur le drawdown d'un backtest de 5 ans, plus d'un an pour passer. Rien de nouveau : déjà couvert par exp00 / exp04 (ORB, momentum).
- L'idée « faire tourner tous les robots en démo et prendre les meilleurs de la semaine » (Algotradingspace) = rotation adaptative, déjà rejetée en exp07.
**Décision : pas d'achat de bot. On continue le labo avec la prochaine idée du bibliothécaire.**

## exp09 - surcouches de risque (pré-inscription, 30 nov., AVANT le test)

- **Base** : candidat retenu exp08 = FVG US100 1 % (trades exp03, données propres) + nuit US100 0,5 % + nuit or 0,5 % (trades exp06, filtrés par `DATA_CLEAN`). Aucun signal modifié.
- **A. Risque selon la volatilité** (Moreira & Muir 2017) : multiplicateur = cible / vol réalisée, borné entre 0,5 et 1,5. Vol = écart-type des rendements journaliers du symbole sur n jours, connue la veille ; cible = médiane de cette vol depuis le début (connue à date). Grille n ∈ {10, 20, 40}, central 20.
- **B. Coupe-circuit sur la courbe de résultats**, par stratégie : risque plein si le R cumulé (trades fantômes compris) est au-dessus de sa moyenne mobile sur N trades, sinon risque × k. Grille N ∈ {20, 50, 100}, k ∈ {0 ; 0,5}, central N = 50, k = 0,5.
- **C.** A + B, réglages centraux.
- **Critère de réussite** (tout doit tenir) : sur TRAIN+VALID (juin 2021 → juin 2025), réussite des challenges ≥ base − 5 points et pire jour pas pire ; depuis avril 2026, perte de la base réduite d'au moins 30 % ; au moins 2 voisins sur 3 vont dans le même sens. LOCKED donné pour information (non vierge). Sinon : rejet.
- **exp09 - résultat (30 nov.)** (`results/exp09_overlays.csv`). Base : 82 % de challenges réussis avant juil. 2025, pire jour −3,0 %, **−17,2 % depuis avril 2026** (dont FVG −19,2 %).
  **A (volatilité) : rejeté.** Réussite 72-73 % (−9 à −10 points), pire jour −3,8 %. Ne réduit presque pas la perte récente.
  **B central (N = 50, k = 0,5) : passe ses 3 critères** : 84 % réussite, pire jour −2,9 %, perte récente −11,4 % (−34 %). Voisins : N = 50 / k = 0 passe aussi (77 % ; −5,6 % récent) ; N = 100 / k = 0,5 va dans le bon sens mais ne réduit la perte que de 22 % ; N = 20 / k = 0,5 casse la réussite (73 %). N = 20 / k = 0 s'effondre (46 %) : **les réglages courts sont fragiles**.
  C (A + B) : pire jour −3,65 %, rejeté.
  Contrôle du regard vers le futur : le coupe-circuit n'utilise que les trades fermés avant l'entrée ; la vol est décalée d'un jour.
  **Verdict : À SURVEILLER.** Le coupe-circuit B (N = 50, k = 0,5) limite la casse sans abîmer l'historique, mais **la période récente reste perdante (−11 %)** : il réduit les dégâts sans régler le vrai problème, c'est-à-dire l'avantage du FVG qui s'est effacé depuis avril 2026. À ajouter au bot seulement en protection, pas comme raison de repasser sur le vrai challenge.

## Changement d'objectif (30 nov. 2026)

Dorian : ce compte compte peu ; priorité = **lancer vite un bot et passer le challenge**, sans le faire sauter tout de suite. On accepte un risque plus élevé, mais les règles de validation restent (pré-inscription, TRAIN/VALID, sceptique).

## exp10 - corpus Connors + effets documentés, barres D1 longues (pré-inscription, 30 nov., AVANT le test)

- **Données** : historique D1 de MT5 (`data/export_d1.py`), de fin 2017 à aujourd'hui, ~20 marchés (indices, or, argent, grandes paires, pétrole, crypto). Moteur `engine/daily.py` : entrée à la clôture, stop catastrophe à 3 ATR, stop testé avant la sortie, **swap MT5 compté**, spread + glissement.
- **Familles** (`signals/connors.py`), réglage central en premier : RSI(2) (seuil 10, tendance 200 j, sortie moyenne 5 j), Double 7s, R3, RSI cumulé, %b, 3 jours plus bas, jours de baisse, IBS, fin de mois. Achat ET version vente symétrique.
- **Périodes D1** : DEV 2018 → 2023, VALID 2024 → juin 2025, LOCKED juil. 2025 → aujourd'hui (déjà vu pour le RSI(2) sur US100, donc non vierge pour celui-là), RÉCENT depuis avril 2026.
- **Critères (fixés avant)** :
  1. Famille réelle : ≥ 60 % des combinaisons (marché × réglage) avec PF > 1 sur VALID **et** sur LOCKED.
  2. Marché retenu pour une famille : réglage central PF ≥ 1,15 sur DEV, ≥ 1,10 sur VALID, ≥ 1,0 sur LOCKED, ≥ 40 trades sur DEV.
  3. Portefeuille : réglages centraux retenus, nombre de positions simultanées plafonné, simulation FTMO phase 1 (10 %) et phase 2 (5 %) sur VALID + LOCKED. Le risque choisi maximise la réussite tant que l'échec reste ≤ 30 %.
- **exp10 - résultat (30 nov.)** (`results/exp10_screen.csv`, 21 marchés D1 2018 → 2026, swap compté).
  **Toutes les versions VENTE perdent** (14-21 % de combinaisons positives sur VALID) : retour à la moyenne = achat seulement, comme chez Connors.
  Achat : R3 (62 % / 71 %) et **IBS (60 % / 70 %) passent le critère 1** ; RSI(2), RSI cumulé, %b, Double 7s sont juste en dessous (56-58 % sur VALID, 63-67 % sur LOCKED) ; fin de mois : non (39 % / 43 %).
  Critère 2 : **4 marchés retenus, tous IBS (seuil 0,2, sans filtre de tendance)** : CAC 40 (PF 2,11 / 2,26 / 1,59), Nasdaq (1,41 / 1,15 / 1,71), Dow Jones (1,28 / 1,37 / 2,33), pétrole WTI (1,39 / 1,25 / 1,26). R3 : aucun marché (trop peu de trades).
  Depuis avril 2026 : CAC 1,96, Dow 1,71, Nasdaq 0,84, pétrole 0,90.
- **exp10b - portefeuille IBS 4 marchés** (`results/exp10b_portfolio.csv`). Simulateur corrigé (`desk/portfolio.challenge_sim_w`) : recul d'1 ATR simultané sur toutes les positions ouvertes, coupe-circuit du bot à −4 % modélisé, swap compté.
  **Note honnête** : la grille de risque a été élargie (jusqu'à 4 %) APRÈS un premier passage dont le meilleur était au bord (2 %).
  **Choix pré-inscrit (VALID+LOCKED, échec ≤ 30 %) : 2 positions max, 2 % par trade → phase 1 79 % réussis / 12 % échoués (médiane 201 j), phase 2 89 % / 11 % (81 j) ; DEV : 60 % / 1 % (238 j).** PF 1,57.
  Plus vite : 3 % → 52 % / 48 % en 99 j ; 4 % → 56 % / 44 % en 67 j (DEV 47 % / 53 %). **Le vrai frein est la perte journalière de 5 %**, pas l'avantage de la stratégie.
  **Décision : bot `FTMO_Quant_Desk` mode « équilibré » (2 %, 2 positions) ; mode « rapide » (3 %) disponible si Dorian accepte ~50 % d'échec.**
- **30 nov. - bot `FTMO_Quant_Desk` (v2.00)** : multi-marchés depuis un seul graphique, stratégies lues dans `InpSlots`, garde-fous FTMO (pause du jour à −4 %, arrêt à −8 %, arrêt à l'objectif, micro-trades pour les 4 jours minimum), push + Telegram, MQL5 pur (VPS). Compilé : 0 erreur, 0 avertissement.
  **Parité testeur MT5 vs Python (2024 → nov. 2026, 2 %, 2 positions, sans garde)** : 287 trades / +36,2 % contre 293 / +39,4 % → **bot conforme**.
- **30 nov. - desk** : `desk/run.py` (données → compte → tests → sceptique → proposition → rapport + Telegram), tâche Windows quotidienne 20:05 « FTMO_Quant_Desk ». Premier cycle : rien d'anormal, stratégie en place conservée. Agents ajoutés : chef, veilleur, codeur, messager.
  Remarque : le terminal MT5 du PC contient encore l'ancien bot `FTMO_Quant_Breakout` sur deux graphiques du compte d'essai ; MT5 laissé fermé.
- **30 nov. - nettoyage MT5** (à la demande de Dorian, MT5 fermé) : `FTMO_Quant_Breakout` retiré des graphiques US100.cash et XAUUSD du profil Default (sauvegarde : `results/backup_charts_2026-11-30/`). `Assistant_FTMO_Telegram_DXY` (graphique XAUUSD) laissé : il n'envoie aucun ordre.
- **30 nov. 21:58 - bot installe sur le vrai challenge** (541168913, FTMO-Server4, 10k 2-Step, solde 9 941,93 $ = -0,58 % apres trades manuels) : graphique US100.cash M5, reglage EQUILIBRE. Correction : capital initial force a 10 000 (detecte a 9 942, l'objectif aurait ete faux) ; ajoute aux .set. Taches Windows : ouverture MT5 en semaine 21:35, desk en semaine 22:01.
- **30 nov. 22:10 - bug corrige** : le bot a pris sa decision du jour a 22:53 serveur alors qu'Algo Trading etait encore coupe, l'a marquee comme faite, et ne l'a pas refaite apres la relance de 22:57 (les variables globales MQL5 survivent a un changement de parametres). Signal manque : USOIL IBS 0,17 a 22:57. Correctif : la decision n'est consommee que si le trading est autorise (bouton + case du bot). Recompile, 0 erreur. Fichiers .set reecrits sans BOM (le desk lisait 0 slot) ; desk/run.py lit en utf-8-sig.
- **30 nov. 22:15 - trade petrole rattrape** : decision relancee par le bot (heure de decision temporairement 23:15 serveur, validee par Dorian), achat USOIL.cash 0,20 lot @ 83,454, stop 73,914 (risque 191 $). Heure remise a 22:50.
- **30 nov. 22:22 - messages Telegram detailles** (bot Telegram prive) : demarrage, ouverture (raison, mesure, lot, stop, risque, regle de sortie), decision du soir (chaque marche : indicateur et verdict), cloture (resultat en $ et en R, raison, duree), bilan du jour (positions, progression vers l'objectif, marges), alertes. Push telephone gardes courts. Desk : Telegram configure dans desk/settings.json.

## exp11 - Turtle Soup Plus One, version cloture D1 (pre-inscription, 30 nov. 22:50, AVANT le test)

- **Source** : Raschke & Connors, « Street Smarts » (1995), regles recoupees (TradingMarkets 2006, Traders.com 2005, MQL5 2016) ; fiche dans `docs/bibliotheque.md`.
- **Regle testee (achat seulement, comme le screen du desk)** : jour 1 = la cloture est au plus bas ou sous l'ancien plus bas de n jours (plus bas des n barres finissant la veille), et ce plus bas date d'au moins g jours. Jour 2 = **achat a la cloture si elle repasse au-dessus de cet ancien plus bas** (sinon le signal tombe). Filtre de tendance optionnel (moyenne ma).
- **Sortie** : cloture au-dessus du plus haut de la veille (premier jour de force) ; maximum 10 jours et stop catastrophe 3 ATR (moteur exp10).
- **Ecarts avec l'original, declares** : entree a la cloture au lieu d'un ordre stop intraday au niveau ; stop 3 ATR au lieu du plus bas des 2 jours ; sortie fixe au lieu de « moitie en 2-6 barres + stop suiveur » (laisse au trader par les auteurs).
- **Grille (centrale en premier)** : n {20, 10, 30}, g {3, 4}, ma {0, 200}. Module `signals/raschke.py`, famille `tsoup1`.
- **Criteres** : ceux d'exp10, inchanges (famille reelle >= 60 % de combinaisons PF > 1 sur VALID et LOCKED ; marche retenu = central PF >= 1,15 DEV, >= 1,10 VALID, >= 1,0 LOCKED, >= 40 trades DEV). Risque attendu : peu de trades par marche (signal rare).
- Pas encore code dans le bot MT5 (`EA_FAMILIES` non modifie) : le desk ne peut donc pas en faire une proposition ; il faudra le codeur MQL5 + parite si la famille passe.
- **exp11 - resultat (30 nov. 22:45)** (`desk/leaderboard.csv`, famille `tsoup1`). Signal tres rare : reglage central 160 trades sur DEV pour 21 marches (~1 par marche et par an). **0 combinaison sur 252** n'a assez de trades (>= 10 VALID, >= 5 LOCKED) pour etre jugee ; aucun marche retenu.
  Pour information (hors criteres) : reglage central, tous marches regroupes 2018-2026, 245 trades, **PF 0,89, -0,02 R par trade** ; annees positives 3 sur 9.
  Controle du futur : signal identique quand on coupe les 50 dernieres barres (US500).
  **Verdict : REJETE** (trop rare, et negatif une fois regroupe). Turtle Soup simple (ordre stop intraday) non testable dans le moteur D1 ; pas de nouvelle tentative prevue sur cette famille.

## Cycle du desk - 30 nov. 22:45 (chef, tache planifiee)

Pipeline : MT5 ferme sur le PC (donnees non mises a jour, compte suivi par le bot du VPS) ; rien de hors norme ; IBS 4 marches conserve (phase 1 71 % / 12 %). Veille : Street Smarts (Turtle Soup) ; exp11 rejete. Aucune proposition dans `mql5/proposals/`, donc pas de sceptique. Prochaine veille : reste de Street Smarts (80-20, Momentum Pinball) ou Quantpedia.

## exp12 - 80-20 de Raschke, version cloture D1 (pre-inscription, 30 nov. 22:55, AVANT le test)

- **Source** : Street Smarts (1995) via MQL5 (Puzanov 2016) ; fiche dans `docs/bibliotheque.md`. Choisi car c'est la seule idee de cette veille testable en D1 ; Momentum Pinball demande du H1.
- **Regle (achat seulement)** : jour 1 = ouverture dans les b hauts du range, cloture dans les b bas, et (si f = 1) range > moyenne des ranges des 20 jours precedents. Jour 2 = le plus bas casse celui du jour 1 **et la cloture revient au-dessus du plus bas du jour 1** -> achat a la cloture. Filtre de tendance optionnel ma.
- **Sortie** : cloture au-dessus du plus haut de la veille ; max 10 jours, stop catastrophe 3 ATR (moteur exp10).
- **Ecarts declares** : entree a la cloture au lieu de l'ordre stop intraday ; seuil « 5 ticks » remplace par « casse stricte » ; stop 3 ATR au lieu du plus bas du jour ; sortie fixe au lieu du stop suiveur.
- **Grille (centrale en premier)** : b {0,2 ; 0,25 ; 0,15}, f {1, 0}, ma {0, 200}. Famille `r8020` dans `signals/raschke.py`.
- **Criteres** : ceux d'exp10, inchanges. Recoupement attendu avec IBS (cloture basse le jour 1) : si retenu, le sceptique devra verifier que ce n'est pas un doublon d'IBS.
- **exp12 - resultat (30 nov. 22:50)** (`desk/leaderboard.csv`, famille `r8020`). Controle du futur : signal identique en coupant les 50 dernieres barres.
  Critere 1 passe **de justesse** : 65 % / 61 % de combinaisons PF > 1 (mais seulement 79 combinaisons sur 252 ont assez de trades, surtout sans filtre de range). Critere 2 : **aucun marche retenu** (reglage central = 599 trades DEV sur 21 marches, moins de 40 par marche ; meilleurs : petrole WTI 2,79 / 2,11 / 1,30 sur 25 trades DEV, Dow 1,40 / 1,95 / 3,44 sur 24).
  Pour information : sans filtre de range, tous marches regroupes 2018-2026, 1 321 trades, **PF 1,01** (rien). Recoupement avec IBS < 0,2 : 25 signaux sur 1 446, ce n'est pas un doublon.
  **Verdict : NON RETENU** (aucun marche ne passe ; avantage regroupe nul). Pas de proposition, pas de code MQL5.

## Cycle du desk - 30 nov. 22:50 (2e cycle, lance a la main par Dorian)

Pipeline : identique au cycle de 22:45 ; il dit MT5 ferme et aucun process `terminal64` n'est visible depuis la session du desk, alors que Dorian dit MT5 ouvert avec le bot live (a verifier : autre session Windows ou VPS). Rien touche. Veille : 80-20 et Momentum Pinball (Street Smarts) ; exp12 (80-20 a la cloture) non retenu ; Momentum Pinball garde pour un futur moteur H1. Street Smarts est fini pour le D1 ; prochaine source : Quantpedia.
