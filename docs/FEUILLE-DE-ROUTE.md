# Cerveau de Lectura — feuille de route v1

**Plan du 17 décembre 2026.** Ce document transcrit la vision et les engagements de la partie A fournie par Rak. Les objectifs chiffrés ci-dessous sont des cibles, pas des résultats mesurés.

## Vision et périmètre

Construire un cerveau local qui lit un texte comme un monteur humain : décider, pour chaque passage, s’il faut afficher un hologramme (OLO), choisir une fiche de l’Atlas ou s’abstenir, et expliquer la décision. PC, Android et Web ; fonctionnement hors ligne ; modèle téléchargeable à la demande ; amélioration par les corrections. La v1.0 ne réécrit pas librement, ne raisonne pas généralement et ne traite que le français. La réécriture assistée est reportée à une éventuelle v1.1 Plus.

## Promesse v1.0

1. Placer ou s’abstenir selon le contexte, y compris pour les mots piégeux.
2. Choisir une fiche parmi les candidats de l’Atlas.
3. Expliquer placements et abstentions en français (« Pourquoi pas ici ? »).
4. Reconstruire le texte sans changer un mot ni leur ordre.
5. Apprendre des forçages/blocages par réentraînement périodique.
6. Rester rapide, hors ligne et prévisible.

## Principes

Mesurable par scripts reproductibles ; reproductible (graines, configurations et versions figées) ; explicable ; sûr (priorité aux interventions manuelles, aucune fiche inventée) ; un contrat commun aux trois plateformes ; distribution versionnée, avec notes, fiches modèle/données et licences.

## Architecture

Six étages séparément testables : préparation du texte et offsets ; segmentation en phrases/fenêtres avec temps de parole ; génération large des candidats depuis accroches/synonymes Atlas ; juge neuronal à trois têtes (placement, fiche, classe de raison) ; sélection de mise en scène (espacement, quotas, répétition, conflits) ; application en dernier des décisions utilisateur. Modèle Standard visé : 40–120 Mo ; modèle Plus (300 Mo+) ultérieur ; téléchargement à la demande, ONNX int8 envisagé, compatibilité Android à confirmer.

## Données

Cible 1 500–3 000 textes annotés, environ 30 % d’abstentions, pièges inclus. Jeu d’or : 200 textes annotés par Rak, gelés et exclus de l’entraînement et du réglage. JSONL avec texte, mode, candidats, décision, raison, source, annotateur et date. Priorité aux corrections de Rak, puis suggestions relues une à une, textes réels autorisés, enfin synthétiques explicitement marqués. Pas de textes protégés copiés ni de données personnelles ; licence de chaque source ; aucune fuite entre partitions.

## Évaluation et cibles à confirmer

Référence : planificateur Lectura actuel mesuré sur le jeu d’or. Mesurer précision/rappel/F1 de placement, faux positifs sur pièges (BANAL, Android, triste, table, page…), exactitude de fiche, explications validées par Rak sur 100, latence, taille et parité.

Cibles proposées : +15 points F1 sur référence ; moitié moins de faux positifs sur pièges ; ≥90 % de bonnes fiches parmi placements corrects ; ≥85 % d’explications approuvées ; 1 000 mots en ≤2 s PC / ≤6 s téléphone milieu de gamme ; ≥99 % de décisions identiques entre plateformes. Aucun chiffre ne sera déclaré atteint sans mesure reproductible.

## Jalons

M0 Fondations (3–4 j) ; M1 données (continu, 3–4 sem) ; M2 référence/banc (1 sem) ; M3 juge v0 (1–2 sem) ; M4 raisons (2 sem) ; M5 préparation (1–2 sem) ; M6 distribution/intégration (2–3 sem) ; M7 bêta et 1.0 (1–2 sem). Total indicatif : 2–3 mois, dépendant de l’annotation.

## Livraison et risques

Démo CLI `cerveau analyser`, rapport HTML comparatif, fiches modèle/données et résultats reproductibles. Risques : peu d’exemples (prioriser corrections/pièges), entraînement lourd (notebooks Kaggle et tests CPU), différences de plateformes (vecteurs communs et bande de seuil), licences (vérification humaine obligatoire), taille/vitesse (pruning, quantification, Lite), promesse excessive (pas de réécriture v1).

Rak annote, valide licences, entraîne sur Kaggle/Colab et teste ses appareils. L’agent construit code/tests/outils/docs/CI. Claude aide à proposer et relire des exemples.

## Définition de terminé

Tous les objectifs mesurés par scripts reproductibles ; tests et vecteurs communs verts ; fiches modèle/données, licences et notes publiées ; release vérifiée SHA-256 et installée sur Lectura PC/Android ; aucune fonction annoncée laissée « à vérifier ».
