# Rapport Scout - qualite des donnees

Genere le 2026-11-25 10:36.

| Symbole | Fichier | Debut propre | Trous anormaux | Spread nul | Mauvais ticks | Ouverture conforme | Verdict |
|---|---|---|---|---|---|---|---|
| US100.cash | 2021-01-21 -> 2026-11-24 | 2021-09-01 | 254 | 0.9 % | 14 | 94.9 % | **A VERIFIER** |
| US500.cash | 2021-01-21 -> 2026-11-24 | 2021-09-01 | 513 | 2.0 % | 1 | 93.9 % | **A VERIFIER** |
| GER40.cash | 2021-05-18 -> 2026-11-24 | 2022-01-01 | 296 | 2.0 % | 2 | 84.6 % | **A VERIFIER** |
| US30.cash | 2020-12-31 -> 2026-11-24 | 2021-01-01 | 312 | 14.1 % | 7 | 99.3 % | **A VERIFIER** |
| XAUUSD | 2021-01-04 -> 2026-11-24 | 2021-01-04 | 320 | 2.6 % | 12 | - % | **A VERIFIER** |
| EURUSD | 2020-12-31 -> 2026-11-24 | 2021-01-01 | 73 | 13.1 % | 3 | - % | **A VERIFIER** |

## US100.cash

- Pause quotidienne : 23:49 ; trous anormaux par periode : {'TRAIN': 220, 'LOCKED': 18, 'VALID': 16}
- Mois les plus troues : {'2021-09': 194, '2025-11': 7, '2022-09': 4, '2022-06': 3}
- Plus gros trous : 2023-04-07 16:14 (3411 min), 2026-04-03 16:14 (3411 min), 2022-11-25 19:59 (3186 min), 2025-07-04 19:59 (3186 min), 2026-06-19 19:59 (3186 min)
- Spread median 1.45 ; nul sur 0.9 % des barres ; extremes (>20x) : 0
- Mauvais ticks : 14 {'LOCKED': 6, 'VALID': 5, 'TRAIN': 3} (ex. 2022-07-13 15:29, 2022-11-10 15:30, 2023-03-10 15:30, 2024-04-10 15:29, 2024-05-22 23:20)
- Ouverture cash 16:30 serveur : 94.9 % des semaines conformes
  - Semaines a part : {'2022-07-11': '15:30', '2023-02-13': '15:30', '2023-10-30': '15:30', '2023-11-13': '15:30', '2023-12-11': '15:30', '2024-02-12': '15:30', '2024-04-29': '15:30', '2024-05-13': '15:30', '2024-08-12': '15:30', '2024-11-11': '15:30', '2025-01-13': '15:30', '2025-04-07': '15:00', '2025-07-14': '15:30', '2026-11-02': '15:30'}
- **Probleme : historique pas en vraie M1 avant 2021-09-01 (~478 barres/mois au lieu de ~28665) alors que TRAIN commence le 2021-06-01 : exclure cette partie**
- **Probleme : mois incomplets (plus de 50 coupures) : 2021-09 : a exclure aussi**
- Note : 14 semaines ou le saut de volume n'est pas a 16:30 (souvent une grosse annonce macro, a regarder si ca tombe sur un changement d'heure)

## US500.cash

- Mois sans vraie M1 au milieu de l'historique (barres) : {'2023-09': 479, '2023-10': 506}
- Pause quotidienne : 23:49 ; trous anormaux par periode : {'TRAIN': 468, 'LOCKED': 23, 'VALID': 22}
- Mois les plus troues : {'2023-11': 235, '2021-09': 190, '2022-11': 4, '2023-08': 4}
- Plus gros trous : 2023-04-07 16:14 (3411 min), 2026-04-03 16:14 (3411 min), 2022-11-25 19:59 (3186 min), 2025-07-04 19:59 (3186 min), 2026-06-19 19:59 (3186 min)
- Spread median 0.46 ; nul sur 2.0 % des barres ; extremes (>20x) : 0
- Mauvais ticks : 1 {'LOCKED': 1} (ex. 2026-11-06 15:57)
- Ouverture cash 16:30 serveur : 93.9 % des semaines conformes
  - Semaines a part : {'2022-07-11': '15:28', '2022-09-12': '15:30', '2022-11-28': '15:30', '2023-02-13': '15:29', '2023-03-13': '15:30', '2023-04-10': '15:29', '2023-04-24': '15:28', '2023-11-13': '15:28', '2023-12-11': '15:28', '2024-02-12': '15:26', '2024-04-29': '15:30', '2024-05-13': '15:27', '2024-06-17': '15:30', '2024-08-12': '15:28', '2024-11-11': '15:30', '2025-01-13': '15:29'}
