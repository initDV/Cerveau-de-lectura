# Guide rapide — annotation locale

1. À la racine du dépôt, installez le projet avec `python -m pip install -e '.[dev]'` (ou activez `.venv`).
2. Clonez les checkouts décrits dans `reference/lectura-planificateur/README.md` et `reference/atlas/README.md`.
3. Lancez `cerveau annoter --lectura-root /chemin/Lectura --atlas-dir /chemin/atlas` ; l’écoute par défaut reste sur `127.0.0.1:8765`.
4. Ouvrez `http://127.0.0.1:8765`, collez votre texte brut et cliquez sur **Analyser et afficher le plan**.
5. Lisez les passages du moteur surlignés et les fiches suggérées.
6. Dans le seul champ de correction, laissez vide si vous validez, collez le texte corrigé, ou écrivez `fiche-id — extrait exact` par placement.
7. Ajoutez un court commentaire et enregistrez ; ce commentaire est requis pour expliquer le choix.
8. Le fichier JSONL local est `data/annotations.jsonl`; les brouillons restent dans le stockage local du navigateur.
9. Import et ré-annotation de 20 cas anciens (≥3 jours) sont rangés sous les outils facultatifs repliables.
10. Aucun texte n’est téléversé ; arrêtez le serveur par Ctrl+C.
