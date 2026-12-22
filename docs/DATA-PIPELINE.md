# Pipeline de données 3.5

## Fichiers locaux et commandes

- `data/annotations/annotations.jsonl` : nouveau pool exporté par l’annotateur rapide (format clics en cours de raccordement); `data/annotations.jsonl` reste l’ancien format.
- `data/gold/or.jsonl` : jeu d’or isolé, 200 exemples visés, jamais réglage/entraînement.
- `data/reannotations.jsonl` : mesures intra-annotateur, exclues par défaut.
- `make data` produit `data/splits/train.jsonl`, `validation.jsonl` et `report.json` avec graine `20261217`. Données et partitions privées sont ignorées par Git.
- Générer un jeu synthétique rare : `python tools/donnees/generate_synthetic.py --output /tmp/cases-synthetiques.jsonl`; chaque ligne est `synthetic=true`, `source.kind=synthetic`, licence `original`. L’export ne l’injecte pas automatiquement dans le pool.

Le pipeline refuse le jeu d’or comme entrée, refuse toute fuite exacte après normalisation casse/espaces (SHA-256), ignore les doublons de développement, fixe les partitions par graine et garde ensemble les exemples qui partagent un `source_id` (par ex. une vidéo). Le rapport compte les classes de raison et modes de contexte par partition. Le jeu gold peut aussi contenir un `split=gold`; son `source.kind` doit être `gold`. Le compteur gold et ses hashes apparaissent dans le rapport de split mais aucun exemple gold ne s’y trouve.

## Export clics et diagnostic

`make data` lit `data/annotations/annotations.jsonl`, généré par les deux boutons explicites de validation. L’export contient les placements par candidat et des champs compatibles avec la validation du pipeline; les licences non renseignées restent rejetées par `read_jsonl` jusqu’à confirmation sous Outils. Les fichiers `gold-pass-1.jsonl` et `gold-pass-2.jsonl` demeurent dans un scope distinct. Le script `make diagnostic` fournit les volumes, classes de décisions, raisons, contextes, licences et priorités, sans mesure qualité.

Le notebook Lite demeure en attente de son raccordement final au format clics et au seuil cible de 300 textes. Aucun corpus réel n’est actuellement disponible.

## État actuel

Aucune annotation utilisateur n’est encore disponible à ce moment. L’annotateur rapide conserve la licence « à documenter » tant qu’elle n’est pas confirmée dans Outils; avant `make data`, l’opérateur doit renseigner la provenance/licence de chaque source. Le pipeline refuse les marqueurs de licence inconnue. Le dernier `make data` produit 0 train, 0 validation, 0 gold. Ne pas interpréter ce pipeline vide comme un dataset ou résultat d’évaluation. Le schéma d’annotation est `data/schemas/annotation-v1.schema.json`, schéma gold séparé `gold-v1.schema.json`, fiche de données `data/DATA_CARD.md`.
