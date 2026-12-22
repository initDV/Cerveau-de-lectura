# Jeu d’or réservé

Le fichier local réservé est `data/gold/or.jsonl` (créez-le vide au départ). Il est exclu de Git par `.gitignore` pour éviter une publication accidentelle de textes annotés. Aucune donnée n’est présente dans le dépôt.

- Capacité/objectif : 200 textes annotés par Rak ; textes uniques et licences/provenances documentées.
- Jamais utilisé pour entraîner, régler, choisir un seuil ou calibrer.
- Entrée réservée séparée de `data/annotations.jsonl`, qui forme le pool de développement.
- `make data` calcule les empreintes du jeu d’or et échoue si un texte identique apparaît dans le pool de développement ; les sorties train/validation sont contrôlées aussi.
- Le pipeline refuse explicitement qu’un fichier gold soit passé comme fichier d’entrée d’entraînement.
- Après création, conserver une sauvegarde/version immuable hors du dépôt ; ne pas écraser le jeu d’or pour corriger une annotation sans conserver un journal validé par Rak.
