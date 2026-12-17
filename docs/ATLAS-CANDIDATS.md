# Candidats automatiques — Atlas et référence Lectura

## Sources lues en lecture seule

- Dépôt Atlas accessible : `https://github.com/initDV/atlas`, HEAD observé `f7a15fcd74fb4f472ed63bc72be768d9d086791c` (2026-12-17). Ne pas confondre branche mouvante et release de pack ; vérifier les versions avant publication.
- Source metadata : `domains/<domaine>/holograms/<id>.json`, champs `id`, `title_fr`, `domain_id`, `description_fr`, `triggers` (liste de chaînes), référence `svg`. `manifest.json` de domaine énumère les chemins metadata/SVG et sa version.
- Publication : `catalog/domains.json`, `catalog/packs-index.json`, catalogue par domaine. `tooling/build_packs.py` construit un ZIP déterministe avec `manifest.json`, metadata JSON et SVG, calcule SHA-256 ; l’index publie version, taille, URL de Release, nombre de fiches et empreinte. Le lecteur de candidats ne charge que les metadata JSON (pas les SVG).
- Lectura fournit aussi son format Android `fiches.json` : `id`, `nom`, `expressions`; importé comme format de compatibilité.

## Génération en cours

`cerveau annoter --atlas-dir CHEMIN --lectura-root CHEMIN` charge toutes les fiches contenant des déclencheurs, puis passe le texte et ces entrées au `ref.py` strictement épinglé à `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`. Le résultat du planificateur constitue les candidats pré-sélectionnés, avec titre, déclencheurs, offset de texte et score de référence. Les paramètres de contexte restent affichés/annotés, mais la fonction Python `ref.py` n’accepte pas le mode; le score courant correspond donc à son mode automatique. L’outil permet d’ajouter explicitement une fiche oubliée par ID.

Fiches/archives supportées : racine de dépôt contenant `domains/**/holograms/*.json`, JSON individuel, ZIP de pack de fichiers JSON, ou `fiches.json` Android. Si aucun chemin n’est fourni, l’outil affiche l’erreur exacte « Atlas introuvable » ou « Aucune fiche avec déclencheurs reconnue ». Aucun JSON de fiches ni dessin n’est dupliqué dans ce dépôt.

## Exemple de vérification manuelle

La fiche `cpu-040-tlb-traduction-adresse` a pour déclencheurs « TLB · adresse virtuelle · table de pages · cadre physique ». La référence, appliquée aux 500 fiches metadata détectées dans le checkout, propose CPU-040 pour « Le CPU-040 stocke des traductions dans le TLB et une table de pages. » Aucun résultat n’est proposé pour « INFO-019 apparaît dans ce code JavaScript, mais le passage parle seulement du langage. » Ce test montre la sortie de la version courante du corpus ; ce n’est pas une évaluation de précision humaine.
