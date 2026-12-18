# Cerveau Éclair (premier prototype)

Cerveau Éclair est un classifieur linéaire CPU, déterministe et sans dépendance, exposé par le protocole `Scorer` dans `src/cerveau/eclair.py`. Ses signaux sont : force lexicale du déclencheur, thème local, indice de rôle sujet, indices de simple mention, répétition du déclencheur, distance aux autres placements, mode de contexte et fréquence de mots banals. Les poids sont sérialisés en JSON (`models/eclair.json`).

`make eclair` entraîne en quelques secondes. Sans annotation utilisateur admissible, il entraîne exclusivement sur 12 cas synthétiques intégrés et étiquette le modèle « données de démonstration ». Il utilise uniquement les enregistrements de scope `user` portant `statut=valide`; les anciennes validations explicites ont été marquées lors de la réconciliation humaine. Les scopes demo, les brouillons non validés et le gold sont exclus. En dessous de 150 textes distincts, le modèle porte un avertissement de petit échantillon et n’affiche aucune mesure de qualité. Les poids fournis ne constituent pas une mesure de qualité.

Chaque score renvoie la probabilité, le vecteur de signaux et les contributions pondérées. Les explications de refus ne peuvent citer que les facteurs négatifs qui ont contribué au score; elles sont assemblées à partir de libellés français fixes.

Évaluation prévue : après vraie annotation, fournir les résultats humains de la première passe gold avec `python -m cerveau.eclair --compare-gold data/annotations/gold-pass-1.jsonl`. Le comparateur refuse le mode démonstration et compare les décisions humaines au marqueur `engine_placed` provenant de l’analyse de référence épinglée `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`. Les erreurs sont imprimées par identifiant de texte et de fiche. Aucun jeu d’or complet n’est présent dans le dépôt actuellement; par conséquent aucun verdict de qualité n’est disponible.

Le Cerveau Éclair n’est pas encore le scorer de l’interface d’annotation : il s’agit d’un prototype entraînable/évaluable. Le futur scorer neuronal pourra implémenter le même protocole `Scorer`.
