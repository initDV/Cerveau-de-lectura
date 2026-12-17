# Recherches — état au 2026-12-17 (mise à jour)

Les notes R1–R7 sont une **revue préliminaire**, pas une qualification indépendante des produits ni un audit juridique. Aucune métrique de modèle ou de dataset n’est déduite de ces notes.

## R1 — Modèles de base : NON TERMINÉ

Candidats nommés dans le cadrage : CamemBERT-base, DistilCamemBERT, FlauBERT-base, multilingual-e5-small, paraphrase-multilingual-MiniLM-L12-v2, distilbert-base-multilingual-cased. Le tableau détaillé des licences exactes, tailles de fichiers publiés, qualité de classification FR et ONNX n’est pas encore établi ; les tailles précédentes ne sont que des ordres de grandeur de paramètres. **Rak doit confirmer sur chaque model card officielle** le propriétaire/checkpoint exact, licence du tokenizer et poids, usages permis, SHA/version, langue, taille après téléchargement et éventuelles restrictions d’entraînement. Le réseau de l’agent vers Hugging Face n’a pas été testé avec une requête réelle (hôte inaccessible selon la politique réseau). Ne pas lancer le notebook avec le placeholder.

**Recommandation provisoire :** comparer 3 candidats seulement après autorisations, sur validation stratifiée/groupée, sans jeu d’or ; ne retenir aucun modèle actuellement.

## R2 — Réduction : PARTIEL

Les techniques et risques sont identifiés : vocabulaire (remappage tokenizer + embedding indispensable), distillation dépendante de données/enseignant, quantification int8 dépendante des ops. Aucun test qualité/taille n’a été réalisé. Le notebook mesure le taux de tokens retirés sur validation et expose un garde-fou ; il ne réalise pas encore le remappage final de vocabulaire/embeddings.

**Recommandation :** établir baseline FP32 puis int8 dynamique; seuil provisoire de non-régression ≤1 point F1 et réduction de taille ≥30 %, à valider expérimentalement.

## R3 — ONNX Runtime : PARTIEL

Audit Lectura : Linux CPU utilise la bibliothèque C ONNX Runtime 1.24.3 (configuration Siwis) ; Android embarque Sherpa-ONNX 2.0.1 sans version ORT/opset exact documenté ; runtime Web non confirmé. Opérateurs nécessaires à un futur juge pas établis. C/C++ Qt pour le cerveau, bundling web, mesures de latence/taille Android restent à prototyper.

**Recommandation :** choisir l’opset seulement après un graphe Lite réel, puis exécuter les 30 vecteurs sur 3 plateformes avec seuils ±0,01 et zone de seuil ±0,02.

## R4 — Petit jeu de données : PRÉLIMINAIRE

Stratégies proposées : split groupé, dédoublonnage, cross-validation seulement dans le développement, calibration par validation distincte, apprentissage actif revu par Rak. Aucun dataset utilisateur ni test de stabilité n’existe encore ; le générateur synthétique ne vaut pas preuve de généralisation.

**Recommandation :** créer le gold de 200 hors entraînement ; premier benchmark non-gold avec 5 folds groupés seulement si les classes disposent d’effectifs suffisants, sinon collecter d’abord.

## R5 — Annotation : PARTIEL

Un outil maison local existe, testé côté HTTP/JSONL ; Label Studio et doccano n’ont pas été audités pour installation locale, licence, mode hors ligne ou import Atlas. L’outil maison ne remplace pas le contrôle humain ni une revue UI de Rak.

**Recommandation :** pilote de 20 cas avec outil maison avant comparaison d’un outil tiers ; valider sauvegarde/restauration et export JSONL.

## R6 — Licences et conformité : NON TERMINÉ / DÉCISION HUMAINE REQUISE

Le code du dépôt propose MIT. Licence du modèle et des données pas arrêtée. Chaque annotation a provenance/licence, data card et séparation gold ; cette structure ne constitue pas une validation juridique. Rak doit confirmer textes vidéos (droits), textes importés/tiers, conditions des fiches Atlas pour les usages et les conditions Anthropic avant entraînement sur des étiquettes Claude.

**Recommandation :** interdire l’usage/entraînement de toute source sans licence écrite/provenance connue ; Rak approuve chaque source et modèle avant inclusion.

## R7 — Explications : PARTIEL

Neuf classes contrôlées, guide de raisons et rappels UI préparés. Occlusion n’est pas implémentée ; aucune validation par Rak n’existe. Le système d’abstention n’a pas encore de raison factuelle provenant du moteur complet, donc un gabarit arbitraire serait dangereux.

**Recommandation :** d’abord enregistrer la cause réelle de chaque filtre/règle et générer un gabarit associé ; tester 100 explications avec Rak, puis évaluer occlusion comme diagnostic séparé.

## Ce que Rak doit confirmer avant le notebook

1. Trois model cards officielles et licences exactes (poids **et** tokenizer), checkpoint+révision, taille et accès Kaggle.
2. Autorisations pour annotations proposées par Claude et textes réels/synthétiques tiers.
3. Source de vérité Atlas et release/versions permises pour entraîner/redistribuer un modèle dérivé.
4. Environnement Kaggle/Colab choisi, GPU/mémoire disponible, et export ONNX exigé par Lectura.
5. Interdiction de jamais intégrer le jeu d’or dans le notebook.
