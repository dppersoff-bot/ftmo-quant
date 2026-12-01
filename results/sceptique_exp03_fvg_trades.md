# Sceptique - exp03_fvg_trades

Genere le 2026-11-25 10:37.

## 1. Donnees
- 0 trades retires sur 879 (donnees signalees par le Scout : debut propre 2021-09-01 00:00:00, mois exclus ['2021-09']).

## 2. Periodes
- TRAIN : 395 trades | PF 1.19 | R moyen +0.091 | total +35.9 R | gagnants 47%
- VALID : 247 trades | PF 1.14 | R moyen +0.069 | total +17.0 R | gagnants 44%
- LOCKED : 237 trades | PF 1.12 | R moyen +0.053 | total +12.5 R | gagnants 46%
- Par annee (R) : 2021 -6.5, 2022 +30.4, 2023 +12.0, 2024 +15.9, 2025 +14.5, 2026 -0.9
- Par trimestre (R) : 2021Q4 -6.5, 2022Q1 -0.9, 2022Q2 +7.4, 2022Q3 +8.8, 2022Q4 +15.1, 2023Q1 -4.1, 2023Q2 +0.6, 2023Q3 +12.0, 2023Q4 +3.5, 2024Q1 +5.8, 2024Q2 +1.8, 2024Q3 +3.3, 2024Q4 +5.1, 2025Q1 +8.3, 2025Q2 -7.2, 2025Q3 +10.5, 2025Q4 +3.0, 2026Q1 +18.2, 2026Q2 -8.9, 2026Q3 -9.3, 2026Q4 -1.0

## 3. La periode recente est-elle normale ?
- Recent (2026-04-07 -> 2026-11-23) : 106 trades | PF 0.64 | R moyen -0.181 | total -19.2 R | gagnants 35%
- Avant : 773 trades | PF 1.24 | R moyen +0.109 | total +84.6 R | gagnants 47%
- Pire fenetre de 106 trades avant : -2.7 R ; part des fenetres passees aussi mauvaises : 0.0%
- Tirage au hasard dans les trades passes : probabilite d'un resultat aussi mauvais = 0.49%
- Attention : si la date --depuis a ete choisie en regardant la courbe, cette probabilite est trop flatteuse ; la comparaison a la pire fenetre passee reste valable.

## 4. Fragilite
- PF sans les 5 % meilleurs trades : 0.95 (au lieu de 1.16)
- PF avec 0,05 R de cout en plus par trade : 1.05 ; avec 0,10 R : 0.95
- Note : gains plafonnes par un objectif fixe, retirer les meilleurs trades revient a retirer les objectifs atteints ; ce test est peu parlant ici.

## 5. Structure
- Achat : 468 trades | PF 1.21 | R moyen +0.097 | total +45.6 R | gagnants 48%  
- Vente : 411 trades | PF 1.1 | R moyen +0.048 | total +19.8 R | gagnants 43%
- Types de sortie par periode :

| row_0   |   stop |   target |   time |
|:--------|-------:|---------:|-------:|
| LOCKED  |   0.37 |     0.13 |   0.5  |
| TRAIN   |   0.43 |     0.17 |   0.39 |
| VALID   |   0.44 |     0.2  |   0.36 |

- Types de sortie, periode recente : {'time': 0.47, 'stop': 0.44, 'target': 0.08}
- Pire serie de pertes : 10 trades

## Verdict du sceptique

- **les 3 derniers trimestres sont negatifs**
- **la periode recente (-19.2 R sur 106 trades) est hors de ce que l'historique explique (p = 0.5%) : changement de regime probable**
