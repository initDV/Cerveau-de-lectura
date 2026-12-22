# Mission de l’agent — Cerveau de Lectura

Mission reçue le 17 décembre 2026. Le texte source complet est la partie B du brief de Rak dans la conversation ; ce fichier en conserve les exigences opérationnelles et le découpage d’acceptation.

## Règles

Travailler sans poser de questions ; ambiguïtés tranchées simplement et sûrement, consignées dans `docs/DECISIONS.md` avec date. Environnement sans GPU, entraînement/compilation lourds et réseau limité ; tester l’accessibilité de Hugging Face, ne pas la supposer. Rak fera les entraînements lourds sur Kaggle/Colab ; fournir notebooks à instructions courtes et preuve CPU. Petits changements testés avant commit. Aucun secret, donnée personnelle, texte protégé, poids ou fichier >50 Mo dans Git. Pas de métrique inventée. Ne jamais modifier Lectura : lecture seule. Avancer sur les tâches indépendantes durant l’annotation.

## Préflight et recherches

Rédiger `docs/PREFLIGHT.md` : dépôt/branche/contenu/licence ; versions Python/pip, essais dépendances, réseau HF, disque ; audit en lecture seule de Lectura ; extraire contrat, pièges, modes et décisions ; confirmer les runtimes ONNX par plateforme/opérateurs ; taille application et marge sous 500 Mo. Rédiger `docs/RECHERCHE.md`, daté et sourcé : R1 modèles français ; R2 réduction ; R3 ONNX Android/C++/Web ; R4 évaluation petit jeu ; R5 annotation locale ; R6 licences ; R7 explications/occlusion. Chaque recherche recommande une option chiffrée et liste les vérifications navigateur nécessaires.

## Construction et acceptations

1. **Fondations** : README, licence, changelog, contribution, sécurité, docs, paquets Python, outils, données, modèles sans poids, notebooks, tests, CI ; Python ≥3.10, pyproject, ruff, pytest, pre-commit, Makefile. CI verte.
2. **Contrat v1** : JSON versionné entrée/sortie, placements, abstentions motivées, conflits, version/signature ; 30 vecteurs ; parité scores ±0,01 et décisions identiques hors bande ±0,02 du seuil.
3. **Référence** : encapsuler `ref.py`/planificateur, 50 textes provisoires incluant pièges, métriques reproductibles par `make eval`.
4. **Annotation** : outil web local hors ligne via `cerveau annoter`, accept/refus/correction/raison, export JSONL, autosauvegarde, raccourcis, import, progression ; tests, capture, guide de 10 lignes.
5. **Données** : validation, dédoublonnage, partition graine fixe, fuite, équilibre, carte de données et synthétiques étiquetés ; `make data` reproductible.
6. **Modèle** : notebooks Kaggle préparation/pruning, entraînement (YAML, graines, journal, reprise), évaluation, ONNX, int8, parité ; têtes seules puis dégel partiel, pondération et calibration. Tester chaîne CPU.
7. **Raisons** : classes simples mention, récemment montré, trop proche, hors contexte, accroche faible, ambiguïté, blocage, conflit de forçage, quota ; gabarits français fidèles ; commande `cerveau pourquoi`; toutes abstentions motivées, validation Rak.
8. **Préparation** : règles sans réécriture, offsets, aperçu/diff ; mêmes mots et ordre, idempotence ; preuve sur 500 textes.
9. **Sélection/application** : temps, quotas, répétition, conflits ; forcer avant bloquer, récent avant ancien, toutes occurrences examinées ; signature inclut version. Tests inspirés de Lectura.
10. **Distribution** : manifeste version/tailles/SHA-256/version Lectura/licence, installation différée/reprise/vérification, release test et fiches.
11. **Intégration** : exemples Qt/C++ ONNX, Java Android, JS Web, tokenizer/prétraitement partagés et vecteurs à ajouter.
12. **Démo** : CLI, rapport HTML comparatif et documentation ; démo reproductible.

## Qualité et ordre

Docs françaises, code typé/lisible/testé, changelog à chaque changement, aucune régression du jeu d’or. Jamais entraîner/régler sur le jeu d’or, dépendre d’un service à l’exécution (hors téléchargement du modèle), donner une explication incohérente ou contourner les décisions manuelles. Ordre : préflight, recherches, 1–5 ; Rak annote ; 6–7 ; en parallèle avancer 8–11 ; puis 12. Rapports de jalon ≤20 lignes : preuves/tests, vérifications manuelles, métriques, blocages/choix, actions exactes de Rak.
