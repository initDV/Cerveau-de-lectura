# Contrat d’échange Cerveau ↔ Lectura ↔ Atlas (v1)

**Statut :** contrat normatif de remplacement de `docs/INTERFACE-LECTURA.md`; préparatoire, non implémenté/non validé dans Lectura. Après un téléchargement explicite du modèle demandé par la personne, tout traitement se fait localement et hors ligne. Le Cerveau propose des hologrammes; seule la personne décide. Aucune présélection, validation, application ni modification de texte par le Cerveau.

## Règles d’interaction

- Pour une phrase et son contexte, Lectura demande zéro à N propositions ordonnées; une proposition ne signifie jamais une sélection. Chaque carte affichée comprend l’image Atlas, le nom, « C’est quoi » (définition simple) et « Quand l’utiliser » (exemple). L’image ne remplace pas les deux textes.
- Les actions utilisateur sont exactement : `choose` avec un identifiant Atlas, `none` (« Aucun »), `search` avec une requête libre dans tout l’Atlas, ou `unknown` (« Je ne sais pas »). `unknown` ne produit aucun exemple d’apprentissage. Une recherche retourne des propositions sans en sélectionner une.
- Le modèle local calcule une prédiction cachée avant le choix; après `choose`, `none` ou `search` suivi d’un choix de fiche, le Cerveau compare et apprend du choix réel. « Aucun » signifie qu’aucun hologramme ne convient à la phrase : c’est un label négatif explicite et le modèle l’apprend. Un hologramme choisi dans les résultats de « Chercher » est un choix humain comme les autres, même s’il n’était pas dans les propositions initiales. Aucun score, prédiction ou taux n’est présenté dans le flux de lecture. Les métriques consultables le sont dans un écran distinct. `unknown` est exclu de l’apprentissage et des métriques.
- Jamais plus d’un hologramme sélectionné pour une même phrase. « Aucun », l’absence de choix et « Je ne sais pas » ne sont pas des hologrammes.
- Lectura conserve la durée d’affichage fondée sur le texte et la gestion du contexte; le Cerveau ne fixe pas la durée. Pour une clé d’entrée et des versions Atlas/index identiques, le jeu et l’ordre des propositions sont déterministes et persistés : l’apprentissage du lendemain ne réordonne pas rétroactivement une proposition déjà présentée.
- Tous les choix et corrections sont conservés localement sur le téléphone, sans durée d’expiration imposée par le Cerveau. Un choix peut être corrigé : l’historique garde l’événement précédent et la correction, mais seul le dernier label corrigé contribue à l’apprentissage et aux métriques; la mise à jour du modèle est rejouable à partir des choix courants.

## Téléchargement explicite du modèle

Le modèle et son tokenizer ne sont ni inclus obligatoirement dans l’APK initial ni téléchargés en arrière-plan. La personne déclenche elle-même une action « Télécharger le modèle »; l’application télécharge alors une seule fois les artefacts épinglés depuis leur source officielle configurée, vérifie leurs SHA-256 avant installation atomique, puis conserve les fichiers localement. Aucun texte, contexte, choix ou identifiant utilisateur n’est transmis au serveur de téléchargement. Une fois installés, recherche, propositions, apprentissage, corrections, indexation et statistiques fonctionnent sans internet. Pas de service d’inférence tiers ni de LLM.

La version, la révision, les SHA attendus, la taille annoncée et la source du modèle/tokenizer sont présentés avant le téléchargement. Un téléchargement incomplet ou un SHA invalide est supprimé/refusé et ne remplace pas une installation valide. Aucun téléchargement automatique après mise à jour; une nouvelle version demande le consentement explicite et conserve l’ancienne version jusqu’à vérification de la nouvelle. Sans modèle installé, Lectura reste utilisable; le Cerveau indique localement que les propositions apprises ne sont pas disponibles et propose l’action de téléchargement, sans la déclencher lui-même.

## Requête Lectura → Cerveau

```json
{
  "contract_version": "lectura-brain-v1",
  "request_id": "uuid-local",
  "text": "Phrase courante",
  "context": {"before": "Contexte précédent", "after": "Contexte suivant"},
  "locale": "fr",
  "atlas_sha256": "46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526",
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
  "atlas_sha256": "46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526",
  "index_format": "cerveau-atlas-index-v2",
  "representation": "titre_declencheurs_description",
  "proposals": [
    {
      "hologram_id": "PLT-009",
      "name": "Nom Atlas",
      "image": {"asset_id": "PLT-009", "mime_type": "image/webp"},
      "what_is_it": "Définition Atlas en une phrase simple.",
      "when_to_use": "Exemple Atlas concret.",
      "pitfalls": ["Confusion fréquente à éviter (facultatif)."],
      "search_words": ["terme simple (facultatif)"],
      "rank": 1
    }
  ],
  "selection": null
}
```

