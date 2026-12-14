# État actuel — 14 décembre 2026, 11 h 38 Toronto

**Partiellement opérationnel : le déclenchement automatique reste non validé.** Réactivation API effectuée ; horaire actif à la minute 37 chaque heure UTC. Deux contrôles push réussis, trois bougies rattrapées, historique intégral conservé. Aucun schedule observé au dernier contrôle. [Diagnostic, corrections et preuves](phase3/diagnostic-20261214.md). La tâche locale reste en pause. Les sections ci-dessous relatent les contrôles antérieurs.

# CRYPTOS — HYPE/USD, suivi papier 4 h

Déployé le 13 décembre 2026. Variante 2 figée ; aucun ordre réel et aucune clé Kraken privée.

## État vérifié

Deux exécutions hébergées déclenchées par publication ont réussi :
- [Collecte et persistance](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49158597418)
- [Reprise depuis l’état distant](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49158716186)

Huit tests réussis sous Ubuntu. Base re-téléchargée, intégrité et sommes SHA-256 vérifiées après chaque succès. Quatre événements conservés sans doublon ; sept tentatives cumulées dont deux sur GitHub. Dernière collecte vérifiée : 2026-12-13 20:18:35 UTC. Capital fictif 34,7128208332 USD, aucune position, P&L nul.

Le premier essai avait échoué dans les tests avant collecte : connexions SQLite non explicitement fermées sous Linux. La fermeture est corrigée ; le moteur et les règles sont restés identiques.

## Contrôle du 14 décembre 2026

À 05:25:55 UTC (00:25:55 Toronto), aucune exécution `schedule` dans l'historique. Les échéances initiales du 14 décembre 00:17 et 04:17 UTC n'ont produit aucun run visible. Workflow actif sur main ; cause non établie. Le calendrier a été réenregistré à la minute 23 chaque heure ([modification](https://github.com/servicesatlasnexus/cryptos-paper/commit/44796d31c9bdbe80c8c5b70d1696451377bd3901)), sans changer le moteur ni ses paramètres. Aucun run schedule visible non plus lors du contrôle effectué après 05:23 UTC ; un retard reste possible. Autonomie du déclenchement NON CONFIRMÉE.

[Relance de contrôle, tentative 2](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49158716186/attempts/2) réussie le 14 décembre à 05:17:57 UTC. Cette relance humaine conserve l'événement push d'origine : elle ne prouve pas le fonctionnement du calendrier. Huit tests réussis ; deux nouvelles bougies traitées, dernière clôture 04:00 UTC. Branche paper-state re-téléchargée : intégrité et empreintes valides ; 726 bougies, six événements, huit tentatives ; toutes les anciennes lignes préservées. Les cinq signaux enregistrés ont été recalculés et sont identiques. Solde fictif 34,7128208332 USD, aucune position/transaction, P&L et drawdown nuls. Automatisation locale toujours PAUSED.

Gratuité confirmée pour la configuration observée : dépôt public, runner Ubuntu standard, aucun artifact Actions et aucun service payant ajouté. La facturation globale du compte n'a pas été inspectée. Le code utilise exclusivement les API publiques Kraken ; aucun ordre réel ni clé Kraken privée. Les exécutions hébergées ne dépendent pas du Mac. La ponctualité et la continuité du calendrier restent non démontrées.

## Planification

Horaire initial : 00:17, 04:17, 08:17, 12:17, 16:17, 20:17 UTC. Depuis le contrôle du 14 décembre : vérification horaire à la minute 23 UTC, pour réenregistrer le calendrier et permettre les rattrapages. Le moteur continue de traiter uniquement les nouvelles bougies clôturées de 4 h. **Aucun événement schedule observé à la livraison.** Les essais réussis sont des événements push, pas workflow_dispatch ni schedule. Le déclenchement temporaire push a été retiré ; seuls schedule et workflow_dispatch restent.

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
