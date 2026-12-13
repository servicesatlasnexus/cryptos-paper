# CRYPTOS — HYPE/USD, suivi papier 4 h

Déployé le 13 décembre 2026. Variante 2 figée ; aucun ordre réel et aucune clé Kraken privée.

## État vérifié

Deux exécutions hébergées déclenchées par publication ont réussi :
- [Collecte et persistance](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49158597418)
- [Reprise depuis l’état distant](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49158716186)

Huit tests réussis sous Ubuntu. Base re-téléchargée, intégrité et sommes SHA-256 vérifiées après chaque succès. Quatre événements conservés sans doublon ; sept tentatives cumulées dont deux sur GitHub. Dernière collecte vérifiée : 2026-12-13 20:18:35 UTC. Capital fictif 34,7128208332 USD, aucune position, P&L nul.

Le premier essai avait échoué dans les tests avant collecte : connexions SQLite non explicitement fermées sous Linux. La fermeture est corrigée ; le moteur et les règles sont restés identiques.

## Planification

Horaire actif : 00:17, 04:17, 08:17, 12:17, 16:17, 20:17 UTC. Prochaine échéance nominale à la livraison : 14 décembre 00:17 UTC (13 décembre 19:17 Toronto). **Aucun événement schedule observé à la livraison.** Les essais réussis sont des événements push, pas workflow_dispatch ni schedule. Le déclenchement temporaire push a été retiré ; seuls schedule et workflow_dispatch restent.

La tâche locale `cryptos-hype-papier-4-h` est PAUSED, statut relu. Le suivi officiel est désormais la branche [paper-state](https://github.com/servicesatlasnexus/cryptos-paper/tree/paper-state). Ne pas reprendre le portefeuille local en parallèle.

## État et sécurité

SQLite est la source de vérité. Transactions, verrou, clés uniques par bougie, contrôle des données, absence d’état = arrêt. Branche séparée, sauvegarde versionnée et push sans force ; refus des conflits. Les checksums détectent les corruptions accidentelles, pas un administrateur malveillant.

Les commits de paper-state conservent base, journaux et réponses publiques Kraken. Les logs Actions ne sont pas le stockage durable. Un runner interrompu avant push laisse l’état précédent ; après push, la reprise retrouve le nouvel état. Le journal ne prétend jamais à une exécution réelle du marché.

Le GITHUB_TOKEN temporaire n’est utilisé que pour écrire dans ce dépôt. Aucun PAT, clé Kraken, cache, artifact, LFS ou service payant ajouté. Le workflow refuse un dépôt privé et utilise un runner Ubuntu standard. [Conditions de gratuité GitHub](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

## Limites

Les horaires GitHub peuvent être retardés ou omis ; une inactivité de 60 jours dans un dépôt public peut désactiver la planification. Pas de surveillance externe d’une tâche absente. La disponibilité future n’est pas garantie. [Documentation des horaires](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

Test prospectif d’une application, sans trading réel ; respecter les [conditions Actions](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions). Le dépôt public expose code et journaux fictifs. La taille de l’historique Git doit être surveillée ; conserver une sauvegarde indépendante. Une longue interruption dépassant les ~720 bougies disponibles dans l’API provoque un arrêt sur trou.

Tests : `python3 -m unittest discover -s phase3 -p 'test_*.py'`.

Reste à vérifier : un vrai événement schedule terminé avec succès et son commit dans paper-state.
