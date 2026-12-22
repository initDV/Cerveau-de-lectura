# Essai Android natif — apprentissage local (prototype)

Cette mini-app vérifie uniquement qu’un modèle en ligne peut apprendre d’un choix sur téléphone, persister hors ligne et rejouer ses exemples après correction. Ce n’est pas le modèle de production, ne contient pas les vrais hologrammes Atlas et n’utilise aucune phrase d’utilisateur.

## Ce que l’app teste

- Perceptron multiclasses minuscule, entièrement Kotlin, trois classes (`Hologramme fictif A`, `Hologramme fictif B`, `Aucun`) et trois entrées synthétiques S-01..S-03.
- Les boutons de choix apprennent localement; `Je ne sais pas` n’entraîne pas le modèle.
- Historique local conservé dans les préférences privées de l’application. Une correction marque l’ancien label inactif et rejoue les labels actifs.
- Ordre des deux propositions synthétiques enregistré au moment de l’affichage. Le résultat copié indique si le choix était proposé et s’il était premier, avant l’apprentissage de cet événement.
- Pas de permission `INTERNET`, SDK d’inférence, LLM, image Atlas, compte ni service tiers. Le mot « modèle » désigne ici uniquement ce perceptron de démonstration.

## Construire / télécharger

GitHub Actions construit l’APK Debug et publie l’artefact `cerveau-learning-pilot-debug-apk` pour 30 jours :

1. Ouvrir l’onglet **Actions** du dépôt, puis le workflow **Android learning pilot**.
2. Ouvrir la dernière exécution verte de la branche de travail.
3. Dans **Artifacts**, télécharger `cerveau-learning-pilot-debug-apk` et dézipper `app-debug.apk`.
4. Transférer l’APK sur le téléphone Android, l’installer (autoriser l’installation depuis cette source si Android le demande), puis activer le mode avion.

L’APK de test est non signé pour distribution publique (signature debug); Android peut demander une confirmation. N’installez pas un APK provenant d’une exécution qui n’est pas verte.

## Petit essai (aucune vraie phrase)

1. Ouvrir **Essai apprentissage Cerveau**. L’écran ne montre que des codes `S-01` à `S-03` et des hologrammes fictifs.
2. Sur S-01, noter l’ordre A/B, choisir **Hologramme fictif B**, puis appuyer sur **Répéter ce même cas**. Vérifier que la prédiction/ordre change vers B.
3. Appuyer sur **Je ne sais pas**, répéter S-01 et confirmer que cette action seule n’a pas changé le modèle.
4. Fermer complètement l’application, la rouvrir en mode avion : l’apprentissage et l’historique doivent être encore là.
5. Appuyer sur **Corriger un choix précédent**, corriger le choix B de S-01 vers A, puis vérifier que le modèle est rejoué avec la correction.
6. Appuyer sur **Copier le résultat du test** et coller le texte copié dans votre réponse. Il ne contient pas de phrases saisies par vous.

Le résultat attendu n’est pas un taux de qualité : il sert à vérifier uniquement l’apprentissage, la persistance, l’ignorance de `unknown`, la correction/relecture et le fonctionnement avion. Les statistiques Top-1 sont relevées sur les propositions synthétiques initialement affichées.
