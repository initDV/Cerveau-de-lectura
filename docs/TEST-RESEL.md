# Test réel E5 — PC Ubuntu puis téléphone

Cette procédure construit un index E5 local, valide ses empreintes puis analyse un texte d’essai. Elle n’évalue pas à elle seule la qualité du classement. Les poids et index restent hors du dépôt Git.

## 1. Installation PC Ubuntu en une commande

Le script `scripts/installer-test.sh` clone/met à jour la branche de la PR #1, installe l’extra Python E5, télécharge et vérifie les artefacts, construit/valide l’index, puis démarre le serveur local. Depuis un terminal Ubuntu :

```bash
curl -fsSL 'https://raw.githubusercontent.com/initDV/Cerveau-de-lectura/arena/468778f3-cerveau-de-lectura/scripts/installer-test.sh' -o /tmp/installer-test.sh && bash /tmp/installer-test.sh
```

Le serveur s’ouvre sur `http://127.0.0.1:8765/`; l’arrêter avec Ctrl+C. Les fichiers téléchargés, l’environnement et l’index sont sous `~/.local/share/cerveau/`, hors du clone et hors Git. Le jeu de développement pourra être placé sous `tests/dev/phrases-dev-30.txt`; `tests/dev/` est ignoré par Git. Les variables `CERVEAU_E5_MODEL_PATH`, `CERVEAU_E5_TOKENIZER_PATH` et `CERVEAU_ATLAS_PATH` sont exportées pour les commandes lancées par le script.

### Source Atlas publiée et sommes de contrôle

