# Modèles

En construction ; aucune donnée ou poids ne doit être ajouté sans validation des règles de provenance. Les poids doivent rester hors Git et respecter la limite de taille du projet.

## Comparer des modèles de compréhension

Candidat d’essai : MiniLM multilingue TFLite int8 publié sur GitHub (modèle 173 Mo, tokenizer 8,66 Mo). Il transforme les phrases en vecteurs pour comparer leur sens ; il ne choisit pas seul un OLO. Il peut être évalué comme outil de recherche des fiches candidates, sans en faire une décision automatique.

Les poids ne sont pas conservés dans Git. Leur téléchargement local a été bloqué par la restriction réseau du bac à sable. Le workflow CI lancé manuellement avec `run_model_smoke=true` télécharge le modèle hors du dépôt, vérifie les empreintes SHA-256, puis teste une exécution CPU sur 91 phrases synthétiques et publie un rapport. Le premier run [50345516271](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50345516271) a réussi et contient le rapport JSON en pièce jointe. Cette mesure sur runner GitHub ne vaut ni évaluation de qualité ni mesure sur téléphone; le rapport doit être consulté dans le run pour ses temps exacts.

Pour comparer les propositions OLO, il faudra ensuite les confronter à un jeu de vérification humain validé, séparé de l’entraînement. Les 91 phrases actuellement en attente ne peuvent pas servir de réponses de référence.

Pour chaque appareil, relever :

- le modèle, sa version, sa source et sa licence ;
- le délai entre le début du chargement du texte et la disponibilité des propositions ;
- séparément, le délai du premier démarrage et celui lorsque le modèle est déjà en mémoire ;
- la mémoire maximale, la stabilité et si l’application reste utilisable pendant l’analyse ;
- les propositions nécessitant une vérification humaine, sans les compter comme erreurs ou succès tant qu’elles ne sont pas annotées.

La cible « moins d’une minute » reste à confirmer sur un téléphone modeste et un ordinateur modeste. Les 91 phrases en attente ne constituent pas un jeu de réponses de référence. Ne pas entraîner ni régler le modèle sur le jeu de vérification ou sur le lot non validé. Voir les règles et limites dans `docs/DECISIONS.md`.