- **Probleme : historique pas en vraie M1 avant 2021-09-01 (~478 barres/mois au lieu de ~28537) alors que TRAIN commence le 2021-06-01 : exclure cette partie**
- **Probleme : mois sans vraie M1 au milieu de l'historique : 2023-09, 2023-10 (periode TRAIN) : a exclure**
- **Probleme : mois incomplets (plus de 50 coupures) : 2023-11, 2021-09 : a exclure aussi**
- **Probleme : 88 coupures anormales en semaine sur 1310 jours**
- Note : 16 semaines ou le saut de volume n'est pas a 16:30 (souvent une grosse annonce macro, a regarder si ca tombe sur un changement d'heure)

## GER40.cash

- Mois sans vraie M1 au milieu de l'historique (barres) : {'2023-09': 477, '2023-10': 502}
- Pause quotidienne : 23:49 ; trous anormaux par periode : {'TRAIN': 273, 'VALID': 15, 'LOCKED': 8}
- Mois les plus troues : {'2023-11': 242, '2023-01': 5, '2022-09': 4, '2022-01': 3}
- Plus gros trous : 2023-01-02 22:59 (196 min), 2022-09-07 22:06 (179 min), 2022-09-20 22:06 (179 min), 2022-10-05 22:06 (179 min), 2022-06-01 22:07 (178 min)
- Spread median 1.39 ; nul sur 2.0 % des barres ; extremes (>20x) : 3
- Mauvais ticks : 2 {'LOCKED': 2} (ex. 2026-03-02 01:05, 2026-03-23 14:17)
- Ouverture cash 10:00 serveur : 84.6 % des semaines conformes
  - Semaines a part : {'2022-01-17': '09:00', '2022-01-24': '08:59', '2022-01-31': '08:59', '2022-02-07': '08:59', '2022-02-14': '08:59', '2022-02-21': '08:57', '2022-02-28': '08:59', '2022-03-07': '08:59', '2022-04-25': '09:00', '2022-05-09': '09:00', '2022-05-16': '09:00', '2022-05-23': '09:00', '2022-06-20': '09:00', '2022-06-27': '09:00', '2022-07-04': '09:00', '2022-07-11': '09:00', '2022-07-18': '09:00', '2022-08-22': '08:59', '2022-09-19': '08:59', '2022-10-31': '10:58', '2022-12-19': '09:00', '2023-03-13': '10:59', '2023-03-20': '10:59', '2024-03-11': '10:58', '2024-03-18': '10:59', '2024-03-25': '10:59', '2024-10-28': '10:59', '2024-11-18': '09:00', '2025-03-10': '10:58', '2025-03-17': '10:59', '2025-03-24': '10:59', '2025-08-25': '08:58', '2025-10-27': '10:59', '2026-03-23': '10:59', '2026-09-14': '09:00', '2026-09-28': '08:59', '2026-10-26': '10:59', '2026-11-16': '09:00'}
- **Probleme : historique pas en vraie M1 avant 2022-01-01 (~480 barres/mois au lieu de ~28098) alors que TRAIN commence le 2021-06-01 : exclure cette partie**
- **Probleme : mois sans vraie M1 au milieu de l'historique : 2023-09, 2023-10 (periode TRAIN) : a exclure**
- **Probleme : mois incomplets (plus de 50 coupures) : 2023-11 : a exclure aussi**
- **Probleme : ouverture cash decalee sur 38 semaines : fenetres horaires fixes a revoir**

