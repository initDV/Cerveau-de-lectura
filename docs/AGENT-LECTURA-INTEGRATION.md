# Handoff agent Lectura — moteur Android local

**Contrat normatif :** [`CONTRAT-LECTURA-ATLAS.md`](CONTRAT-LECTURA-ATLAS.md) et [`data/schemas/lectura-brain-v1.schema.json`](../data/schemas/lectura-brain-v1.schema.json). Dossier complet et limites du modèle/index : [`ANDROID-PHONE-BUNDLE.md`](ANDROID-PHONE-BUNDLE.md).

## Modèle à utiliser

- Source officielle : [`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), licence Apache-2.0 déclarée par sa fiche amont, révision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`.
- Employer `onnx/model_qint8_arm64.onnx` et `tokenizer.json` épinglés dans `ProcessorMiniLmBundle.kt`. Vérifier leurs SHA-256 par `ModelBundleDownloader`; confirmation humaine obligatoire au premier téléchargement. Les poids ne sont pas inclus dans Git; l'inférence est locale après téléchargement.
- Le TFLite précédemment proposé par `blvcknwh1te/NeuroNotes-models` n'est pas retenu : le dépôt de conversion ne déclare pas de licence. Ne pas le copier ni le charger.
- MiniLM est ici le choix pratique du fait de son export ARM64 officiel. Il n'a pas été démontré meilleur qu'E5 sur la qualité de classement Atlas. E5 a l'avantage d'un entraînement explicitement retrieval, mais les artefacts E5 anciennement testés visaient AVX512 et ne sont pas ceux de ce paquet mobile.

## Assemblage du moteur

1. Intégrer `android-learning-pilot/core` et conserver l'ABI `arm64-v8a`. Ses dépendances sont déclarées dans Gradle : ONNX Runtime Android et DJL HF Tokenizers natif. Garder les dépendances versionnées.
2. L'écran d'installation décrit source, licence, révision, tailles et empreintes et lance `ModelBundleDownloader.downloadOnDemand(context, ProcessorMiniLmBundle.artifacts())` uniquement après appui explicite; aucun réseau au démarrage.
3. Charger le modèle/tokenizer depuis le répertoire privé retourné par le téléchargeur : `OnnxMiniLmTextEmbedder.load(modelPath, tokenizerPath)`. Instancier une seule fois; exécuter les appels lourds hors thread UI et fermer proprement au teardown.
4. Lire `android-learning-pilot/assets/processor-index-v1.zip`. Il contient `processor/index.json` et les 100 images SVG. Charger `ProcessorAtlasIndexLoader.load(indexFile, imageDirectory, embedder)`: vérification de la source, du nombre de fiches, des IDs et du SHA de chaque image; création locale des vecteurs 384D des textes de fiches.
5. Créer le magasin SQLite en répertoire interne de l'app, instancier `LocalCerveauEngine` avec les 100 `AtlasCard`, leur empreinte d'index et la révision tokenizer/modèle. Réutiliser un embedder vivant au lieu de recharger les poids.
6. Maintenir l'UI et l'autorité de sélection dans Lectura. La proposition ne choisit jamais (`selection = null`). Envoyer feedback seulement après choix explicite. `none` est un label appris; `unknown` est enregistré mais n'apprend pas. Les choix trouvés par recherche entière sont appris comme source `search`.
7. Garder un `request_id` opaque et stable pendant la durée du choix. L'association persistante est conservée sous hash du request ID; après fermeture puis relance, `feedback(requestId, ...)` retrouve désormais le reçu local, sous réserve que les empreintes Atlas/modèle/tokenizer correspondent. Ne jamais mettre le texte ou un identifiant de compte dans le request ID.
8. Les données utilisateur ne quittent jamais l'appareil. Aucun serveur, service cloud, logging de texte ni fallback réseau d'inférence. Après téléchargement et construction de l'index, le tout fonctionne hors ligne.

## Références de paquet

- Source fiches: dépôt `initDV/atlas`, commit `657c75136f4415d654934968552e0cf03b4e551f`, domaine `001-processeur`.
- Empreinte de l'index canonique: `1b596971797c18a42cf3f40fdbe7c7aa2b183c56b6c332d685fb2f28f8abfe27`.
- ZIP du paquet Atlas dans ce dépôt: `android-learning-pilot/assets/processor-index-v1.zip`, SHA-256 `4bbaf8a0dc959e17d7f374d1e4acf350e7bc39fc9c0845f57e1cfa237576491f`.
- Le dépôt Atlas ne publie pas de licence détectable (`license: null`, pas de `LICENSE` à ce commit). L'utilisateur propriétaire a autorisé l'usage de ces fiches et dessins dans Lectura; conserver l'attribution et le commit source.

## À tester avant activation sur téléphone

Le présent ajout n'a pas encore passé de build Android CI. Avant de l'activer, valider : résolution des natives DJL/ORT et build APK; ARM64 réel; parsing tokenizer exact contre la référence Python; formes/tensors ONNX et pooling; 100 fiches/images; migration SQLite v1→v2; feedback après force-stop/relaunch; corrections append-only; téléchargements incomplets/hash invalides; mode avion après installation; latence froide/chaude et mémoire; alignement 16-KiB des `.so` sur les téléphones concernés. La smoke test antérieure en CI portait sur un TFLite différent et ne constitue pas une validation du présent ONNX.

Les fichiers de ce module sont une intégration de bibliothèque et ne suffisent pas à eux seuls à livrer une application Lectura installable; l'agent Lectura doit les brancher au cycle UI/activité et fournir un APK signé/testable.
