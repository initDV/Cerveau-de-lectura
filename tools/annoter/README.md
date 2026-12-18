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
10. Diagnostic/pipeline : `python tools/donnees/pipeline.py --input data/annotations/annotations.jsonl --gold data/annotations/gold-pass-1.jsonl`. Le schéma de cette nouvelle exportation doit encore être raccordé au pipeline avant usage entraînement; le rapport de diagnostic reste à jour dans `docs/DATA-PIPELINE.md`.
11. Arrêtez le serveur par Ctrl+C. Aucun texte ne quitte la machine par l’interface.

> État de validation actuel : cette version de l’interface n’est pas encore intégralement validée. Consultez `docs/DECISIONS.md` pour les limites ouvertes; les captures d’écran et le parcours de ré-audit restent à compléter.