## US30.cash

- Mois sans vraie M1 au milieu de l'historique (barres) : {'2023-09': 479, '2023-10': 506}
- Pause quotidienne : 23:49 ; trous anormaux par periode : {'TRAIN': 276, 'VALID': 15, 'LOCKED': 15, 'hors': 6}
- Mois les plus troues : {'2023-11': 249, '2022-09': 4, '2022-06': 3, '2025-11': 3}
- Plus gros trous : 2023-04-07 16:14 (3411 min), 2026-04-03 16:14 (3411 min), 2021-04-02 16:15 (3410 min), 2022-11-25 19:59 (3186 min), 2025-07-04 19:59 (3186 min)
- Spread median 1.78 ; nul sur 14.1 % des barres ; extremes (>20x) : 0
- Mauvais ticks : 7 {'TRAIN': 3, 'VALID': 2, 'LOCKED': 2} (ex. 2022-07-13 15:29, 2022-12-13 15:30, 2023-03-10 15:30, 2024-04-10 15:29, 2025-04-14 06:08)
- Ouverture cash 16:30 serveur : 99.3 % des semaines conformes
  - Semaines a part : {'2023-02-13': '15:30', '2024-02-12': '15:30'}
- **Probleme : mois sans vraie M1 au milieu de l'historique : 2023-09, 2023-10 (periode TRAIN) : a exclure**
- **Probleme : mois incomplets (plus de 50 coupures) : 2023-11 : a exclure aussi**
- **Probleme : spread nul sur 14.1% des barres : couts sous-estimes sur ces barres**
- Note : 2 semaines ou le saut de volume n'est pas a 16:30 (souvent une grosse annonce macro, a regarder si ca tombe sur un changement d'heure)

## XAUUSD

- Mois sans vraie M1 au milieu de l'historique (barres) : {'2023-09': 481, '2023-10': 506}
- Pause quotidienne : 23:49 ; trous anormaux par periode : {'TRAIN': 285, 'VALID': 13, 'hors': 12, 'LOCKED': 10}
- Mois les plus troues : {'2023-11': 251, '2021-06': 10, '2021-03': 8, '2022-09': 5}
- Plus gros trous : 2025-07-04 19:59 (3186 min), 2026-06-19 19:59 (3186 min), 2026-07-03 19:59 (3186 min), 2024-12-24 20:44 (1701 min), 2025-12-24 20:44 (1701 min)
- Spread median 0.16 ; nul sur 2.6 % des barres ; extremes (>20x) : 17
- Mauvais ticks : 12 {'LOCKED': 6, 'TRAIN': 3, 'VALID': 3} (ex. 2021-11-29 01:08, 2022-03-02 12:25, 2023-05-04 01:05, 2024-01-08 13:18, 2024-03-21 01:16)
- **Probleme : mois sans vraie M1 au milieu de l'historique : 2023-09, 2023-10 (periode TRAIN) : a exclure**
- **Probleme : mois incomplets (plus de 50 coupures) : 2023-11 : a exclure aussi**

## EURUSD

- Pause quotidienne : aucune ; trous anormaux par periode : {'TRAIN': 60, 'LOCKED': 10, 'VALID': 3}
- Mois les plus troues : {'2021-11': 8, '2022-07': 8, '2022-08': 7, '2022-06': 6}
- Plus gros trous : 2024-12-24 23:54 (1451 min), 2024-12-31 23:54 (1451 min), 2025-12-24 23:54 (1451 min), 2025-12-31 23:54 (1451 min), 2022-07-12 23:54 (179 min)
- Spread median 2e-05 ; nul sur 13.1 % des barres ; extremes (>20x) : 286981
- Mauvais ticks : 3 {'TRAIN': 2, 'VALID': 1} (ex. 2021-09-28 17:15, 2022-07-13 15:29, 2025-04-21 00:59)
- **Probleme : spread nul sur 13.1% des barres : couts sous-estimes sur ces barres**
