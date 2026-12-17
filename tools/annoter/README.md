# Guide rapide — annotation locale

1. À la racine du dépôt, installez les outils avec `python -m pip install -e '.[dev]'` (ou activez l’environnement virtuel du projet).
2. Clonez les références documentées dans `reference/lectura-planificateur/README.md` et `docs/ATLAS-CANDIDATS.md`, puis lancez `cerveau annoter --lectura-root /chemin/Lectura --atlas-dir /chemin/atlas` ; l’outil écoute uniquement sur `127.0.0.1:8765`.
3. Ouvrez `http://127.0.0.1:8765` dans votre navigateur.
4. Collez un passage, ou importez un fichier `.txt`, `.json` ou `.jsonl` depuis votre appareil.
5. Choisissez le mode de contexte et vérifiez/complétez le JSON des candidats.
6. L’interface présente la proposition du moteur si le JSON importé contient `engine_choice`.
7. Choisissez accepter, refuser ou corriger la fiche ; sélectionnez une classe de raison et ajoutez une note facultative.
8. Le brouillon courant est sauvegardé dans le stockage local du navigateur ; Ctrl/Cmd+Entrée exporte aussi l’annotation.
9. Les annotations JSONL sont ajoutées à `data/annotations.jsonl` (modifiable avec `--output chemin.jsonl`).
10. Le traitement reste local ; arrêter le serveur avec Ctrl+C. Aucun texte n’est téléversé.

Un guide de capture d’écran n’est pas fourni : la capture réelle dans un navigateur reste à vérifier manuellement.
