# Conception — synchronisation de l’index Atlas

## Version et empreintes

Chaque publication Atlas fournit un manifeste et les métadonnées des fiches. Le build calcule une empreinte SHA-256 déterministe de ces contenus et publie avec l’index trois identifiants : SHA Atlas, SHA du modèle d’embedding et version du tokenizer. Le Cerveau compare ces identifiants à ceux du pack et des composants actifs avant toute recherche. Le cache de chargement est identifié par l’empreinte du contenu, jamais par le seul chemin du pack.

## Index valide et abstention

L’index est produit et publié avec Atlas, plutôt que recalculé systématiquement sur appareil. Un index absent, incomplet ou dont un identifiant ne correspond pas est inutilisable : le Cerveau s’abstient en « à vérifier » jusqu’à disponibilité d’un index cohérent. Un recalcul local peut servir de secours uniquement après mesure de ses coûts et validation de l’index complet.

## Preuves BACKLOG versionnées

Une preuve « absence Atlas » est toujours attachée au SHA Atlas, au périmètre et à la méthode d’audit qui l’ont établie. À la détection d’une nouvelle empreinte, les statuts BACKLOG fondés sur l’ancienne version deviennent périmés et repassent à « à vérifier » jusqu’à une nouvelle vérification. Une similarité E5 ou l’absence de correspondance lexicale ne suffit pas à confirmer une absence.