Le script utilise la release publique [Atlas v0.7.5 — Histoire et civilisations](https://github.com/initDV/atlas/releases/tag/v0.7.5), publiée le 15 décembre 2026. Il n’y a pas un ZIP monolithique : cette release distribue dix archives de domaine et `packs-index.json`. SHA-256 du `packs-index.json` : `2458edeb8ceaef19c3f6e0d02ec53b006db8db9879048d49fe6976fa0ac691ca`. Le script vérifie séparément chaque archive :

| Asset v0.7.5 | SHA-256 |
|---|---|
| `001-processeur-latest.zip` | `0e325c5ea63b3c9aa2dc884702db0cd4abddcd6c7890adc44dce114ddc7cf11d` |
| `002-electronique-latest.zip` | `efa19a86982f21cb2fedc9e88c7aa9afdeac165e3ed605cc221981f9fc310aaf` |
| `003-informatique-latest.zip` | `2809488474e989934223dee9abd7c98f7769367840d921587cee3810ccaff155` |
| `004-reseaux-latest.zip` | `3d5c0c00301d0ce8c0c4a39c168336c9e14750dea9318a708a448c5c6ce9895c` |
| `005-cybersecurite-latest.zip` | `41802c075816a8232c915b3720eb884c4414134eb023535b2dad7fe766da77d3` |
| `006-sante-latest.zip` | `20cfb152357cc21e82bcdc7dfe46a98596885dd94e2504c1d6992a44e7447960` |
| `007-histoire-latest.zip` | `82efa2f861d9361e7792a1728f6e7a0ebd9477cbcc84eeaed8d4a41cccb75ca7` |
| `008-geographie-latest.zip` | `6128fc2aea99d1c89bb590e35239feedcae167e927c5a80181ec6cc448b1c8fe` |
| `009-mathematiques-statistiques-latest.zip` | `a0fd1f8a9babc68fe9b1f62e427383087f5389518f459a74d0151a19e314eb92` |
| `010-plantes-latest.zip` | `82b9a1cdef34943a8da3d42481e4ff5e7ad797dac99b26f0c3cae96d193aa7d9` |

Les URL de téléchargement exactes sont les assets attachés à la release ci-dessus; le script les compose sous `/releases/download/v0.7.5/`. En cas de 404, téléchargement impossible ou hash différent, il s’arrête sans lancer l’indexation. Si GitHub rend cette release inaccessible depuis ton réseau, obtenir les mêmes fichiers depuis cette page de release, vérifier les SHA ci-dessus, puis relancer après dépôt des fichiers sous `~/.local/share/cerveau/downloads/` n’est pas encore pris en charge par le script : il faut alors corriger l’accès réseau ou demander un miroir autorisé de ces mêmes assets.

## 2. Installation manuelle PC Ubuntu

Depuis la racine du dépôt Cerveau :

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
python3 -m venv .venv-e5
source .venv-e5/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[e5]'
```

Les dépendances de l’extra `e5` sont NumPy, ONNX Runtime et Tokenizers. Les poids E5 quantifiés mesurent environ 118 MB; prévoir une connexion et de l’espace disque supplémentaires pour le runtime et l’index.

## 3. Artefacts modèle, tokenizer et Atlas

Conserver tous les artefacts hors du dépôt :

```bash
mkdir -p "$HOME/.local/share/cerveau/e5" "$HOME/.local/share/cerveau/index" "$HOME/.local/share/cerveau/logs"
export CERVEAU_E5_MODEL_PATH="$HOME/.local/share/cerveau/e5/model.onnx"
export CERVEAU_E5_TOKENIZER_PATH="$HOME/.local/share/cerveau/e5/tokenizer.json"
```

Télécharger le modèle `intfloat/multilingual-e5-small`, ONNX `model_qint8_avx512_vnni.onnx`, révision `6a0d452a575215f80b8f66276dd4ee5d504942c6`, ainsi que le tokenizer ONNX à la révision `ffdcc22a9a5c973ef0470385cef91e1ecb461d9f`. Le constructeur vérifie à l’ouverture les SHA-256 attendus : modèle `dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88`, tokenizer `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`. En cas de mismatch, il refuse de charger le modèle.

Fournir aussi le pack Atlas local à `--atlas-dir`. Pour reproduire le repère du projet, utiliser Atlas `f7a15fcd74fb4f472ed63bc72be768d9d086791c`; les tests réels ultérieurs devront utiliser le pack installé sur l’appareil et conserver son empreinte.

## 4. Construire puis valider l’index

```bash
export ATLAS_DIR="$HOME/atlas"
export CERVEAU_INDEX_PATH="$HOME/.local/share/cerveau/index/atlas-e5.json"
/usr/bin/time -v cerveau index-build --atlas-dir "$ATLAS_DIR" --index "$CERVEAU_INDEX_PATH"
cerveau index-validate --atlas-dir "$ATLAS_DIR" --index "$CERVEAU_INDEX_PATH"
```

La construction écrit atomiquement un index local v2 portant l’empreinte Atlas, les SHA des poids/tokenizer, la révision du tokenizer et la représentation textuelle. La seule représentation de production est `titre_declencheurs_description`; `titre` et `titre_declencheurs` via `--representation` ne sont que des ablations locales et ne conviennent pas au serveur de production. Une ancienne version v1, une autre représentation, une empreinte différente ou un index invalide force une reconstruction. La validation doit afficher `valid: true`. La construction ne fait aucun entraînement ni réglage.

Les mesures CI historiques portent sur un instantané Atlas de 500 fiches; la release locale v0.7.5 distribuée par dix ZIP contient 650 fiches. Les benchmarks CPU Linux historiques donnent environ 3–7 secondes d’indexation pour l’instantané de 500 fiches et environ 570 MiB de RSS pour le processus complet de benchmark. Ce ne sont pas des garanties pour ton PC : conserve la sortie de `/usr/bin/time -v` (durée, RSS max) comme mesure réelle. Les poids seuls occupent environ 118 MB.

## 5. Analyser un fichier et garder le journal local

Créer `phrases.txt`, une phrase par ligne, puis lancer :

```bash
cerveau analyser phrases.txt \
  --atlas-dir "$ATLAS_DIR" \
  --index "$CERVEAU_INDEX_PATH" \
  --journal-jsonl "$HOME/.local/share/cerveau/logs/pc.jsonl" \
  --journal-texte "$HOME/.local/share/cerveau/logs/pc.txt"
```

Chaque entrée journalise la phrase, le top-3 et les scores, l’état de l’index, les empreintes Atlas/index/modèle/tokenizer, la décision et son motif. À ce stade, la décision est volontairement toujours « à vérifier » : E5 est un récupérateur de propositions, pas un classifieur NON/BACKLOG, et le CLI ne reçoit pas de preuve de triage. Les journaux contiennent les phrases en clair : ils restent locaux et ne doivent pas être commités.

## 6. Rapport à renvoyer, puis essai téléphone

Pour le PC, renvoyer les empreintes rapportées par `index-validate`, versions OS/Python/ONNX Runtime, CPU et RAM, durée d’indexation, RSS max, nombre de fiches/phrases, éventuelles erreurs, et quelques exemples de rangs **après avoir retiré ou masqué les phrases sensibles**. Ne pas joindre `pc.jsonl` ou `pc.txt` bruts s’ils contiennent du texte privé; envoyer plutôt un résumé expurgé ou demander avant de partager les lignes.

Sur téléphone, ne pas copier le pack d’index PC en supposant la compatibilité. Installer les mêmes révisions de modèle/tokenizer uniquement si le runtime ONNX et les instructions du modèle sont compatibles, construire/valider l’index contre l’Atlas installé, puis noter modèle/appareil, empreinte Atlas, temps froid/chaud, RSS ou mémoire disponible, durée et erreurs. L’export AVX512-VNNI doit être vérifié sur le CPU/runtime du téléphone; si l’exécution échoue, ne pas utiliser de top-3 et rapporter l’erreur. Aucun seuil ou décision n’est à régler à partir de cet essai.

## Interface web locale

Après installation et configuration des chemins Atlas, index, poids et tokenizer, lancer :

Le benchmark exploratoire vérifie l’index v2 actif et ne le modifie pas. Il crée des index temporaires dédiés sous le répertoire de sortie, compare concaténation et encodage multi-champs (maximum des cosinus titre / déclencheurs individuels / description), et mesure les longueurs tokenizer avant/après troncature pour PLT-009, INFO-084/085. Le centrage voisin est retiré par défaut; `--experiment-centrage` ne l’ajoute qu’en essai explicitement expérimental. Chaque phrase reçoit aussi le signal informatif `ranking_uncertain` si `near_top1_count >= 10`; ce seuil d’affichage ne commande ni décision ni abstention. Pour mesurer Top-1/Top-3 sur les cas attendus, fournir un JSON local `--cibles` de forme `{"expected_by_line":{"2":["cpu-024"],"3":[],"4":{"status":"indeterminate"}}`; les numéros sont les lignes physiques du fichier de phrases et les identifiants peuvent être des préfixes Atlas. `[]` représente explicitement aucune fiche attendue et rapporte séparément les propositions top-3, avec décision « à vérifier »; `indeterminate` exclut la ligne des métriques gold et la compte à part. Sans fichier de référence, le rapport donne les rangs ciblés mais pas une précision gold. Le `k` voisin par défaut est 10 et n’est pas un seuil de décision. Aucune donnée ne sort du PC.

```bash
cerveau benchmark-dev \\
  --phrases tests/dev/phrases-dev-30.txt \\
  --sortie ~/.local/share/cerveau/exports/benchmark-dev/
```

Atlas et index par défaut : `~/.local/share/cerveau/atlas/v0.7.5` et `~/.local/share/cerveau/index/atlas-e5-v0.7.5.json`; les chemins se surchargent avec `--atlas-dir` et `--index`. `benchmark-dev.json` contient les scores et rangs complets; `benchmark-dev.md` les tableaux; quatre index d’expérimentation sont écrits hors Git. Les phrases restent locales.

```bash
cerveau serveur --port 8766 \
  --atlas-dir "$ATLAS_DIR" \
  --index "$CERVEAU_INDEX_PATH" \
  --feedback "$HOME/.local/share/cerveau/logs/verdicts.jsonl"
```

Le serveur se lie exclusivement à `127.0.0.1`; ouvrir `http://127.0.0.1:8766/` sur le même PC. Choisir un fichier texte ou coller une phrase par ligne, analyser, puis attribuer un verdict par phrase. Les verdicts persistent localement en JSONL sans le texte source. Le bouton **Exporter JSONL complet (local)** écrit les phrases analysées, top-3 à pleine précision, écart top-1/top-2, nombre de fiches proches et verdict vide ou saisi dans `~/.local/share/cerveau/exports/phrases-dev-export.jsonl` par défaut; son chemin peut être passé avec `--export`. Cet export contient le texte fourni et doit rester hors Git. Le bouton **Télécharger le rapport expurgé** garde le comportement séparé : aucun texte source, exemples décochés par défaut.

Pour arrêter le serveur, retourner au terminal où `cerveau serveur` tourne et faire **Ctrl+C**. Le serveur n’est pas un service d’arrière-plan et ne doit pas être exposé au réseau local.
