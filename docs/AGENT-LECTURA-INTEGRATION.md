# Handoff agent Lectura — moteur Android local et Atlas 650

Références : [`CONTRAT-LECTURA-ATLAS.md`](CONTRAT-LECTURA-ATLAS.md), [`data/schemas/lectura-brain-v1.schema.json`](../data/schemas/lectura-brain-v1.schema.json), [`ANDROID-PHONE-BUNDLE.md`](ANDROID-PHONE-BUNDLE.md).

## Ressources épinglées

- Modèle MiniLM ONNX qint8 ARM64 officiel, révision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`, Apache-2.0 : [modèle](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42/onnx/model_qint8_arm64.onnx); [tokenizer](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42/tokenizer.json). Empreintes dans `ProcessorMiniLmBundle.kt`. Confirmation avant le seul téléchargement; pas de réseau ensuite.
- Bundle Atlas complet: `android-learning-pilot/assets/atlas-index-650-v1.zip`, source Atlas commit `7916078cd269935f45ae24f01568a7aee1b48257`, 650 fiches, 10 domaines, SVG et textes. ZIP SHA-256 `d8708d668ff17ad17d76a59d6ea02725538874f53073e48153e8db83c1924206`; empreinte canonique index `46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526`. L'utilisateur propriétaire d'Atlas autorise leur usage dans Lectura.
- 216 fiches portent `pitfalls_uncertain=true` selon le rapport source; ce flag n'est pas bloquant. Ne pas exclure ces fiches, ne pas corriger leurs textes sans revue éditoriale.

## Étapes de branchement

1. Ajouter le module `android-learning-pilot/core`; app `minSdk 24`, ABI `arm64-v8a`. Dependencies ORT Android et DJL Tokenizers sont spécifiées dans Gradle.
2. Après action/confirmation explicite de la personne, utiliser `ModelBundleDownloader.downloadOnDemand(context, ProcessorMiniLmBundle.artifacts())`. Aucun téléchargement automatique, aucune donnée utilisateur dans la requête.
3. Décompresser `atlas-index-650-v1.zip` dans l'espace privé de l'application. La disposition est `atlas/index.json` et `atlas/images/<id>.svg`.
4. Charger `OnnxMiniLmTextEmbedder.load(modelPath, tokenizerPath)` une seule fois; garder l'instance pendant le service, calcul hors thread UI.
5. Charger les fiches et créer leur représentation locale avec `ProcessorAtlasIndexLoader.load(File(atlasRoot,"index.json"), atlasRoot, embedder)`. L'empreinte attendue est vérifiée; les 650 SVG ont chacun leur propre SHA-256. L'encodeur passe titre, définition, cas d'usage, domaine, déclencheurs, mots-clés et pièges comme passages.
6. Instancier `LocalLearningStore` et `LocalCerveauEngine` à partir de `Loaded.cards`/`Loaded.atlasSha256`. Recherche sur le catalogue complet; aucune sélection implicite, `selection=null`.
7. Relier toutes les actions humaines : `choose`, recherche puis choix (`source="search"`), `none`, et `unknown`. `none` apprend; `unknown` n'apprend pas. Un request ID opaque stable permet le feedback après relance; aucun texte brut n'est conservé dans la liaison du reçu.
8. Afficher une progression pendant l'indexation initiale. Budget estimatif 2–5 min sur téléphone ARM64 moyen pour calculer 650 vecteurs; c'est une extrapolation d'un test Linux TFLite antérieur, non une mesure de ce modèle sur téléphone. Le loader écrit un cache vectoriel atomique local lié aux hashes Atlas/modèle/tokenizer et le réutilise après redémarrage. Mesurer et ajuster sur l'appareil cible.
9. Tester en mode avion après installation; le modèle, index, recherche et apprentissage doivent rester locaux.

## À tester sur téléphone avant activation

Même si le build Android CI passe, il n'y a pas eu d'essai sur appareil. Tester ABI réelle, chargement des dépendances natives/ONNX, tokenizer id-for-id et pooling, temps et RAM pour le premier index de 650 fiches, recherche/rang, rendu des SVG, stabilité, migration SQLite v1→v2 et feedback après force-stop/relaunch, correction/labels none et unknown, download vérifié/annulé, mode avion, et alignement 16-KiB des bibliothèques natives si Android 15+ cible. L'APK CI est le pilote du dépôt, pas une application Lectura fusionnée/intégrée; Lectura doit encore appeler le core depuis son UI et produire son APK intégrée.
