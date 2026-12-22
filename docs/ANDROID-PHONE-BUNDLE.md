# Bundle Android téléphone — MiniLM ARM64 + Atlas Processeur

## Décision modèle et provenance

Le candidat MiniLM proposé initialement par `blvcknwh1te/NeuroNotes-models` est un export tiers TFLite de `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`. Le dépôt de conversion ne déclare pas de licence (aucun `LICENSE` détecté); **nous ne copions donc pas ce binaire tiers**.

À la place, cette intégration épingle les artefacts dans le dépôt officiel `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, dont la fiche de modèle déclare Apache-2.0. Le dépôt officiel expose `onnx/model_qint8_arm64.onnx`, modèle INT8 explicitement exporté pour ARM64, ainsi que `tokenizer.json` dans le même commit. On utilise ces sources amont uniquement; le téléchargement est explicite, vérifié par SHA-256 et stocké en privé. Le modèle n'est pas commité dans Git.

MiniLM n'est **pas établi comme meilleur qu'E5 en qualité de recherche**. E5 est spécifiquement présenté comme modèle d'embeddings de recherche multilingue, avec préfixes `query:`/`passage:`; sa variante précédemment retenue pour les tests était AVX512, donc inadaptée au mobile ARM. MiniLM est le choix opérationnel pour ce bundle car l'amont fournit une quantification ARM64 et une licence Apache-2.0 vérifiée. Aucun benchmark étiqueté Atlas, parité Android ni comparaison qualité sur les 100 fiches ne permet encore d'affirmer sa supériorité. Il ne faut pas annoncer « MiniLM meilleur qu'E5 ».

| Élément | Valeur épinglée |
|---|---|
| Modèle | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Révision | `e8f8c211226b894fcb81acc59f3b34ba3efd5f42` |
| Licence amont | Apache-2.0 |
| ONNX ARM64 INT8 | [model_qint8_arm64.onnx](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42/onnx/model_qint8_arm64.onnx) |
| Taille ONNX | 118,412,398 octets |
| SHA-256 ONNX | `783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672` |
| Tokenizer | [tokenizer.json](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42/tokenizer.json) |
| Taille tokenizer | 9,081,518 octets |
| SHA-256 tokenizer | `2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8` |
| Empreinte index de passage | `1b596971797c18a42cf3f40fdbe7c7aa2b183c56b6c332d685fb2f28f8abfe27` |

Les sorties de l'encodeur sont des vecteurs 384D normalisés. `ProcessorAtlasIndexLoader` encode sur le téléphone les champs titre, définition, contexte d'usage, déclencheurs, termes de recherche et précautions. Aucun vecteur d'embedding opaque n'est livré, ce qui évite les mélanges entre modèles/tokenizers : ils sont bâtis après le téléchargement explicite du modèle et l'index reste reconstructible hors ligne.

## 100 fiches Atlas

Source demandée : `initDV/atlas`, commit `657c75136f4415d654934968552e0cf03b4e551f`, domaine processeur. Le dossier `android-learning-pilot/assets/processor/` contient l'index JSON, le texte de chaque fiche et les 100 SVG correspondants. Le ZIP reproductible livré dans le dépôt est `android-learning-pilot/assets/processor-index-v1.zip`.

- SHA-256 du contenu canonique de l'index : `1b596971797c18a42cf3f40fdbe7c7aa2b183c56b6c332d685fb2f28f8abfe27`
- SHA-256 du ZIP : `4bbaf8a0dc959e17d7f374d1e4acf350e7bc39fc9c0845f57e1cfa237576491f`
- SHA-256 du fichier JSON exact : `6b7bebd428f0bbe4c4814819a049b86d84648c14e001ff58793056d8e5f1351b`
- 100 IDs uniques, texte non vide et hash individuel pour chaque SVG. Le loader rejette le mauvais commit, un nombre de cartes différent, les IDs dupliqués, les chemins image hors format et les empreintes SVG erronées.

Le dépôt Atlas ne fournit pas de champ de licence GitHub (`license: null`) ni de fichier `LICENSE` au commit indiqué. Pour ce projet, l'utilisateur propriétaire d'Atlas a expressément autorisé l'utilisation de ses fiches et dessins dans Lectura. L'index conserve l'attribution, l'URL et le SHA du commit source. Cela ne change pas la licence Apache séparée des poids MiniLM.

## Choix persistants / apprentissage

Le magasin SQLite passe en version 2. Il ajoute `request_binding`, qui associe un hash SHA-256 du request ID (pas le texte source) au cache proposition persistant. Le moteur peut ainsi retrouver après redémarrage le vecteur de requête et l'ordre affiché via l'ID opaque, puis enregistrer le feedback. Les labels et corrections restent dans l'historique local; `unknown` n'entraîne pas, `none` entraîne une classe dédiée.

Pour reprendre une proposition après relance, Lectura doit renvoyer le même `request_id` à `feedback()`. Le request ID est opaque et ne doit contenir ni phrase ni donnée de compte. L'empreinte Atlas/poids/tokenizer doit correspondre exactement; tout mismatch refuse le feedback au lieu d'utiliser un reçu périmé.

## Instructions agent Lectura

1. Ajouter le module `android-learning-pilot/core` et les dépendances ONNX Runtime Android 1.22.0 + DJL Hugging Face Tokenizers 0.34.0 / tokenizer-native 0.33.0; empaqueter l'ABI `arm64-v8a`.
2. Sur demande explicite (confirmation UI), appeler `ModelBundleDownloader.downloadOnDemand(context, ProcessorMiniLmBundle.artifacts())`. Afficher source, révision, licence, tailles et hashes avant de télécharger. Ne pas télécharger au démarrage.
3. Une fois téléchargé, extraire l'index JSON/SVG du ZIP local, charger `OnnxMiniLmTextEmbedder`, puis `ProcessorAtlasIndexLoader.load(indexFile, imageDir, embedder)`. Garder l'embedder vivant (l'initialisation ONNX/tokenizer est coûteuse); fermer dans le cycle de vie du service.
4. Créer `LocalLearningStore` en stockage privé, instancier `LocalCerveauEngine(embedder, store, loaded.cards, loaded.atlasSha256, ProcessorMiniLmBundle.REVISION)`. Relayer propositions et feedback à la UI Lectura; aucune présélection, `selection=null`, recherche sur les 100 fiches et choix humain seulement.
5. Ne jamais envoyer le texte, contexte, choix, événements ou vecteurs vers Internet. Réseau autorisé uniquement pour le téléchargement explicite des deux fichiers pinés; ensuite tester en mode avion.
6. Ne pas remplacer le modèle par l'ancien `model_qint8_avx512_vnni.onnx` E5. Ne pas réutiliser le binaire tiers NeuroNotes sans licence claire.

## Vérifications et limites

Vérifications déjà réalisées au dépôt source : modèle et tokenizer amont ont une révision/tailles/SHA vérifiés par l'API Hub; version MiniLM de base marquée Apache-2.0; index contient 100 fiches du commit demandé et les SVG hashés; code du loader / embedder / binding persistant ajouté. Le test CPU synthétique précédent du dépôt tiers TFLite a passé mais **ne valide pas** le présent ONNX ARM64 (différent artefact). Aucun APK nouveau n'a encore été construit après ces changements; aucun appareil n'a été testé.

À exécuter dans CI puis sur téléphone ARM64 : résolution et packaging des dépendances natives DJL/ORT, chargement du graphe (noms/types/formes d'entrées/sorties), token IDs vs référence Python exacte, pooling et normalisation, score/recherche sur les 100 fiches, persistance après vraie fermeture/relance du processus, migration SQLite version 1→2, download vérifié et reprise/annulation, latence et mémoire, et mode avion. Contrôler aussi l'alignement 16-KiB des `.so` natives sur appareils Android 15+ ciblés. Tant que ces essais ne passent pas, ne pas déclarer prêt pour installation terrain.
