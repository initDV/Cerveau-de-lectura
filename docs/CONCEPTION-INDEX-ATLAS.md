# Conception — synchronisation de l’index Atlas

## Version et empreintes

Chaque publication Atlas fournit un manifeste et les métadonnées des fiches. Le build calcule une empreinte SHA-256 déterministe de ces contenus et publie avec l’index le SHA Atlas, le SHA du modèle, le SHA/la révision du tokenizer et la représentation textuelle. Le format `cerveau-atlas-index-v2` porte explicitement `representation`; l’index antérieur v1 est périmé et doit être reconstruit. La seule représentation de production est `titre_declencheurs_description`; `--representation titre` et `--representation titre_declencheurs` ne servent qu’aux ablations exploratoires, jamais au chemin de production. Une modification de représentation déclenche une reconstruction. Le Cerveau compare ces identifiants à ceux du pack et des composants actifs avant toute recherche. Le cache de chargement est identifié par l’empreinte du contenu, jamais par le seul chemin du pack.

### Règle d’empreinte Atlas canonique (v0.7.5)

Le périmètre est fixé par les dix entrées `packs-index.json.packs[].slug`. En mode ZIP, le lot contient les dix assets plats `<slug>-latest.zip` (ou `packs[].file`); le préfixe canonique provient du `slug`, jamais du chemin interne du ZIP. Le SHA brut de chaque ZIP doit correspondre à `packs[].sha256`. Les chemins internes ZIP sont des chemins POSIX: séparateurs `/`, composants vides et `.` supprimés, `..`, chemins absolus et antislashs refusés. Le contenu JSON de chaque pack est nommé canoniquement `<slug>/<chemin-interne-normalisé>`.

L’empreinte porte sur **660 JSON de domaines** (650 fiches et 10 manifestes) plus le contenu exact de `packs-index.json` sous le nom canonique `packs-index.json`. Exemples: `001-processeur/manifest.json`, `001-processeur/holograms/cpu-001-system-overview.json`, `packs-index.json`. Les 661 entrées sont triées selon les octets UTF-8 de leur chemin canonique; pour chacune, le flux SHA-256 reçoit `chemin UTF-8`, un octet NUL, les octets du contenu, puis un octet NUL. Un index absent, un ZIP manquant/inattendu, un SHA d’archive incorrect, un manifeste absent ou un nombre de fiches différent de `hologram_count` provoque une erreur : aucun SHA partiel n’est produit et aucun BACKLOG ne peut s’appuyer sur un périmètre incomplet.

La CI télécharge les dix ZIP réels de la release v0.7.5, vérifie les hashes des assets contre `packs-index.json`, puis exige l’empreinte canonique `b70974e75e01691a0ae667e283d73665d3df07e0205795fd8df5a9c1d6c1d27e`.

La représentation par défaut concatène le titre, les déclencheurs et la description disponibles, puis encode ce texte avec le préfixe `passage:` d’E5 et la troncature à 256 tokens du tokenizer épinglé. Le texte exact de la fiche n’est pas stocké dans l’index; seules ses métadonnées d’identité et son vecteur sont conservés. Une longue concaténation peut donc être tronquée : le diagnostic local de `benchmark-dev` expose le nombre de tokens avant/après troncature pour PLT-009 et INFO-084/085 afin de distinguer cette possibilité d’un échec sémantique. Les longueurs seules ne démontrent pas la cause d’un mauvais rang.

L’expérience `champs_max` encode indépendamment titre, chaque déclencheur et description, puis attribue à une fiche le maximum de ses similarités de champ. Elle n’est pas la représentation de production et doit être étiquetée **expérimentale — dégrade sur le jeu de développement rapporté** (6/12, 7/12, 9/12 contre 8/12, 10/12, 11/12 pour la concaténation). Le maximum sur davantage de champs peut favoriser les fiches ayant plus de déclencheurs. Le centrage par densité de voisins Atlas est retiré de la recherche par défaut; il ne reste qu’en option expérimentale `--experiment-centrage`, également rapportée comme dégradante. Ce sont des résultats de développement, pas une comparaison indépendante ni une loi générale.

## Index valide et abstention

L’index est produit et publié avec Atlas, plutôt que recalculé systématiquement sur appareil. Un index absent, incomplet ou dont un identifiant ne correspond pas est inutilisable : le Cerveau s’abstient en « à vérifier » jusqu’à disponibilité d’un index cohérent. Un recalcul local peut servir de secours uniquement après mesure de ses coûts et validation de l’index complet.

## Preuves BACKLOG versionnées

Une preuve « absence Atlas » est toujours attachée au SHA Atlas, au périmètre et à la méthode d’audit qui l’ont établie. À la détection d’une nouvelle empreinte, les statuts BACKLOG fondés sur l’ancienne version deviennent périmés et repassent à « à vérifier » jusqu’à une nouvelle vérification. Une similarité E5 ou l’absence de correspondance lexicale ne suffit pas à confirmer une absence.