`selection` est toujours `null` dans une réponse de propositions. `proposals` peut être vide; aucune valeur de secours ne doit être sélectionnée. Les champs UI proviennent du contenu Atlas ou d’une adaptation éditoriale Atlas validée et versionnée, jamais d’une génération en ligne. Les images sont référencées par identifiant/référence locale de pack et chargées depuis le stockage Atlas local; ne pas encoder des URL réseau.

Les métadonnées Atlas facultatives sont `pitfalls` (alias français de contenu : « pièges ») et `search_words` (« mots de recherche »), chacune une liste de chaînes UTF-8. Si absent ou vide, Lectura/Cerveau traite le champ comme `[]`; ancien Atlas reste compatible. `pitfalls` donne des confusions ou limites à signaler avec la fiche, sans confirmer ni rejeter la sélection. `search_words` enrichit la recherche plein Atlas et les requêtes utilisateur; il ne remplace ni le titre, ni les déclencheurs, ni la description. Ces champs sont inclus dans l’empreinte Atlas. Leur ajout à l’entrée vectorielle exige une nouvelle valeur `representation`/version d’index et une reconstruction; l’index v2 actuel garde la représentation inchangée.

## Retour Lectura → Cerveau après action

```json
{
  "contract_version": "lectura-brain-v1",
  "request_id": "uuid-local",
  "action": "choose",
  "hologram_id": "PLT-009",
  "shown_proposal_ids": ["PLT-009", "INFO-071"],
  "shown_atlas_sha256": "46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526"
}
```

Valeurs d’`action` : `choose` (ID présent dans Atlas), `none`, `search` (avec `query`, qui peut être n’importe quels mots), `unknown`. Le retour `search` appelle la recherche locale plein Atlas; le choix ultérieur transmet `source: "search"` et l’ID choisi. Le Cerveau rejette un ID inconnu, un choix multiple ou une réponse d’une ancienne empreinte Atlas; Lectura garde la main et peut représenter une erreur comme une absence de propositions, jamais comme un choix. Après `choose`/choix issu de recherche, conserver exactement les IDs ordonnés effectivement montrés afin de calculer les métriques sans recalculer les propositions.

## Format de l’index embarqué

L’enveloppe d’index est `cerveau-atlas-index-v2`, `representation = titre_declencheurs_description`, vecteurs normalisés de 384 dimensions, calculés localement avec `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (ONNX qint8 ARM64). Métadonnées obligatoires : `atlas_sha256`, `model_sha256`, `tokenizer_version`, `tokenizer_sha256`, `representation`, `cards`. Les cartes incluent au minimum `id`, `title`, `vector`; pour rendre l’UI autonome hors ligne, l’artefact de Lectura doit aussi fournir `image_ref`, `what_is_it`, `when_to_use` ou permettre leur lecture locale depuis Atlas. `pitfalls` et `search_words` y sont des listes facultatives (valeur effective `[]` si absentes). `search_words` sert à la recherche lexicale pleine Atlas; les pièges sont des notes d’aide, pas des labels. Empreinte Atlas/index de référence pour ce bundle : `46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526` (650 fiches, 10 domaines, Atlas commit `7916078cd269935f45ae24f01568a7aee1b48257`). Le bundle modèle est MiniLM ONNX qint8 ARM64, modèle SHA `783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672`, tokenizer SHA `2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8`, révision amont `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, licence amont Apache-2.0. Les anciens artefacts E5 `model_qint8_avx512_vnni` ne sont pas compatibles Android ARM et ne doivent pas être employés dans ce bundle. Empreintes et procédure détaillées dans `ANDROID-PHONE-BUNDLE.md`. Un mismatch rend l’index inutilisable; ne jamais servir silencieusement un index périmé.

À chaque démarrage/reprise, Lectura/Cerveau compare l’empreinte du pack réellement installé. Si Atlas change, toutes les propositions/caches liés à l’ancien SHA sont invalidés; l’index compatible est régénéré ou importé depuis le pack signé/versionné. En l’absence de modèle installé ou d’index valide, le parcours Lectura demeure fonctionnel et les propositions sont indisponibles. Aucun téléchargement n’est tenté sans action explicite de la personne. Après l’installation du modèle, un changement Atlas invalide les caches et reconstruit l’index localement hors ligne.

## Apprentissage, corrections et métriques

Chaque événement est conservé dans une base locale persistante sur le téléphone : hash de clé et liaison du request ID sous forme hachée au reçu de proposition SQLite; ni texte source ni contexte brut ne sont journalisés, versions Atlas/modèle/tokenizer, prédiction cachée, IDs ordonnés effectivement montrés, choix humain, source (`suggestions` ou `search`), lien éventuel `corrects_event_id` et horodatage. Les données ne quittent pas l’appareil. La correction ajoute un nouvel événement lié à l’ancien; elle ne détruit pas l’historique. Pour l’apprentissage et les statistiques, seule la dernière version non corrigée de chaque choix est active. L’utilisateur peut corriger autant de fois que nécessaire. Le modèle est réentraîné/mis à jour localement de façon reproductible à partir de ces labels actifs; `none` est une classe apprise. `unknown`, abandon, erreur et simple ouverture ne sont jamais des labels. L’apprentissage n’écrit jamais dans Atlas.

