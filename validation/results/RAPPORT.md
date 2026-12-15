# Validation isolée du cycle HYPE/USD

Données entièrement synthétiques, janvier 2026 UTC. Aucun portefeuille de production utilisé. Aucun appel réseau. Aucun signal substitué : les bougies ascendantes satisfont naturellement V2. Les seuls remplacements sont les réponses API publiques et l’horloge. `suivi.main`, `closed`, `process`, `advance`, SQLite et les exports réels sont exécutés dans des processus distincts.

## Règles vérifiées

V2 : cassure des 30 clôtures, MA20 > MA60, cours > MA120, pente MA60 positive, efficacité > 0,25, volume ≥ 0,8 × moyenne20. ATR14, trailing 3,5 ATR, stop borné 3–15 %, durée maximale 90 bougies, sortie sous MA60 et priorité au gap sous stop. Frais 0,8 % par côté, glissement 0,1 % par côté ; quantité arrondie vers le bas selon la paire et minima contrôlés. Aucun de ces paramètres n’est modifié.

## Bilan fictif en USD

| Scénario | Résultat | Initial | Final | Brut hors coûts | Frais | Glissement | Net | Rendement |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | PASS | 34.71282083 | 29.88280891 | -4.24896608 | 0.51648897 | 0.06455687 | -4.83001192 | -13.9142 % |
| B | PASS | 34.71282083 | 38.75936135 | 4.70812855 | 0.58807407 | 0.07351397 | 4.04654051 | 11.6572 % |
| C | PASS | 34.71282083 | 38.75936135 | 4.70812855 | 0.58807407 | 0.07351397 | 4.04654051 | 11.6572 % |
| D | PASS | 34.71282083 | 29.88280891 | -4.24896608 | 0.51648897 | 0.06455687 | -4.83001192 | -13.9142 % |
| E | PASS | 34.71282083 | 38.75936135 | 4.70812855 | 0.58807407 | 0.07351397 | 4.04654051 | 11.6572 % |

Chaque scénario est un portefeuille indépendant. C/E réutilisent le scénario gagnant ; D réutilise le perdant. Ne pas additionner leurs bénéfices. Le brut et le glissement sont décomposés à quantité réellement exécutée constante. Le glissement comprend achat et vente ; les frais sont appliqués aux prix après glissement.

## Preuves techniques

- A/B : un achat et une vente, position conservée sur plusieurs bougies, stop réel, frais et quantité vérifiés indépendamment ; exports relus depuis SQLite.
- C : arrêt brutal du processus après achat validé, reprise sans perte de position ; second arrêt au milieu de la transaction suivante et rollback vérifié.
- D : trois répétitions après achat et trois après vente ; état financier et événements strictement identiques, seules les tentatives de collecte s’ajoutent.
- E : rattrapage de cinq bougies en une exécution ; même état et mêmes opérations que cinq traitements séquentiels. Seuls recorded_at et late_replay diffèrent normalement.

## Chronologie A — TEST UNIQUEMENT

Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).

| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-01-26T08:00:00+00:00 | 50.3000 | BUY | 50.250200 | 0.68531711 | 34.71282042 | 0.27549857 | 0.03440292 | 0.00000042 | 34.16148335 | 34.16148377 | 0.00000000 | -0.55133707 | 48.2 |
| 2026-01-26T12:00:00+00:00 | 50.5000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 34.29731430 | 34.29731471 | 0.00000000 | -0.41550612 | 48.4 |
| 2026-01-26T16:00:00+00:00 | 50.7000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 34.43314524 | 34.43314566 | 0.00000000 | -0.27967517 | 48.6 |
| 2026-01-26T20:00:00+00:00 | 44.0000 | SELL/gap_stop | 43.956000 | 0.68531711 | 34.71282042 | 0.24099039 | 0.03015395 | 29.88280891 | 0.00000000 | 29.88280891 | -4.83001192 | 0.00000000 | — |
## Chronologie B — TEST UNIQUEMENT

Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).

| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-01-26T08:00:00+00:00 | 50.3000 | BUY | 50.250200 | 0.68531711 | 34.71282042 | 0.27549857 | 0.03440292 | 0.00000042 | 34.16148335 | 34.16148377 | 0.00000000 | -0.55133707 | 48.2 |
| 2026-01-26T12:00:00+00:00 | 54.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 36.67435588 | 36.67435630 | 0.00000000 | 1.96153547 | 51.02 |
| 2026-01-26T16:00:00+00:00 | 58.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 39.39097484 | 39.39097525 | 0.00000000 | 4.67815442 | 54.050000000000004 |
| 2026-01-26T20:00:00+00:00 | 62.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 42.10759379 | 42.10759421 | 0.00000000 | 7.39477337 | 57.07 |
| 2026-01-27T00:00:00+00:00 | 55.0000 | SELL/stop | 57.012930 | 0.68531711 | 34.71282042 | 0.31257549 | 0.03911105 | 38.75936135 | 0.00000000 | 38.75936135 | 4.04654051 | 0.00000000 | — |
## Chronologie C — TEST UNIQUEMENT

Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).

| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-01-26T08:00:00+00:00 | 50.3000 | BUY | 50.250200 | 0.68531711 | 34.71282042 | 0.27549857 | 0.03440292 | 0.00000042 | 34.16148335 | 34.16148377 | 0.00000000 | -0.55133707 | 48.2 |
| 2026-01-26T12:00:00+00:00 | 54.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 36.67435588 | 36.67435630 | 0.00000000 | 1.96153547 | 51.02 |
| 2026-01-26T16:00:00+00:00 | 58.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 39.39097484 | 39.39097525 | 0.00000000 | 4.67815442 | 54.050000000000004 |
| 2026-01-26T20:00:00+00:00 | 62.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 42.10759379 | 42.10759421 | 0.00000000 | 7.39477337 | 57.07 |
| 2026-01-27T00:00:00+00:00 | 55.0000 | SELL/stop | 57.012930 | 0.68531711 | 34.71282042 | 0.31257549 | 0.03911105 | 38.75936135 | 0.00000000 | 38.75936135 | 4.04654051 | 0.00000000 | — |
## Chronologie D — TEST UNIQUEMENT

Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).

| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-01-26T08:00:00+00:00 | 50.3000 | BUY | 50.250200 | 0.68531711 | 34.71282042 | 0.27549857 | 0.03440292 | 0.00000042 | 34.16148335 | 34.16148377 | 0.00000000 | -0.55133707 | 48.2 |
| 2026-01-26T12:00:00+00:00 | 50.5000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 34.29731430 | 34.29731471 | 0.00000000 | -0.41550612 | 48.4 |
| 2026-01-26T16:00:00+00:00 | 50.7000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 34.43314524 | 34.43314566 | 0.00000000 | -0.27967517 | 48.6 |
| 2026-01-26T20:00:00+00:00 | 44.0000 | SELL/gap_stop | 43.956000 | 0.68531711 | 34.71282042 | 0.24099039 | 0.03015395 | 29.88280891 | 0.00000000 | 29.88280891 | -4.83001192 | 0.00000000 | — |
## Chronologie E — TEST UNIQUEMENT

Valeur de position nette de frais/glissement de liquidation hypothétiques ; latent = valeur nette de position moins coût d’achat. Prix = clôture ; prix exécuté indiqué séparément. L’heure est celle de la clôture comptabilisée ; achat au début de la bougie, heure précise dans results.json. Montant engagé = coût historique de la position, frais d’achat inclus (ou coût de celle clôturée).

| Clôture UTC | Prix | Événement | Prix exécuté | HYPE | Engagé USD | Frais exécutés | Glissement exécuté USD | Cash | Position nette | Total | Réalisé cumulé | Latent | Stop après |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-01-26T08:00:00+00:00 | 50.3000 | BUY | 50.250200 | 0.68531711 | 34.71282042 | 0.27549857 | 0.03440292 | 0.00000042 | 34.16148335 | 34.16148377 | 0.00000000 | -0.55133707 | 48.2 |
| 2026-01-26T12:00:00+00:00 | 54.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 36.67435588 | 36.67435630 | 0.00000000 | 1.96153547 | 51.02 |
| 2026-01-26T16:00:00+00:00 | 58.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 39.39097484 | 39.39097525 | 0.00000000 | 4.67815442 | 54.050000000000004 |
| 2026-01-26T20:00:00+00:00 | 62.0000 | NON_EXECUTION/position_held | 0.000000 | 0.68531711 | 34.71282042 | 0.00000000 | 0.00000000 | 0.00000042 | 42.10759379 | 42.10759421 | 0.00000000 | 7.39477337 | 57.07 |
| 2026-01-27T00:00:00+00:00 | 55.0000 | SELL/stop | 57.012930 | 0.68531711 | 34.71282042 | 0.31257549 | 0.03911105 | 38.75936135 | 0.00000000 | 38.75936135 | 4.04654051 | 0.00000000 | — |

## Portée et limites

Aucun défaut du moteur révélé par ces scénarios ; aucune correction de production nécessaire. Ce contrôle ne couvre pas tous les risques réseau/disque, les durées extrêmes, ni chaque chemin de sortie. Les tests existants complètent la causalité, les minima et les erreurs de données. Les stops sont simulés sur OHLC, pas sur carnet réel. Les résultats synthétiques prouvent un fonctionnement technique, pas la rentabilité de V2.

Reproduction : `python3 validation/test_cycle.py --report /tmp/cryptos-cycle-results` puis `python3 -m unittest discover -s phase3 -p "test_*.py"`. Les bases sont temporaires et supprimées après tests ; results.json conserve les états avant/après et les opérations, fixtures.json les données complètes, engine_hashes.json les empreintes.

## Intégrité et fonctionnement du suivi existant

Référence main avant/après : `6e4c0763f072016ee88fec61fe6f2a3d7ef9ffe5`. Référence paper-state avant/après : `572b378d1eaa00df85e7ba197f4fd033fc12d013`. Base de production identique octet par octet (SHA-256 `37501e3bad41824f10c98a5f332f0a43554d8c1e4138b8d1178528e819123aaf`), intégrité et manifeste vérifiés. Aucun événement artificiel ajouté. Le workflow et les paramètres cron-job.org n'ont pas été modifiés. Tests exécutés sans réseau ni credentials ; seuls les fichiers validation sont destinés à la branche dédiée.

Trois exécutions horaires workflow_dispatch réussies observées les 14 décembre à 19:37, 20:37 et 21:37 Toronto, cohérentes avec le déclenchement externe annoncé. [Dernière exécution et persistance réussies](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49448237091). La provenance correspondante est présente dans paper-state. Le panneau cron-job.org n'a pas été inspecté directement : ces preuves attestent les exécutions reçues par GitHub, pas leur disponibilité future.

Les courbes des scénarios A/B et leur P&L sont aussi identiques au simulateur original figé, bougie par bougie. Cinq nouveaux tests d'intégration et huit tests existants : PASS. Aucun défaut de production détecté dans ce périmètre, aucune modification du moteur.

**Décision : techniquement prêt à poursuivre le forward test papier avec le déclenchement externe existant**, sous surveillance des dates de succès, des erreurs réseau et de la taille de l'historique. Cela ne valide ni la rentabilité, ni l'exécution réelle, ni une disponibilité sans interruption. Le calendrier GitHub natif n'est pas démontré par des événements workflow_dispatch.
