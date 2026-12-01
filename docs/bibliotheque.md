# Bibliothèque de stratégies

Idées documentées (papiers, traders connus), avec leur statut dans FTMO_Quant. Tenue par l'agent `bibliothecaire`.
Les références sont à revérifier avant un test (auteur, année, résultat exact) : c'est l'étape 3 du bibliothécaire.

## Déjà testées (voir `journal.md`)

| Idée | Source | Statut |
|---|---|---|
| Cassure du range d'ouverture 5 min (ORB) | Zarattini & Aziz (2023) | Faible après glissement (PF ~1,05) |
| Momentum intraday « zone de bruit » | Zarattini, Aziz & Barbon (2024) | US100 seulement, affaibli depuis 2025 |
| Dernière demi-heure suit la première | Gao, Han, Li & Zhou (2018, JFE) | Rejetée (0 % de réglages positifs) |
| Achat des replis RSI(2) | Connors & Alvarez (2009) | Bon mais peu de trades |
| Journée étroite puis cassure (NR7) | Crabel (1990) | Rejetée sur LOCKED (PF 0,79) |
| Tendance / momentum de série temporelle | Moskowitz, Ooi & Pedersen (2012) | Rejetée sur LOCKED (PF 1,00) |
| Dérive de nuit (gains hors séance) | Cooper, Cliff & Gulen (2008) ; Kelly & Clark (2011) | Retenue (0,5 %), surtout un pari haussier ; swap à compter |
| Fair Value Gaps (ICT) | Pratique de traders (Inner Circle Trader), pas de papier | Retenue, **mais perd depuis avril 2026** (sceptique 25 nov.) |
| Gaps, plus haut/bas de la veille, repli VWAP | Pratique courante | Rejetées (exp06) |

## À tester (par ordre de priorité proposé)

| Idée | Source | Pourquoi c'est intéressant ici |
|---|---|---|
| **Réglage du risque selon la volatilité** (surcouche, pas un signal) | Moreira & Muir (2017, « Volatility-Managed Portfolios ») | Réduit la taille quand la volatilité monte : vise directement la règle de perte journalière FTMO. S'applique aux stratégies existantes sans nouveau signal à trouver. |
| **Coupe-circuit sur la courbe de résultats** (surcouche) | Pratique des gérants ; à documenter | Réduire ou couper le risque après N pertes / X R de baisse. À tester sur FVG : aurait-il limité la casse depuis avril 2026, sans détruire 2022-2025 ? |
| Effet de fin et début de mois sur indices | Lakonishok & Smidt (1988) ; McConnell & Xu (2008) | Peu corrélé à l'intraday ; peu de trades (≈ 12 fenêtres/an), donc plutôt en complément. |
| Dérive avant les annonces de la Fed (FOMC) | Lucca & Moench (2015, Journal of Finance) | Raison économique claire ; seulement 8 événements/an ; effet réputé plus faible depuis 2016. Calendrier des réunions à ajouter. |
| Veille de jours fériés US | Ariel (1990) | Très peu de trades ; complément éventuel. |
| Retour à la moyenne après forte baisse d'un jour (indices) | Littérature « short-term reversal » ; proche du RSI(2) | À ne tester que si plus de trades que le RSI(2). |

Règle : une idée n'entre dans « À tester » qu'avec une source et une raison d'exister. Une idée qui vient d'un graphique regardé sur la période de test n'entre pas.

## Corpus Connors teste (exp10, 30 nov. 2026, barres D1 2018-2026, 21 marches)

| Idee | Resultat |
|---|---|
| IBS < 0,2 (achat) | **Retenue** : CAC 40, Nasdaq, Dow Jones, petrole WTI -> bot `FTMO_Quant_Desk` |
| R3 (achat) | Avantage general, mais trop peu de trades par marche |
| RSI(2), RSI cumule, %b, Double 7s, 3 jours plus bas (achat) | Juste sous le seuil (56-58 % de combinaisons positives sur VALID) : a revoir avec plus de marches ou en complement |
| Toutes les versions VENTE | Rejetees (14-21 % positives) |
| Fin de mois | Rejetee (39 % / 43 %) |

## A explorer (pour le veilleur, un createur a la fois)

