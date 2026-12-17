# Notebook Kaggle — Cerveau Lite

`lite_training.ipynb` est un squelette de pipeline, pas une release de modèle ni une preuve de métriques. Il refuse le placeholder de checkpoint jusqu’à ce que Rak choisisse un modèle/licence. Il décrit l’inspection du vocabulaire avec train seul, les deux phases et l’export ONNX; le remappage réel de vocabulaire/embeddings et l’entraînement multi-têtes doivent être achevés avant une distribution de poids.

1. Ne jamais ajouter le jeu d’or au notebook.
2. Confirmer checkpoint exact, version et licence avec sa model card officielle.
3. Importer uniquement train/validation privés de `make data`.
4. Lancer d’abord en CPU `SMOKE_TEST=True`; le notebook Kaggle peut utiliser GPU après le smoke test.
5. Conserver versions, seed, YAML, logs et hash des données dans l’artefact de run privé.
6. Évaluer sur validation seulement; ne jamais ajuster sur le jeu d’or.
7. Ne publier aucun poids avant tests de parité et autorisations de données.

Le notebook n’a pas été exécuté dans cet environnement : PyTorch/transformers et un checkpoint autorisé ne sont pas installés.
