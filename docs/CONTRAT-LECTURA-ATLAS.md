# Contrat d’échange Cerveau ↔ Lectura ↔ Atlas (proposition v1)

**Statut :** contrat préparatoire, non implémenté/non validé dans Lectura. Interface entièrement locale et hors ligne. Le Cerveau propose des hologrammes; seule la personne décide. Aucune présélection, validation, application ni modification de texte par le Cerveau.

## Règles d’interaction

- Pour une phrase et son contexte, Lectura demande zéro à N propositions ordonnées; une proposition ne signifie jamais une sélection. Chaque carte affichée comprend l’image Atlas, le nom, « C’est quoi » (définition simple) et « Quand l’utiliser » (exemple). L’image ne remplace pas les deux textes.
- Les actions utilisateur sont exactement : `choose` avec un identifiant Atlas, `none` (« Aucun »), `search` avec une requête libre dans tout l’Atlas, ou `unknown` (« Je ne sais pas »). `unknown` ne produit aucun exemple d’apprentissage. Une recherche retourne des propositions sans en sélectionner une.
- Le modèle local calcule une prédiction cachée avant le choix; après `choose`, `none` ou `search` suivi d’un choix de fiche, le Cerveau compare et apprend du choix réel. « Aucun » signifie qu’aucun hologramme ne convient à la phrase : c’est un label négatif explicite et le modèle l’apprend. Un hologramme choisi dans les résultats de « Chercher » est un choix humain comme les autres, même s’il n’était pas dans les propositions initiales. Aucun score, prédiction ou taux n’est présenté dans le flux de lecture. Les métriques consultables le sont dans un écran distinct. `unknown` est exclu de l’apprentissage et des métriques.
- Jamais plus d’un hologramme sélectionné pour une même phrase. « Aucun », l’absence de choix et « Je ne sais pas » ne sont pas des hologrammes.
- Lectura conserve la durée d’affichage fondée sur le texte et la gestion du contexte; le Cerveau ne fixe pas la durée. Pour une clé d’entrée et des versions Atlas/index identiques, le jeu et l’ordre des propositions sont déterministes et persistés : l’apprentissage du lendemain ne réordonne pas rétroactivement une proposition déjà présentée.
- Tous les choix et corrections sont conservés localement sur le téléphone, sans durée d’expiration imposée par le Cerveau. Un choix peut être corrigé : l’historique garde l’événement précédent et la correction, mais seul le dernier label corrigé contribue à l’apprentissage et aux métriques; la mise à jour du modèle est rejouable à partir des choix courants.

## Requête Lectura → Cerveau

```json
{
  "contract_version": "lectura-brain-v1",
  "request_id": "uuid-local",
  "text": "Phrase courante",
  "context": {"before": "Contexte précédent", "after": "Contexte suivant"},
  "locale": "fr",
  "atlas_sha256": "b70974e75e01691a0ae667e283d73665d3df07e0205795fd8df5a9c1d6c1d27e",
  "limit": 5
}
```

Le contexte peut être vide. `request_id` est local, aléatoire et non identifiant d’utilisateur. La clé de reproductibilité est SHA-256 sur la sérialisation canonique UTF-8 de `(text, context, locale, atlas_sha256, index_format, representation)`; aucune donnée de compte/utilisateur n’y entre. Le texte et le contexte restent sur l’appareil et ne sont pas journalisés.

## Réponse Cerveau → Lectura

```json
{
  "contract_version": "lectura-brain-v1",
  "request_id": "uuid-local",
  "status": "ready",
  "atlas_sha256": "b70974e75e01691a0ae667e283d73665d3df07e0205795fd8df5a9c1d6c1d27e",
  "index_format": "cerveau-atlas-index-v2",
  "representation": "titre_declencheurs_description",
  "proposals": [
    {
      "hologram_id": "PLT-009",
      "name": "Nom Atlas",
      "image": {"asset_id": "PLT-009", "mime_type": "image/webp"},
      "what_is_it": "Définition Atlas en une phrase simple.",
      "when_to_use": "Exemple Atlas concret.",
      "rank": 1
    }
  ],
  "selection": null
}
```

`selection` est toujours `null` dans une réponse de propositions. `proposals` peut être vide; aucune valeur de secours ne doit être sélectionnée. Les champs UI proviennent du contenu Atlas ou d’une adaptation éditoriale Atlas validée et versionnée, jamais d’une génération en ligne. Les images sont référencées par identifiant/référence locale de pack et chargées depuis le stockage Atlas local; ne pas encoder des URL réseau.

## Retour Lectura → Cerveau après action

```json
{
  "contract_version": "lectura-brain-v1",
  "request_id": "uuid-local",
  "action": "choose",
  "hologram_id": "PLT-009",
  "shown_proposal_ids": ["PLT-009", "INFO-071"],
  "shown_atlas_sha256": "b70974e75e01691a0ae667e283d73665d3df07e0205795fd8df5a9c1d6c1d27e"
}
```

Valeurs d’`action` : `choose` (ID présent dans Atlas), `none`, `search` (avec `query`, qui peut être n’importe quels mots), `unknown`. Le retour `search` appelle la recherche locale plein Atlas; le choix ultérieur transmet `source: "search"` et l’ID choisi. Le Cerveau rejette un ID inconnu, un choix multiple ou une réponse d’une ancienne empreinte Atlas; Lectura garde la main et peut représenter une erreur comme une absence de propositions, jamais comme un choix. Après `choose`/choix issu de recherche, conserver exactement les IDs ordonnés effectivement montrés afin de calculer les métriques sans recalculer les propositions.

