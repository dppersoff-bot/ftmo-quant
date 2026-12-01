# Lancer le bot FTMO_Quant Desk (30 nov. 2026)

## Ce qui tourne

| Couche | Ou | Quand | Quoi |
|---|---|---|---|
| **Bot** `FTMO_Quant_Desk` | VPS MetaQuotes (ou ton PC) | 24 h/24, PC eteint | Trade IBS sur CAC 40, Nasdaq, Dow Jones, petrole WTI. Garde-fous FTMO. Notifications push. |
| **Desk** `desk\run.py` | Ton PC | Tous les jours a 20:05 si le PC est allume (sinon des qu'il se rallume) | Met a jour les donnees, suit le compte, reteste toutes les strategies, joue le sceptique, propose un meilleur reglage. Rapport dans `desk\reports\`, message Telegram. |
| **Agents IA** (`agents\`) | Claude | Chaque dimanche soir + quand tu dis « lance le desk » | Veille web, nouvelles strategies, code Python + MQL5, verdict du sceptique, point pour toi. |

## 1. Le bot sur ton compte FTMO (10 minutes)

1. Ouvre MT5 et connecte-toi a ton **vrai compte de challenge** (Fichier > Connexion au compte).
2. **Retire l'ancien bot** des graphiques (clic droit > Expert Advisors > Supprimer), pour qu'un seul bot trade.
3. Affiche ces 4 symboles dans l'Observation du marche : `FRA40.cash`, `US100.cash`, `US30.cash`, `USOIL.cash`.
4. Ouvre UN graphique (n'importe lequel, ex. `US100.cash` M15) et glisse `FTMO_Quant_Desk` dessus.
5. Onglet Parametres > **Charger** > `FTMO_Quant_Desk_EQUILIBRE.set` (dossier Presets). Coche « Autoriser le trading algorithmique ». OK.
6. Active le bouton **Algo Trading** de la barre d'outils. En haut a gauche du graphique s'affiche l'etat du bot.
7. Notifications sur ton telephone : installe l'appli MetaTrader 5, copie ton **MetaQuotes ID** (Parametres > Messages), colle-le dans MT5 PC : Outils > Options > Notifications, coche « Activer les notifications push ».

Le bot decide chaque soir a 22:50 heure serveur (21:50 a Paris) et envoie un bilan a 23:00 serveur.

## 2. Le faire tourner PC eteint : VPS MetaQuotes (15 $/mois, 10 $/mois a l'annee, 24 h d'essai gratuit)

1. Dans MT5 : panneau Navigateur > clic droit sur ton compte > **Enregistrer un serveur virtuel**.
2. Choisis le serveur au plus petit ping, l'offre 1 mois pour commencer.
3. A la fin, choisis **Migrer les experts et les indicateurs**. Le bot et ses reglages partent sur le VPS.
4. Sur ton PC, **desactive Algo Trading** (sinon le bot tourne deux fois). Tu peux eteindre le PC.
5. A chaque changement de reglage : refais la migration (clic droit sur le VPS > Synchroniser).

Le bot est en MQL5 pur (sans DLL), compatible VPS. Les notifications push partent du VPS ; Telegram peut ne pas marcher depuis le VPS, d'ou les push.

## 3. Reglages

| Fichier | Risque | Positions max | Backtest 2024-2026 (phase 1) |
|---|---|---|---|
| `FTMO_Quant_Desk_EQUILIBRE.set` (**recommande**) | 2 % | 2 | 79 % reussis, 12 % echoues, mediane ~200 jours |
| `FTMO_Quant_Desk_RAPIDE.set` | 3 % | 2 | 52 % reussis, 48 % echoues, mediane ~100 jours |
| `FTMO_Quant_Desk_PHASE2.set` | 2 %, objectif 5 % | 2 | 89 % reussis, mediane ~80 jours |

Apres la phase 1, FTMO te donne un **nouveau compte** (verification) : recommence l'etape 1 dessus avec `PHASE2.set`.

## 4. Telegram pour le desk (optionnel, 3 minutes)

1. Sur Telegram, ecris a **@BotFather** : `/newbot`, donne un nom, copie le **token**.
2. Ecris un message a ton nouveau bot, puis ouvre `https://api.telegram.org/bot<TOKEN>/getUpdates` : le nombre apres `"chat":{"id":` est ton **chat ID**.
3. Mets les deux dans `desk\settings.json` (`telegram_token`, `telegram_chat`). Tu peux aussi les mettre dans le bot (InpTG_On, InpTG_Token, InpTG_Chat) et ajouter `https://api.telegram.org` dans Outils > Options > Expert Advisors.

## 5. Commandes

```
python desk\run.py cycle     # un cycle complet du desk
python desk\run.py status    # juste l'etat du challenge (MT5 doit etre ouvert)
```
Dans Claude : « lance le desk » = l'agent chef fait un cycle complet avec veille et nouvelles strategies.

## Ce qu'il faut savoir

- Aucun bot ne garantit le passage. Le portefeuille IBS a un vrai avantage sur 2018-2026 (PF ~1,5, frais et swaps compris), mais ses gains sont reguliers et petits : la phase 1 prend des mois, pas des jours.
- Le vrai risque : plusieurs indices qui chutent ensemble. Le bot coupe tout a -4 % sur la journee et s'arrete a -8 % au total.
- Le desk ne lance jamais MT5 et n'envoie jamais d'ordre ; il ne change jamais le bot tout seul : il ecrit une proposition dans `mql5\proposals\`, tu decides.
