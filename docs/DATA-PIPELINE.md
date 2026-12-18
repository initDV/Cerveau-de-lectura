# Pipeline de données 3.5

## Fichiers locaux et commandes

- `data/annotations/annotations.jsonl` : nouveau pool exporté par l’annotateur rapide (format clics en cours de raccordement); `data/annotations.jsonl` reste l’ancien format.
- `data/gold/or.jsonl` : jeu d’or isolé, 200 exemples visés, jamais réglage/entraînement.
- `data/reannotations.jsonl` : mesures intra-annotateur, exclues par défaut.
- `make data` produit `data/splits/train.jsonl`, `validation.jsonl` et `report.json` avec graine `20261217`. Données et partitions privées sont ignorées par Git.
- Générer un jeu synthétique rare : `python tools/donnees/generate_synthetic.py --output /tmp/cases-synthetiques.jsonl`; chaque ligne est `synthetic=true`, `source.kind=synthetic`, licence `original`. L’export ne l’injecte pas automatiquement dans le pool.

Le pipeline refuse le jeu d’or comme entrée, refuse toute fuite exacte après normalisation casse/espaces (SHA-256), ignore les doublons de développement, fixe les partitions par graine et garde ensemble les exemples qui partagent un `source_id` (par ex. une vidéo). Le rapport compte les classes de raison et modes de contexte par partition. Le jeu gold peut aussi contenir un `split=gold`; son `source.kind` doit être `gold`. Le compteur gold et ses hashes apparaissent dans le rapport de split mais aucun exemple gold ne s’y trouve.

## État actuel

Aucune annotation utilisateur n’est encore disponible à ce moment. L’outil minimal enregistre la licence comme « à documenter » ; avant `make data`, Rak doit confirmer et renseigner la provenance/licence de chaque source. Le pipeline refuse les marqueurs de licence inconnue. Le dernier `make data` produit 0 train, 0 validation, 0 gold. Ne pas interpréter ce pipeline vide comme un dataset ou résultat d’évaluation. Le schéma d’annotation est `data/schemas/annotation-v1.schema.json`, schéma gold séparé `gold-v1.schema.json`, fiche de données `data/DATA_CARD.md`.
