# Modèles

En construction ; aucune donnée ou poids ne doit être ajouté sans validation des règles de provenance. Les poids doivent rester hors Git et respecter la limite de taille du projet.

## Comparer des modèles de compréhension

Candidat d’essai : MiniLM multilingue TFLite int8 publié sur GitHub (modèle 173 Mo, tokenizer 8,66 Mo). Il transforme les phrases en vecteurs pour comparer leur sens ; il ne choisit pas seul un OLO. Il peut être évalué comme outil de recherche des fiches candidates, sans en faire une décision automatique.

Les poids ne sont pas conservés dans Git. Leur téléchargement local a été bloqué par la restriction réseau du bac à sable. Le workflow CI lancé manuellement avec `run_model_smoke=true` télécharge le modèle hors du dépôt, vérifie les empreintes SHA-256, puis teste une exécution CPU sur 91 phrases synthétiques et publie un rapport. Le run [50346329436](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50346329436) a réussi : sur Ubuntu GitHub, le modèle a analysé en continu 91 phrases synthétiques en 18,06 s après chargement, 18,56 s en incluant le chargement du modèle et du tokenizer, avec 435,5 MiB de mémoire maximale pour le processus. Le job complet (installation et téléchargement inclus) a duré 34 s. Cette mesure ne vaut ni évaluation de qualité OLO ni mesure sur téléphone; elle donne un point de comparaison reproductible sur runner CI.

## Classement exploratoire de l’Atlas

À la demande de l’utilisateur, le run [50348322087](https://github.com/initDV/Cerveau-de-lectura/actions/runs/50348322087) a classé 50 phrases utilisateur contre 500 fiches Atlas. Le temps mesuré pour charger/indexer et classer fut de 124,45 s sur le runner CI. Le tableau local de propositions (`data/backlog/propositions_minilm_lot91.md`) montre les trois fiches les plus ressemblantes par phrase. Les scores ne sont pas des probabilités. Des erreurs visibles existent (par exemple, shaders classés vers une fiche de graphes, upscaling vers compression sans perte) : ce prototype sert à proposer des pistes, pas à prendre seul une décision OLO. Les phrases source n’ont pas été enregistrées dans Git; elles ont été transmises au run CI pour ce test. Aucun résultat n’est devenu vérité terrain.

Pour comparer les propositions OLO, il faudra ensuite les confronter à un jeu de vérification humain validé, séparé de l’entraînement. Les 91 phrases actuellement en attente ne peuvent pas servir de réponses de référence.

Pour chaque appareil, relever :

- le modèle, sa version, sa source et sa licence ;
- le délai entre le début du chargement du texte et la disponibilité des propositions ;
- séparément, le délai du premier démarrage et celui lorsque le modèle est déjà en mémoire ;
- la mémoire maximale, la stabilité et si l’application reste utilisable pendant l’analyse ;
- les propositions nécessitant une vérification humaine, sans les compter comme erreurs ou succès tant qu’elles ne sont pas annotées.

La cible « moins d’une minute » reste à confirmer sur un téléphone modeste et un ordinateur modeste. Les 91 phrases en attente ne constituent pas un jeu de réponses de référence. Ne pas entraîner ni régler le modèle sur le jeu de vérification ou sur le lot non validé. Voir les règles et limites dans `docs/DECISIONS.md`.
