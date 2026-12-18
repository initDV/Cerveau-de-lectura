# Cerveau Éclair (premier prototype)

Cerveau Éclair est un classifieur linéaire CPU, déterministe et sans dépendance, exposé par le protocole `Scorer` dans `src/cerveau/eclair.py`. Ses signaux sont : force lexicale du déclencheur, thème local, indice de rôle sujet, indices de simple mention, répétition du déclencheur, distance aux autres placements, mode de contexte et fréquence de mots banals. Les poids sont sérialisés en JSON (`models/eclair.json`).

`make eclair` entraîne en quelques secondes. Tant qu’il y a moins de 150 textes distincts issus de la file utilisateur, il entraîne exclusivement sur 12 cas synthétiques intégrés et étiquette le modèle « données de démonstration »; les sorties de qualité restent `null` et aucune comparaison n’est publiée. À partir de 150 textes utilisateur annotés, il utilise uniquement leurs décisions; les scopes demo et gold ne participent jamais à l’entraînement. Les poids existants fournis sont issus uniquement de démonstrations et ne doivent pas être considérés comme une mesure de qualité.

Chaque score renvoie la probabilité, le vecteur de signaux et les contributions pondérées. Les explications de refus ne peuvent citer que les facteurs négatifs qui ont contribué au score; elles sont assemblées à partir de libellés français fixes.

Évaluation prévue : après vraie annotation, fournir les résultats humains de la première passe gold avec `python -m cerveau.eclair --compare-gold data/annotations/gold-pass-1.jsonl`. Le comparateur refuse le mode démonstration et compare les décisions humaines au marqueur `engine_placed` provenant de l’analyse de référence épinglée `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`. Les erreurs sont imprimées par identifiant de texte et de fiche. Aucun jeu d’or complet n’est présent dans le dépôt actuellement; par conséquent aucun verdict de qualité n’est disponible.

Le Cerveau Éclair n’est pas encore le scorer de l’interface d’annotation : il s’agit d’un prototype entraînable/évaluable. Le futur scorer neuronal pourra implémenter le même protocole `Scorer`.
