# Instructions à l’agent Lectura — intégration Cerveau v1

**Référence normative :** [`CONTRAT-LECTURA-ATLAS.md`](CONTRAT-LECTURA-ATLAS.md) et [`data/schemas/lectura-brain-v1.schema.json`](../data/schemas/lectura-brain-v1.schema.json). Le vieux `INTERFACE-LECTURA.md` est retiré. Cette intégration ne déclenche pas un placement et ne remplace pas le choix humain.

## 1. Séparer ports et adaptateurs

- Garder toute l’UI et la sélection dans Lectura. Le Cerveau est une bibliothèque locale Android; ne démarrer ni serveur réseau localhost ni service cloud.
- Fournir au Cerveau une interface `TextEmbedder` locale de Lectura qui encode `query: <texte + contexte>` avec le tokenizer réellement associé au modèle et renvoie un vecteur float normalisé de dimension 384. La recherche de fiches encode `passage: <titre + déclencheurs + description>` avec le même encodeur.
- Le moteur `PersonalRanker.kt` est le cœur de classement personnalisable : baseline cosine E5 + vecteurs de préférence en ligne. Le modèle E5 est gelé; seules les préférences per-user sont apprises. Ne pas inventer de tokenizer Kotlin ni réutiliser une exportation tokenizer incompatible.
- Si Lectura ne peut pas fournir un encodeur Android dont l’empreinte/tokenizer sont vérifiés et paritaires, laisser le Cerveau désactivé et signaler le blocage. Ne pas intégrer en ARM le fichier `model_qint8_avx512_vnni.onnx` (spécifique AVX512); le SHA de ce fichier dans les anciens docs décrit les expériences desktop, pas un paquet Android validé.

## 2. Télécharger uniquement à la demande

Afficher taille, révision, SHA-256 et source officielle, puis demander confirmation via bouton explicite. Télécharger le modèle/tokenizer dans un fichier temporaire, vérifier SHA-256, installer par renommage atomique et ne jamais envoyer phrase/contexte/choix. Ne pas télécharger automatiquement en démarrage. Réutiliser de préférence le modèle mobile déjà embarqué par Lectura; si le contrat exige un paquet séparé, obtenir une variante ONNX/TFLite valide sur l’ABI des téléphones cibles et épingler ses empreintes avant de coder son téléchargeur. Après installation, toutes les opérations sont locales/hors ligne.

## 3. Charger les fiches Atlas

À chaque ouverture/reprise, calculer/valider le SHA du contenu Atlas complet selon la règle de `CONCEPTION-INDEX-ATLAS.md`. L’index v2 contient les vecteurs de passage, IDs et titre. Depuis le pack local, associer à chaque ID son image, nom, définition, exemple, déclencheurs, description, `pitfalls` et `search_words`. Champs optionnels absents = liste vide. Les images utilisent des URI/ressources locales uniquement. La recherche `search_words` parcourt toutes les fiches Atlas, jamais seulement le Top-N.

Un changement SHA invalide cache et index; les reconstruire hors ligne si le modèle/tokenizer est déjà installé. Sinon, afficher « propositions indisponibles » et le bouton de téléchargement explicite; conserver le parcours Lectura normal. Ne jamais utiliser une ancienne liste comme si elle était courante.

## 4. Cycle de proposition et apprentissage

1. Créer une clé stable depuis texte, contexte ordonné, locale, SHA Atlas, SHA modèle/tokenizer et representation. Persister les propositions ordonnées et leur contenu visuel affiché sous cette clé pour garder le lendemain le même ordre. La clé stockée est un hash; protéger le cache dans l’espace privé de l’app.
2. Calculer baseline cosine et score personnalisé en silence. Retourner les N cartes proposées; toujours `selection = null`. Le `silentPrediction` du moteur n’est jamais montré dans le flux de lecture.
3. Sur `choose`, apprendre l’ID choisi; sur `none`, apprendre la classe spéciale `none`; sur un choix issu de `search`, apprendre l’ID trouvé. Sur `unknown`, n’appeler aucune mise à jour du ranker.
4. Journaliser localement tous les choix y compris `unknown`, les événements de correction, versions, vecteurs de requête et IDs effectivement affichés. Ne pas conserver ou logger le texte brut dans le journal d’apprentissage. Pour corriger, ajouter un événement lié à l’ancien, reconstruire les poids à partir des seuls labels actifs et préserver l’historique.
5. Ne pas faire disparaître les propositions même si `none` est la prédiction cachée. Aucun choix implicite, maximum un choix humain par passage.

## 5. Métriques et explication

Maintenir hors flux lecture les dénominateurs/numerateurs de choix humains d’hologramme présent dans les propositions initiales et classé premier. Les choix issus de recherche comptent au dénominateur, mais pas aux numérateurs s’ils étaient absents de la liste initiale. `none` est affiché séparément; `unknown` et événements corrigés inactifs sont exclus. La prédiction interne avant le choix et la liste ordonnée effectivement montrée doivent être persistées pour calculer les métriques exactes; ne pas recalculer rétroactivement.

## 6. Critères à tester avant activation

- Valider toutes les formes d’échange contre le JSON Schema; tests `choose`, `none`, `search`, `unknown`, correction et ID erroné.
- Vérifier qu’`unknown` laisse les paramètres identiques; `none` et choix explicites modifient le ranker; la correction rejouée est identique à un modèle reconstruit de zéro.
- Fermer/relancer, mode avion, nouvel Atlas, SHA incorrect, modèle absent, download annulé/incomplet et absence d’Internet.
- Comparer IDs exacts du tokenizer aux vecteurs de référence disponibles; modèle/topologie doit être testé sur ABI Android réelle. Mesurer téléchargement, indexation froide, première inférence et inférences chaudes sur appareils cibles.
- Accès Android aux poids et historique uniquement via stockage privé. Aucun texte, choix ou hash d’utilisateur ne sort du téléphone.

## Artefacts Kotlin disponibles dans ce dépôt

Le module `android-learning-pilot/core` expose `LocalTextEmbedder`, `PersonalRanker`, `LocalLearningStore`, `ModelBundleDownloader`, `AtlasCard` et `searchAtlas`. `PersonalRanker` apprend sur les vecteurs et garde l’E5 de base gelé; `LocalLearningStore` conserve l’historique SQLite sur l’appareil sans texte brut et rejoue les labels actifs pour le triplet Atlas/modèle/tokenizer courant; `ModelBundleDownloader.downloadOnDemand` ne se lance que si l’UI l’appelle explicitement et vérifie SHA/HTTPS avant d’installer un bundle privé. Le module compile/teste via le workflow Android Cerveau core et produit `core-release.aar`.

**Pas encore prêt à déclarer intégré/production :** Lectura doit implémenter `LocalTextEmbedder` avec un encodeur/tokenizer Android réellement compatible et testé; fournir un manifeste modèle Android épinglé (l’ancien ONNX AVX512 est explicitement à ne pas employer), charger localement l’index/image pack Atlas et créer les embeddings titre+déclencheurs+description, appeler le module depuis son UI, persister le cache de propositions pour stabilité même après redémarrage sans nouveau choix, afficher les contrôles de téléchargement et métriques hors flux lecture, puis mesurer sur téléphone cible. En attendant ces points, ne pas annoncer d’inférence Atlas end-to-end ni activer l’option Lectura.