Les métriques de progression comptent, sur les choix actifs d’un hologramme (y compris ceux obtenus par recherche) : (1) le nombre et la proportion où l’ID choisi figurait déjà dans la liste initiale affichée, puis (2) le nombre et la proportion où il était la première proposition. Afficher pour chaque ratio son numérateur et son dénominateur; les choix issus de recherche restent au dénominateur et n’augmentent pas le numérateur s’ils n’étaient pas dans la liste initiale. `none` est appris mais présenté séparément (nombre de cas, sans le compter comme hologramme trouvé dans les propositions); `unknown` et événements corrigés/inactifs sont exclus. Ces métriques mesurent la présence/rang du choix humain, pas la justesse intrinsèque du modèle ni une validation automatique.

## Implémentation de référence et validation native

L’encodeur MiniLM épinglé reste gelé; l’apprentissage utilisateur est un petit perceptron de classement local entraîné à partir des embeddings MiniLM et des choix explicites. Pour chaque carte candidate, le score est le cosinus MiniLM de base plus un score personnalisé linéaire et un biais propres à la carte; le gradient/perceptron est mis à jour après `choose`, `none` ou un choix issu de `search`. `unknown` n’ajoute aucun label. La méthode est déterministe, légère (384 poids par carte candidate), rejouable et ne modifie jamais les poids MiniLM. La prédiction `none` est une classe distincte; elle ne supprime pas les propositions UI.

Critères de validation d’intégration : poids personnalisés/apprentissage et choix survivent au redémarrage; correction append-only suivie d’un rejeu égale l’entraînement depuis zéro sur les labels actifs; `unknown` laisse le modèle bit-à-bit inchangé; `none` l’entraîne; aucune sélection automatique; propositions stables pour la même clé/version; événement et données restent sur appareil; pas de réseau après téléchargement explicitement demandé; Atlas nouveau invalide l’index et le reconstruit localement avec les composants déjà installés. Mesurer séparément téléchargement, indexation froide, inférence froide et latence chaude sur téléphone cible. Les tests natifs doivent valider la parité exacte du tokenizer et les empreintes avant activation.

Les métriques comparent le modèle initial (cosinus MiniLM seul) au classement personnalisé sur des exemples synthétiques ou validés par l’utilisateur, jamais utilisés pendant l’apprentissage. Rapporter les deux résultats Top-1 sur le même jeu avec effectifs et préciser que le petit jeu ne prouve pas une généralisation. Pas de deuxième pilote jouet requis; l’intégration réelle est le test.

## Compatibilité et critères d’acceptation

- JSON UTF-8, champs inconnus ignorés si possible; versions de contrat inconnues refusées sans changer le comportement Lectura.
- Hors ligne après téléchargement explicite du modèle/tokenizer; aucun compte, service d’inférence tiers ni LLM. Les seules requêtes réseau autorisées servent à télécharger les artefacts épinglés, à la demande; aucun texte ni événement utilisateur ne part du téléphone.
- UI propose toutes les actions même si le modèle/index est absent; aucune sélection par défaut.
- Tests : fixture Android/native avec propositions visuelles et textes, `none`, recherche plein catalogue, `unknown` sans mise à jour, absence de sélection, stabilité même entrée/contexte/versions sur redémarrage, invalidation à changement Atlas, performance/mémoire sur appareil Android réel et mode avion.
- La validation Android native du bundle décrit ici reste à effectuer sur l’ABI et le téléphone cible avant activation.

## Bundle Android et persistance du reçu

Le bundle téléphone courant épingle MiniLM ONNX qint8 ARM64 depuis la source officielle Apache-2.0. `download_model` doit être déclenché après confirmation explicite et inclure `model_id`, `model_revision`, `model_sha256`, `tokenizer_sha256`, `atlas_index_sha256` et `confirmed_by_user: true`. Le fichier `android-learning-pilot/assets/atlas-index-650-v1.zip` comprend les 650 fiches et SVG des dix domaines Atlas du commit `7916078cd269935f45ae24f01568a7aee1b48257`; son SHA-256 ZIP est `d8708d668ff17ad17d76a59d6ea02725538874f53073e48153e8db83c1924206`. Les 216 fiches marquées pièges incertains restent incluses et n’empêchent pas le chargement. Voir [`ANDROID-PHONE-BUNDLE.md`](ANDROID-PHONE-BUNDLE.md) pour les dimensions, tailles, hashes et consignes d’intégration.

Le reçu de proposition est persisté dans SQLite; `request_binding` associe le SHA-256 d’un request ID opaque au cache, sans stocker le texte brut. Lectura peut envoyer le feedback après relance avec ce même request ID uniquement si les hashes Atlas/modèle/tokenizer sont encore ceux du reçu. La migration SQLite 1→2 ajoute ce mapping sans effacer l’historique existant.
