# Fiche des données — en préparation

## Objectif et statut

Données de français pour décider si un hologramme de l’Atlas convient, sélectionner une fiche et expliquer l’abstention. Au 2026-12-17 : aucun texte annoté n’est versionné, aucune partition d’entraînement/validation n’existe. L’Atlas, les fixtures de Lectura et le jeu d’or ne sont pas des données d’entraînement dans ce dépôt.

## Provenance et licence

Chaque exemple JSONL doit documenter `source.kind`, `source.license`, annotateur, date et raison. Priorité aux corrections de Rak, puis suggestions relues, textes vidéo autorisés et cas synthétiques explicitement étiquetés. Aucune donnée personnelle ni texte protégé copié. Conditions Anthropic à confirmer avant d’entraîner sur labels Claude.

## Séparation et qualité

`tools/donnees/pipeline.py` déduplique les textes après normalisation d’espaces/casse, partitionne à graine fixe, et contrôle le chevauchement par SHA-256. Jeu d’or distinct sous `data/gold/or.jsonl`, objectif 200, toujours exclu des splits et du réglage. Le volume, équilibre de raisons/contextes, biais, accords d’annotation et représentativité restent à mesurer après collecte.

## Limites

Aucune affirmation de performance avant annotations suffisantes et validation indépendante. Les textes synthétiques ne sont pas preuve de généralisation et sont rapportés séparément.
