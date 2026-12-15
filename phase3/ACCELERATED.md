# Validation autonome accélérée — papier uniquement

Test `hype-autonomy-20261214`, volontairement distinct de V2. Aucun signal V2,
fichier figé, frais ou glissement n'est modifié. Aucun ordre ni clé Kraken privée.

Le workflow horaire existant à la minute 37 appelle `accelerated.py` après V2.
Le déclenchement externe existant reste intact; GitHub l'affiche comme
`workflow_dispatch`, pas `schedule`. Aucune exécution manuelle n'est nécessaire.

État canonique distinct : branche `paper-state`,
`runtime/accelerated-hype-20261214/etat.json`. Ce fichier contient aussi le journal
complet, exporté dans `journal.jsonl`. La base SQLite et les statistiques V2
ne sont jamais utilisées par ce portefeuille. Le manifeste SHA256 et le commit
atomique existants couvrent les deux portefeuilles, sous le verrou de concurrence
du workflow. État initial explicitement semé; absence ou corruption ne réinitialise
jamais le test.

Au prochain passage : prix de dernière transaction publique du Ticker HYPEUSD,
spécifications publiques AssetPairs, heure Kraken; réponses brutes archivées.
Le véritable `suivi.advance` reçoit un signal de test explicite et une observation
ponctuelle (O=H=L=C=prix observé), pas une fausse bougie historique. Les calculs
de quantité, minimums, frais 0,8 %, glissement 0,1 %, cash, valeur liquidative et
P&L sont ceux de V2. Ce protocole teste le flux, pas les signaux ni la rentabilité.
Le Ticker donne le dernier prix traité, pas une garantie de prix d'exécution réel.

Cycle : `ARMED → OPEN → DONE`. Achat au premier passage admissible, sortie au
premier autre run au moins 50 minutes plus tard, quel que soit le P&L. La priorité
stop du moteur peut qualifier la sortie `gap_stop`; elle reste une seule vente.
Un même run, une relance GitHub et un second déclenchement rapproché ne peuvent
pas effectuer la vente. La vente mémorise `enabled=false`, phase `DONE`, un seul
trade clos et aucune position. Les passages suivants sont inertes et ne collectent
plus de données pour ce test. V2 continue normalement.

Échec réseau : pas de transition, reprise au prochain passage. Échec de push :
le workflow échoue; seul le dernier état effectivement publié est autoritaire.
Pas de force-push. Les deux événements doivent être dans deux runs distincts,
réussis, avec leurs IDs, prix, frais, portefeuille et réponses publiques archivés.
La répétition horaire ne garantit pas une heure exacte en cas de panne fournisseur.

Coût ajouté nul : dépôt public, runner standard ubuntu-24.04 existant, sans
artefact/cache ni nouvelle infrastructure ou abonnement. Tests locaux :
`python3 -m unittest discover -s phase3 -p 'test_*.py'`.