## Format de l’index embarqué

L’enveloppe d’index est `cerveau-atlas-index-v2`, `representation = titre_declencheurs_description`, vecteurs E5 normalisés de 384 dimensions. Métadonnées obligatoires : `atlas_sha256`, `model_sha256`, `tokenizer_version`, `tokenizer_sha256`, `representation`, `cards`. Les cartes incluent au minimum `id`, `title`, `vector`; pour rendre l’UI autonome hors ligne, l’artefact de Lectura doit aussi fournir `image_ref`, `what_is_it`, `when_to_use` ou permettre leur lecture locale depuis Atlas. Empreintes épinglées pour l’artefact de référence : Atlas `b70974e75e01691a0ae667e283d73665d3df07e0205795fd8df5a9c1d6c1d27e`; modèle ONNX `dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88`; tokenizer `ffdcc22a9a5c973ef0470385cef91e1ecb461d9f`, SHA-256 `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`. Un mismatch rend l’index inutilisable jusqu’à reconstruction/mise à jour locale; ne jamais servir silencieusement un index périmé.

À chaque démarrage/reprise, Lectura/Cerveau compare l’empreinte du pack réellement installé. Si Atlas change, toutes les propositions/caches liés à l’ancien SHA sont invalidés; l’index compatible est régénéré ou importé depuis le pack signé/versionné. En l’absence d’indexeur/modèle embarqué ou d’index valide, le parcours Lectura demeure fonctionnel et les propositions sont indisponibles; aucune requête réseau n’est tentée.

## Apprentissage, corrections et métriques

Chaque événement est conservé dans une base locale persistante sur le téléphone : clé d’entrée (hachée), texte/contexte nécessaires à la reprise des propositions, versions Atlas/modèle/index, prédiction cachée, IDs ordonnés effectivement montrés, choix humain, source (`suggestions` ou `search`), lien éventuel `corrects_event_id` et horodatage. Les données ne quittent pas l’appareil. La correction ajoute un nouvel événement lié à l’ancien; elle ne détruit pas l’historique. Pour l’apprentissage et les statistiques, seule la dernière version non corrigée de chaque choix est active. L’utilisateur peut corriger autant de fois que nécessaire. Le modèle est réentraîné/mis à jour localement de façon reproductible à partir de ces labels actifs; `none` est une classe apprise. `unknown`, abandon, erreur et simple ouverture ne sont jamais des labels. L’apprentissage n’écrit jamais dans Atlas.

Les métriques de progression comptent, sur les choix actifs d’un hologramme (y compris ceux obtenus par recherche) : (1) le nombre et la proportion où l’ID choisi figurait déjà dans la liste initiale affichée, puis (2) le nombre et la proportion où il était la première proposition. Afficher pour chaque ratio son numérateur et son dénominateur; les choix issus de recherche restent au dénominateur et n’augmentent pas le numérateur s’ils n’étaient pas dans la liste initiale. `none` est appris mais présenté séparément (nombre de cas, sans le compter comme hologramme trouvé dans les propositions); `unknown` et événements corrigés/inactifs sont exclus. Ces métriques mesurent la présence/rang du choix humain, pas la justesse intrinsèque du modèle ni une validation automatique.

## Essai préalable obligatoire sur téléphone

Avant de construire l’interface complète ou d’intégrer l’apprentissage à Lectura, produire un prototype Android natif minimal et le tester sur un téléphone réel, en mode avion. Le test doit démontrer l’apprentissage plutôt que la simple inférence : enregistrer localement une petite série synthétique de choix, vérifier qu’un cas répété modifie la prédiction/priorité du modèle, fermer et relancer l’application, vérifier la persistance, corriger un choix et vérifier que le résultat équivaut au rejeu des labels corrigés. Vérifier aussi que `unknown` ne modifie pas le modèle et que `none` est appris. Conserver un rapport sans phrase personnelle : modèle/algorithme et versions, empreintes, appareil/Android, taille mémoire/latence, avant/après, preuve hors ligne et résultat après redémarrage/correction. Aucun progrès au-delà de ce pilote tant que les résultats sur téléphone ne sont pas concluants.

## Compatibilité et critères d’acceptation

- JSON UTF-8, champs inconnus ignorés si possible; versions de contrat inconnues refusées sans changer le comportement Lectura.
- Fonctionnement sans réseau, compte, service tiers ni LLM. Les poids et le tokenizer sont des ressources versionnées de l’application/pack, pas téléchargées à l’exécution.
- UI propose toutes les actions même si le modèle/index est absent; aucune sélection par défaut.
- Tests : fixture Android/native avec propositions visuelles et textes, `none`, recherche plein catalogue, `unknown` sans mise à jour, absence de sélection, stabilité même entrée/contexte/versions sur redémarrage, invalidation à changement Atlas, performance/mémoire sur appareil Android réel et mode avion.
- Le Cerveau existant dans le commit `c42c1177f2cd8338759d1e783e4863673e82012d` reste l’implémentation historique de second avis; ce contrat ne valide ni son modèle actuel pour l’apprentissage incrémental, ni sa compatibilité Android native.