| Source | Pourquoi |
|---|---|
| ~~Linda Raschke & Larry Connors, « Street Smarts » (1995)~~ | **Fait le 30 nov.** pour le D1 : Turtle Soup Plus One (exp11, rejete), 80-20 (exp12, non retenu), Momentum Pinball (besoin H1). Non lus : Holy Grail, Anti |
| Zarattini, Aziz et al. (SSRN, 2023-2025) : autres papiers intraday | Deja 2 de leurs idees testees (ORB, zone de bruit) ; voir les suivants |
| Quantpedia (fiches gratuites) : effets sur indices et matieres premieres | Strategies documentees avec references academiques |
| Toby Crabel, « Day Trading with Short Term Price Patterns » | NR4 / NR7, cassures d'ouverture (NR7 deja rejete sur LOCKED) |
| Kevin Davey (livres, strategies d'exemple publiees) | Strategies completes avec regles et tests de robustesse |

## Veille 30 nov. 2026 - Raschke & Connors, « Street Smarts » (1995) : Turtle Soup

Sources lues (le livre lui-meme n'a pas ete lu ; regles recoupees sur 3 articles) :
- J. P. Lee, « Breakout After Failure », TradingMarkets, 25 juil. 2006 : https://tradingmarkets.com/recent/breakout_after_failure-654653 (version la plus mecanique de Plus One)
- P. Pezzutti, « Short-Term Patterns: Turtle Soup », Traders.com, mai 2005 : https://technical.traders.com/tradersonline/display.asp?art=2414
- A. Puzanov, « The Turtle Soup trading system and its Turtle Soup Plus One modification », MQL5, 5 dec. 2016 : https://www.mql5.com/ko/articles/2717

| Idee | Regles resumees | Pourquoi ca marcherait | Unite | Automatisable ? |
|---|---|---|---|---|
| **Turtle Soup** (achat ; vente = miroir au plus haut 20 j) | Le jour fait un nouveau plus bas 20 j ; l'ancien plus bas 20 j date d'au moins 3 jours (4 selon Pezzutti). Ordre stop d'achat 5-10 points au-dessus de l'ancien plus bas, le jour meme. Stop 1 point sous le plus bas du jour. Sortie : stop suiveur des que gagnant (non chiffre). | Fausse cassure : les ordres stop des suiveurs de tendance (Turtles) sont declenches puis le prix revient ; piege de liquidite. | D1 (toutes unites selon les auteurs) | Entree intraday par ordre stop : **non automatisable telle quelle dans le moteur D1** (entree a la cloture). Sortie discretionnaire. |
| **Turtle Soup Plus One** (achat ; vente = miroir) | Jour 1 : nouveau plus bas 20 j, ancien plus bas 20 j vieux d'au moins 3 seances, **cloture au plus bas ou sous l'ancien plus bas 20 j**. Jour 2 : stop d'achat a l'ancien plus bas 20 j, annule si pas execute jour 2. Stop sous le plus bas des jours 1-2. Sortie : moitie en 2 a 6 barres, stop suiveur sur le reste (au choix du trader). | Meme raison, avec confirmation par la cloture : on n'achete que si le prix revient au-dessus du niveau casse. | D1 | **Version cloture testable** : achat a la cloture du jour 2 si cette cloture repasse au-dessus de l'ancien plus bas. Sortie a regle fixe a choisir (ecart avec l'original a declarer). |

**Resultat exp11 (30 nov.) : Turtle Soup Plus One version cloture REJETE** (trop peu de trades par marche ; regroupe : PF 0,89).

Note du veilleur : les auteurs eux-memes disent que la sortie et la gestion sont laissees au trader (« not a mechanical system », Pezzutti). Ce qui est teste est donc une adaptation mecanique, pas la methode d'origine.

## Veille 30 nov. 2026 (2e cycle) - Street Smarts suite : 80-20 et Momentum Pinball

Sources : A. Puzanov, « 80-20 trading strategy », MQL5, 22 dec. 2016 : https://www.mql5.com/en/articles/2785 ; A. Puzanov, « Momentum Pinball trading strategy », MQL5, 8 janv. 2018 : https://www.mql5.com/en/articles/2825 (regles attribuees a Raschke & Connors, « Street Smarts », 1995 ; livre non lu directement).

| Idee | Regles resumees | Pourquoi ca marcherait | Unite | Automatisable ? |
|---|---|---|---|---|
| **80-20** (achat ; vente = miroir) | Veille : ouverture dans les 20 % hauts du range, cloture dans les 20 % bas, range plus grand que la moyenne (periode non donnee ; 20 j dans le code de l'article). Aujourd'hui : le plus bas casse celui de la veille d'au moins 5 ticks, puis ordre stop d'achat au plus bas de la veille. Stop au plus bas du jour. Sortie : stop suiveur (non chiffre). | Grosse journee de vente qui finit au plus bas : la suite de baisse le lendemain matin echoue souvent (vendeurs epuises) ; on achete le retour dans le range. | Setup D1, execution intraday (M15 dans le livre) | Ordre stop intraday : **non automatisable tel quel en D1**. Version cloture testable : achat a la cloture du jour 2 si son plus bas a casse le plus bas de la veille et que la cloture est revenue au-dessus. |
| **Momentum Pinball** (achat ; vente = miroir) | LBR/RSI = RSI(3) de la variation sur 2 jours ; veille < 30 -> stop d'achat au-dessus du plus haut de la 1re barre H1 du jour, stop au plus bas de cette barre ; garder jusqu'au lendemain si gagnant, sortie le 2e jour (regle de sortie floue, plusieurs variantes). | Exces de court terme + premiere heure qui confirme le rebond. | D1 + H1 | Besoin de H1 : **non testable dans le moteur D1**. A garder pour un moteur intraday. |
