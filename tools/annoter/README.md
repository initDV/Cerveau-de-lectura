# Guide rapide — annotateur clics

1. Activez `.venv` ou installez le projet avec `python -m pip install -e '.[dev]'`.
2. Préparez Atlas et Lectura selon les références documentées dans `reference/` (Lectura doit correspondre au SHA complet épinglé dans `src/cerveau/candidats/atlas.py`). Les deux checkouts restent en lecture seule.
3. Lancez `PYTHONPATH=src python -m cerveau.annoter --host 127.0.0.1 --port 8765 --atlas-dir /chemin/atlas --lectura-root /chemin/Lectura`. Une file d’essai de 10 textes synthétiques est créée si l’espace local est vide.
4. L’interface est une page sombre : pastilles vertes = placements moteur; clic sur une pastille pour basculer, clic sur un mot pour choisir une fiche parmi les suggestions. Les boutons en pointillés indiquent les candidats non retenus; les motifs de refus sont facultatifs.
5. **Entrée** = Tout est bon; **Espace** = Valider ma correction; **P** = Passer; **D** = Texte difficile; **Z** = annuler le dernier clic. La validation seule écrit une annotation d’entraînement; passer/difficile ne valident pas.
6. Les changements de candidat sont enregistrés localement à chaque clic dans `data/annotations/queue-state.json` et `events.jsonl`. Les annotations acceptées s’ajoutent à `annotations.jsonl`; rien n’est téléchargé.
7. Les textes séparés par une ligne vide, fichiers `.txt` et import JSONL sont disponibles sous Outils. L’import JSONL est actuellement un import des champs `text` seulement.
8. « À revoir » permet de reprendre un texte difficile. La file conserve sa progression et son chronométrage de session.
9. **Jeu d’or** : Outils accepte exactement 200 textes en espace isolé. Il faut compléter la première passe puis attendre trois jours avant la seconde. Le gold n’est pas inclus dans `annotations.jsonl` et ne doit jamais entrer à l’entraînement.
10. Avant d’inclure des textes dans l’entraînement, documentez leur licence/provenance sous Outils. Les données dont la licence reste « à documenter » sont refusées par le pipeline.
11. `make data` lit directement `data/annotations/annotations.jsonl`, exclut le gold et produit les splits; `make diagnostic` décrit la couverture et les priorités sans score qualité. `make eclair` entraîne Éclair; la page locale `/train` lance l’entraînement et affiche seulement un verdict gold lorsqu’il est calculable.
12. En dessous de 150 textes utilisateur, le modèle est explicitement « données de démonstration »; aucune qualité n’est affichée. Voir `docs/ECLAIR.md` et `docs/DATA-PIPELINE.md`.
13. Arrêtez le serveur par Ctrl+C. Aucun texte ne quitte la machine par l’interface.

> État de validation actuel : cette version de l’interface n’est pas encore intégralement validée. Consultez `docs/DECISIONS.md` pour les limites ouvertes; les captures d’écran et le parcours de ré-audit restent à compléter.
