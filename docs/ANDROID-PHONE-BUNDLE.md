# Bundle Android téléphone — MiniLM ARM64 + Atlas complet

## Modèle (inchangé)

La source retenue est le dépôt officiel [`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), licence déclarée Apache-2.0, révision `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`. L'ONNX `model_qint8_arm64.onnx` (118,412,398 octets, SHA-256 `783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672`) et le tokenizer JSON (9,081,518 octets, SHA-256 `2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8`) sont téléchargés à la demande et conservés en privé. Voir `ProcessorMiniLmBundle.kt` pour les URL épinglées.

Le candidat TFLite tiers NeuroNotes n'est pas utilisé : son dépôt n'indique pas de licence. MiniLM est préférable ici sur le plan opérationnel car un export quantifié ARM64 est fourni officiellement. Cela ne prouve pas une supériorité en qualité face à E5; E5 est spécialisé recherche, mais les artefacts E5 précédemment évalués ciblaient AVX512. Pas de benchmark qualitatif avec des labels Atlas pour départager les deux.

## Index Atlas complet

Le paquet contient toutes les **650 fiches** (10 domaines : 100 + 100 + 100 + 7 domaines de 50), leurs textes, images SVG et métadonnées. Source : [`initDV/atlas`](https://github.com/initDV/atlas), branche `arena/fddc5e6f-atlas`, commit `7916078cd269935f45ae24f01568a7aee1b48257`. L'utilisateur propriétaire d'Atlas autorise l'usage de ses fiches et dessins dans Lectura.

- Index et SVG décompressés : `android-learning-pilot/assets/atlas/`
- ZIP : `android-learning-pilot/assets/atlas-index-650-v1.zip`
- SHA-256 canonique du contenu index : `46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526`
- SHA-256 du fichier `index.json` exact : `8174175cb90d4c5ae41e55ac5866df4baaf374529421a2f02c86593b272d9c0b`
- SHA-256 du ZIP : `d8708d668ff17ad17d76a59d6ea02725538874f53073e48153e8db83c1924206`
- Taille du ZIP : 1,562,169 octets; SVG source total : 6,084,236 octets.

Le générateur `tools/build_android_atlas_bundle.py` refuse toute révision Atlas autre que celle épinglée et vérifie les 650 fiches et les 650 SVG. L'index porte l'ID de domaine, titre, définition, contexte d'usage, déclencheurs, mots de recherche, `pitfalls`, chemin image et SHA-256 image. Il marque aussi les 216 fiches signalées comme ayant un piège à préciser (`pitfalls_uncertain=true`) dans le rapport du commit source; cette incertitude est informative et **ne bloque ni génération, ni chargement, ni propositions**. Les pièges restent tels que publiés par Atlas, sans réécriture.

## Temps de préparation prévu

La fabrication des fichiers bundle sur runner a été très courte (la génération source est déterministe; 650 SVG totalisent environ 6.1 MB et le ZIP 1.56 MB). Le travail plus long est l'encodage des 650 textes en embeddings après le téléchargement du modèle.

Ordre de grandeur de planification : environ **2 minutes**, avec une marge opérationnelle de **2 à 5 minutes** sur un téléphone ARM64 moyen pour le premier calcul des embeddings. Cette estimation extrapole un précédent test synthétique de 91 phrases (15.9 s sur runner Linux TFLite, soit ~114 s pour 650); ce n'est ni une mesure de ce nouvel ONNX, ni une mesure téléphone. Prévoir davantage sur un appareil d'entrée de gamme. L'agent doit mesurer le temps réel sur le téléphone et montrer une progression pendant l'indexation. Le loader ajoute désormais un cache vectoriel atomique privé, identifié par hashes Atlas/modèle/tokenizer; les lancements suivants le réutilisent et n'indexent de nouveau que si une empreinte change ou si le cache est invalide.

## Branchement agent Lectura

1. Importer `android-learning-pilot/core` et utiliser `minSdk 24`, ABI `arm64-v8a`, dépendances ONNX Runtime Android + DJL HF Tokenizers déclarées par le module.
2. Après confirmation explicite, appeler `ModelBundleDownloader.downloadOnDemand(context, ProcessorMiniLmBundle.artifacts())`. Ne pas déclencher au démarrage; vérifier les hashes/HTTPS déjà configurés.
3. Décompresser le paquet local dans le stockage privé de Lectura. `atlas/index.json` et les images se trouvent sous le dossier racine `atlas/`.
4. Charger `OnnxMiniLmTextEmbedder.load(modelFile, tokenizerFile)` une seule fois. Appeler `ProcessorAtlasIndexLoader.load(File(atlasRoot,"index.json"), atlasRoot, embedder)` : vérification des 10 domaines, 650 IDs, empreintes d'images et création sur appareil des vecteurs 384D à partir des textes.
5. Instancier `LocalLearningStore` et `LocalCerveauEngine` avec les fiches chargées et l'empreinte renvoyée. Les recherches parcourent les 650 fiches. Relier propositions, choix et corrections à l'UI Lectura, sans présélection (`selection = null`).
6. Réutiliser un request ID opaque pour enregistrer le choix après un redémarrage. `none` apprend; `unknown` est enregistré sans apprendre; un résultat choisi depuis la recherche est un feedback `search`.
7. Une fois modèle et index construits, tester en mode avion : aucune requête d'inférence ne doit sortir du téléphone.

## Ce qui reste à valider

Le commit précédent a déjà corrigé minSdk à 24 et fait réussir la compilation Android CI; la présente mise à jour à 650 fiches doit repasser dans ce workflow. Aucun téléphone cible n'est disponible ici. Il reste à tester sur téléphone ARM64 : chargement du graphe ONNX et des natives, token IDs/parité tokenizer, pooling/normalisation, chargement et recherche sur 650 fiches, progress UI et durée d'indexation, consommation mémoire, SVG, fermeture forcée puis feedback via SQLite, migration SQLite v1→v2, téléchargement interrompu/hash erroné, mode avion et alignement 16-KiB des `.so` sur Android 15+.
