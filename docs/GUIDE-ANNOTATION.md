# Guide d’annotation — Cerveau de Lectura

## Le principe

**Place** une fiche uniquement quand le passage explique, décrit ou met réellement en scène son sujet. **Abstiens-toi** si le terme n’est qu’un indice faible, un mot banal, une occurrence accessoire ou une citation sans développement. Le modèle et la liste de déclencheurs proposent des pistes ; c’est le sens du passage qui décide.

> **Sujet vs mention** — « Le TLB traduit une adresse virtuelle en adresse physique » : le TLB est le sujet → placer CPU-040 si le contexte l’explique. « Le navigateur affiche “TLB” dans un exemple de code » : le mot est cité en passant → s’abstenir (`simple_mention` ou `out_of_context`). Une citation n’est pas automatiquement un sujet : lire les phrases autour.

## Pièges obligatoires

| Passage | Annotation attendue |
|---|---|
| « BANAL figure en capitales dans l’en-tête. » | S’abstenir : le mot seul ne prouve aucun sujet. |
| « Android est le système étudié : son cycle de vie et ses composants sont expliqués. » | Placer une fiche Android pertinente si elle est candidate. |
| « Le logo Android apparaît dans la liste des plateformes. » | S’abstenir : simple mention. |
| « Elle est triste après la nouvelle. » | S’abstenir d’une fiche technique : émotion/mention non pertinente. |
| « La tristesse est définie, comparée à la mélancolie et illustrée par ses signes. » | Placer une fiche d’émotion si elle existe dans l’Atlas. |
| « Pose le livre sur la table. » | S’abstenir : `table` est BANAL, pas une accroche suffisante. |
| « La table de pages mappe les adresses virtuelles vers des cadres physiques. » | Placer la fiche de mémoire concernée si les notions sont expliquées. |
| « Tourne la page. » | S’abstenir : `page` est BANAL. |
| « Cette page décrit les étapes de négociation HTTP. » | Placer la fiche HTTP si le passage développe le protocole. |
| « La programmation du concert commence lundi. » | S’abstenir : `programmation` est BANAL ici. |
| « La programmation dynamique mémorise les sous-problèmes déjà calculés. » | Placer INFO-019 si l’explication développe cette méthode. |
| « Le comportement est dynamique. » | S’abstenir : `dynamique` seul est BANAL et ambigu. |
| « CPU-040 est écrit dans un bloc HTML sans explication du TLB. » | S’abstenir : identifiant cité, sujet du passage = HTML. |
| « Le navigateur montre “CPU-040” dans un exemple HTML; aucune traduction d’adresse n’est décrite. » | S’abstenir de CPU-040 (`simple_mention` / `out_of_context`). |
| « Le passage décrit le TLB, les tables de pages et la traduction; une balise HTML est citée. » | Placer CPU-040 : HTML est accessoire, le sujet est le TLB. |
| « INFO-019 est un commentaire dans ce fichier JavaScript. » | S’abstenir : étiquette citée, pas d’explication de programmation dynamique. |
| « Ce script JavaScript calcule la suite en mémoïsant les sous-problèmes. » | Placer INFO-019 : le langage n’empêche pas que l’algorithme soit le sujet. |
| « JavaScript apparaît une fois dans une liste de langages. » | S’abstenir : mention isolée. |

## Classes de raison : exemples courts

Choisir la cause réelle de l’abstention. Les exemples illustrent le code, pas une vérité automatique ; toujours annoter le contexte.

- **`simple_mention` — simple mention sans sujet** : (1) « Android est cité dans la liste. » (2) « Il écrit “TLB” dans une note. » (3) « La table est posée là. »
- **`recently_shown` — déjà montré récemment** : (1) « Le TLB est encore expliqué juste après sa fiche. » (2) « La même fiche HTTP vient d’apparaître. » (3) « Le processeur est répété à deux phrases d’intervalle. »
- **`too_close` — trop proche du précédent** : (1) « Une fiche réseau serait à quelques secondes de la précédente. » (2) « Deux vues CPU se chevaucheraient presque. » (3) « Le nouveau passage commence avant la fin de l’hologramme en cours. »
- **`out_of_context` — hors contexte** : (1) « “Android” est le nom d’un personnage. » (2) « “table” désigne un meuble, pas une table de pages. » (3) « Le TLB apparaît dans du HTML sans explication processeur. »
- **`weak_trigger` — accroche trop faible** : (1) « Le mot “dynamique” est seul. » (2) « “Page” apparaît sans sujet Web. » (3) « “programmation” désigne l’horaire d’un événement. »
- **`ambiguity` — ambiguïté** : (1) « “table” peut désigner un meuble ou une structure mémoire. » (2) « “page” peut être une page Web ou de livre. » (3) « On ignore si Android est le sujet ou un simple exemple. »
- **`user_blocked` — bloqué par l’utilisateur** : (1) « Rak a bloqué cette occurrence de CPU-040. » (2) « La fiche Android a été bloquée pour ce passage. » (3) « L’utilisateur a refusé cette fiche dans cette zone. »
- **`force_conflict` — conflit de forçage** : (1) « Deux fiches forcées couvrent la même fenêtre. » (2) « Un forçage récent remplace une fiche forcée plus ancienne. » (3) « Deux occurrences identiques forcées se chevauchent. »
- **`quota_reached` — quota atteint** : (1) « Le maximum de fiches pour ce passage est déjà atteint. » (2) « Le quota du chapitre ne laisse plus de place. » (3) « Une nouvelle fiche dépasserait le quota de la session. »

## Passage ambigu

Ne devine pas et ne force pas un candidat pour « remplir ». Si le sujet n’est pas déterminable, choisis **Refuser / abstention**, classe `ambiguity`, et ajoute une note de quelques mots sur les deux interprétations possibles. Si le contexte résout l’ambiguïté, annote selon ce contexte. Un exemple synthétique doit rester marqué comme synthétique et ne remplace pas un cas réel validé.

## Utilisation

L’outil lance les candidats du planificateur figé sur les déclencheurs Atlas. Clique une fiche candidate pour la sélectionner ; si une fiche pertinente manque, ajoute son identifiant via « Ajouter une fiche oubliée » et vérifie-la dans l’Atlas. Guide dans l’interface : panneau « Rappel des règles d’annotation ».
