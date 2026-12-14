# Diagnostic du déclenchement automatique — 14 décembre 2026

## État après intervention

À 16:38:19 UTC (11:38:19 Toronto), aucune exécution schedule visible après l’échéance de 16:37 UTC. Un retard reste possible. État : PARTIELLEMENT OPÉRATIONNEL ; déclenchement automatique NON RÉSOLU / NON VALIDÉ. Correction appliquée, validation schedule en attente. Le moteur fonctionne mais la création des événements programmés n'est pas encore prouvée. Aucun changement de stratégie ni réactivation locale.

## Diagnostic

L'API GitHub retournait exactement trois runs, tous push ; la dernière réussite de cette nuit était une deuxième tentative du même run push, pas un nouveau déclenchement. À 16:27 UTC, plusieurs échéances horaires étaient déjà passées sans run visible.

`main` est la branche par défaut ; `paper.yml` s'y trouve, est actif, et le dépôt est public, récent et non archivé. `23 * * * *` est un cron POSIX valide : minute 23 chaque heure UTC, soit aussi minute 23 à Toronto. `17 */4 * * *` était également valide. Pas de désactivation après 60 jours sur ce dépôt créé la veille. Le passage à l'horaire horaire cette nuit n'a pas produit de preuve schedule. La condition du job n'explique pas une absence totale de run : un refus de condition devrait laisser un job skipped visible.

L'incident Webhooks du 13 décembre coïncide avec le déploiement, mais aucun élément n'établit qu'il a cassé l'enregistrement du calendrier. GitHub Status n'indiquait aucun incident le 14 décembre. Les retards/pertes de schedule et l'état du compte actor sont des hypothèses documentées, non des causes prouvées dans ce dépôt. La cause interne exacte reste indéterminée.

Le connecteur ne permet pas la lecture administrative de `/actions/permissions` ; cette limite d'outil n'est pas un refus de GitHub. La session navigateur administrative n'a pas permis une lecture exploitable des réglages. Les exécutions réelles prouvent néanmoins l'autorisation des runners et de checkout, le droit Contents:write, le push dans paper-state et, pendant la maintenance, Actions:write. Aucun élargissement permanent des droits du dépôt.

## Corrections

- [2673897](https://github.com/servicesatlasnexus/cryptos-paper/commit/2673897f359fb80e502a176a427e80c2cb724c5b) : réenregistrement par l'API Contents, horaire `37 * * * *` ; trace durable de RUN_EVENT, RUN_ID, RUN_ATTEMPT, CODE_SHA, CRON_EXPRESSION et du commit d'état parent. Le changement de minute conserve la fréquence horaire et rend une échéance observable pendant l'investigation ; il ne prouve pas que la minute 23 était défectueuse.
- [1c8a9a7](https://github.com/servicesatlasnexus/cryptos-paper/commit/1c8a9a7d0fbdc2df1ffe2fb5d22aef38d6af631f) : maintenance ponctuelle via API GitHub. Réponses 204 à disable et enable, passage active → disabled_manually → active vérifié à 16:31:23 UTC.
- [44e6841](https://github.com/servicesatlasnexus/cryptos-paper/commit/44e6841dada520c512733fb85f1b865ada44ba7d) : retrait du déclencheur push et du droit Actions:write temporaires ; seuls schedule et workflow_dispatch restent.

La réinitialisation est une tentative de réparation de l'activation du service, pas la démonstration d'une cause ni d'une résolution.

## Tests et persistance

Deux runs push de contrôle ont réussi : [49335580460](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49335580460) et [49335784357](https://github.com/servicesatlasnexus/cryptos-paper/actions/runs/49335784357). Huit tests réussis sous Ubuntu. Première collecte : trois bougies rattrapées jusqu'à la clôture 16:00 UTC ; seconde : zéro nouvelle bougie, zéro doublon.

Base re-téléchargée : intégrité SQLite et checksums valides. Avant/après : 726/729 bougies, 6/9 événements, 8/10 tentatives. Toutes les anciennes lignes bars/events/runs sont inchangées. Les huit signaux enregistrés ont été recalculés à l'identique ; toutes les bougies admissibles sont présentes. Moteur et fichiers frozen identiques au déploiement initial. Dernier commit d'état vérifié : eff959d3c3c825a150f7b198b74950d7e3a3fc58.

Capital fictif 34,7128208332 USD, aucune position, aucune transaction, P&L nul. L'automatisation locale reste PAUSED.

## Gratuité et alternative

Le dépôt public utilise uniquement un runner standard Ubuntu, sans cache, artifact, LFS, abonnement ou autre infrastructure. GitHub indique ces runners gratuits. Fréquence horaire : 24 lancements/jour, au plus 744/mois de 31 jours ; pas de nouvelle charge payante configurée. Cela ne constitue pas un audit de la facturation globale du compte.

Alternative recherchée : cron-job.org offre gratuitement les requêtes HTTP planifiées, méthodes POST et en-têtes personnalisés. Il pourrait appeler workflow_dispatch dans le même dépôt, sans Mac. Cela produirait un événement workflow_dispatch, pas schedule ; la preuve automatique viendrait alors du journal du planificateur externe et du run correspondant. Il faudrait un compte autorisé et une authentification GitHub limitée à Actions:write sur ce seul dépôt. Ces accès ne sont pas disponibles ; aucun compte, credential ou service externe n'a été créé, et aucun secret n'a été publié. Cette alternative est documentée mais non déployée, sans prétendre à une garantie de ponctualité.

## Sources

- https://docs.github.com/en/actions/how-tos/troubleshoot-workflows
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/rest/actions/workflows
- https://docs.github.com/en/billing/concepts/product-billing/github-actions
- https://www.githubstatus.com/
- https://cron-job.org/en/
- https://cron-job.org/en/faq/

## Suite unique

Observer une véritable exécution schedule du workflow actuel et relire son commit paper-state. Aucune manipulation utilisateur n’est nécessaire pour laisser courir le calendrier actif. Aucun suivi en arrière-plan hors de cette conversation n’a été créé. Si les prochaines échéances restent absentes, le blocage devra être traité auprès de GitHub ou par le planificateur externe documenté, avec les accès nécessaires.
