# Avancement — référence 3.3 et annotation 3.4 (mise à jour)

## Référence 3.3

- Révisé en lecture seule `main` (`04abfea49305c4681ddae8ca8f82fbfa5c595e88`) et `arena/d2229c4f-lectura` (`e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`). Seule la branche de travail possède les cinq classes Java, `ref.py` et les fixtures demandées.
- Commit épinglé : `e563bbbdea5553ec62842a0e1a7b214bffeb1fd4`, écrit dans `docs/PREFLIGHT.md` et `docs/DECISIONS.md`. Le runner refuse tout autre SHA. Les sources et le corpus ne sont pas copiés.
- `make eval LECTURA_REFERENCE_DIR=/tmp/lectura-readonly` exécuté contre le banc complet : 29 cas ; 29/29 sorties identiques à `attendu.json`; 14 identifiants uniques concordants, aucun extra/manquant. Ce n’est **pas** un jeu d’or indépendant, ni une métrique de qualité.

## Annotation 3.4 et candidats

- Interface simplifiée : texte brut → analyse → plan surligné → un champ de texte corrigé ou placements `fiche-id — extrait` → commentaire requis. Plus de menus de décision, raison, contexte ou source à l’écran principal. Import/navigation/ré-annotation sous outils facultatifs repliés ; export JSONL local.
- Atlas lu en lecture seule : `initDV/atlas` au HEAD observé `f7a15fcd74fb4f472ed63bc72be768d9d086791c`. Metadata sources `domains/*/holograms/*.json` (`id`, `title_fr`, `triggers`, …) ; manifestes listent JSON/SVG ; ZIP déterministe `manifest.json` + metadata + SVG, index avec tailles/SHA-256. Outil lit JSON (pas les dessins), accepte dépôt source ou ZIP metadata, plus format Android `fiches.json`.
- Test d’intégration contre la référence figée et 500 fiches Atlas : CPU-040 est proposé quand le TLB et la table de pages sont développés ; INFO-019 non proposé quand il n’est que cité dans un commentaire JavaScript. Le passage CPU-040 dans un fragment HTML seul ne matche pas les déclencheurs TLB. Ces exemples valident le raccord technique, pas la pertinence humaine.
- Interface accessible au navigateur via le serveur de prévisualisation. Capture d’écran et revue ergonomique Rak restent à faire ; aucun navigateur graphique n’est installé dans l’environnement.
- `ref.py` ne prend pas le mode contexte ; les scores automatiques actuels correspondent à son comportement auto même si le champ de contexte est conservé dans l’annotation. L’ajout manuel ne sert qu’à une fiche oubliée.

## Ré-annotation / cohérence

- Création d’horodatages UTC ; tirage aveugle de 20 annotations d’au moins 3 jours ; labels initiaux non exposés au navigateur. À la fin, désaccord d’action, de fiche ou de classe de raison, avec trois sous-taux, dans un fichier distinct `data/reannotations.jsonl`.
- Test avec 20 cas artificiels datés : 2 désaccords/20 (10 %), dont 5 % décision et 5 % fiche. **Ce résultat est un test unitaire fabriqué, pas une mesure sur Rak.** Mesure réelle impossible avant 20 annotations de développement arrivées à maturité.

## Pipeline 3.5 et notebook 3.6 préparés

- `tools/donnees/pipeline.py` valide les champs, détecte/dédoublonne, partitionne train/validation à graine fixe par source si `source_id` est fourni, contrôle fuite par hash et compte les raisons/contextes. `make data` sur pool vide : 0 train, 0 validation, 0 or ; aucun jeu annoté n’existe encore. Cas synthétiques explicitement marqués générables.
- Fichier réservé local `data/gold/or.jsonl` documenté sous `data/gold/README.md`, schéma distinct, ignoré par Git. Il reste à alimenter par Rak (objectif 200) ; l’import dans train échoue.
- Notebook `notebooks/lite_training.ipynb` et instructions Kaggle préparés. Il ne constitue pas un modèle entraîné : checkpoint/licence et tokenizer à confirmer, poids absents, entraînement/export Parité GPU/CPU non exécutés.

## À vérifier / Rak

1. Lancer l’outil avec `--atlas-dir` et `--lectura-root` vers checkouts localement épinglés, puis tester 20–50 cas ; ouvrir ensuite la ré-annotation après ≥3 jours.
2. Ajouter les 200 textes gold dans le fichier local réservé et vérifier les sources/licences sans jamais les placer dans train.
3. Confirmer modèle de base, sa licence/version/poids et l’accès HF/Kaggle avant exécuter le notebook.
