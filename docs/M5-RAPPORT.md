# Jalons 3.5–3.6 — rapport (2026-12-17)

- **3.5 fait :** pipeline déterministe, validation, dédoublonnage, split par source_id, hashes anti-fuite, compteurs raisons/contextes, fiche données et synthétiques marqués.
- Gold réservé sous `data/gold/or.jsonl`, exclu par `.gitignore`; garde-fous code/testés. Rak doit fournir séparément les 200 cas. Aucun texte gold n’est présent.
- `make data` vert, mais données actuelles : **0 train / 0 validation / 0 gold**. Acceptation technique de la chaîne, pas dataset utilisable ni métrique.
- **3.6 préparé, non accepté :** notebook Kaggle et YAML Lite existent. Aucun checkpoint/licence confirmé, aucun poids ni entraînement/export réalisés. Notebook non exécuté; remappage tokenizer/embedding final demeure à faire.
- Tests locaux : 14 passent avec checkouts externes, 2 tests d’intégration sont ignorés sans eux ; lint et notebook JSON valides.
- CI distante verte : [run 50145894241](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50145894241) (commit `538ff6e0f33827a37d24f47b9753b7573777f454`).
- Prochaine action Rak : annoter des exemples de développement ; valider les licences Atlas/checkpoint ; garder le gold séparé ; exécuter ensuite notebook sur Kaggle/Colab approuvé.
