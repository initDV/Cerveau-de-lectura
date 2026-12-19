# Ré-annotation et cohérence intra-annotateur

L’outil garde la mesure séparée des données d’apprentissage. Une décision nouvellement annotée reçoit un `created_at` UTC. Le bouton **« Ré-annoter 20 anciens cas (≥3 jours) »** ne tire que des annotations datant d’au moins trois jours ; il exige 20 cas éligibles et n’affiche pas leurs décisions d’origine pendant la seconde passe. Pas de date fiable, pas de ré-annotation.

À la vingtième réponse, l’outil écrit un fichier local distinct `data/reannotations.jsonl` et affiche :

- désaccord global : différence d’action, d’identifiant de fiche ou de classe de raison, sur 20 ;
- désaccord de décision (action) ;
- désaccord du choix de fiche ;
- désaccord de raison.

Pour 20 textes, chaque désaccord représente 5 points de pourcentage. Le résultat décrit seulement la répétabilité de Rak sur ces cas, pas l’exactitude du modèle ou une vérité gold. Il faut annoter des cas de développement avant d’obtenir une première mesure ; les cas ré-annotés sont exclus de l’entrée `make data` par défaut. La session est en mémoire : la finir avant d’arrêter le serveur.
