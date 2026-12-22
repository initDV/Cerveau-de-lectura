# Cerveau de Lectura

Moteur local, explicable et hors ligne pour proposer les hologrammes (OLO) de l’Atlas dans un texte français. Le projet est au stade fondations : aucun modèle entraîné ni résultat de qualité n’est encore livré.

- [Feuille de route](docs/FEUILLE-DE-ROUTE.md) et [mission](docs/MISSION.md)
- [Préflight](docs/PREFLIGHT.md), [recherche](docs/RECHERCHE.md), [décisions](docs/DECISIONS.md)
- [Banc de référence](reference/lectura-planificateur/README.md), [guide utilisateur d’annotation](docs/GUIDE-ANNOTATION.md), [guide d’exécution](tools/annoter/README.md), [pipeline des données](docs/DATA-PIPELINE.md)

Python 3.10+. Après `python -m pip install -e '.[dev]'`, `make test` et `make lint` vérifient le code. `make eval LECTURA_REFERENCE_DIR=/chemin/vers/Lectura` lance le banc complet contre le checkout strictement épinglé ; les textes/fixtures restent hors de ce dépôt. Le rapport mesure l’accord avec `attendu.json`, pas une performance humaine ou un jeu d’or. `cerveau annoter` lance l’outil d’annotation local.
