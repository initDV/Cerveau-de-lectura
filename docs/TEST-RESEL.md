# Test réel E5 — PC Ubuntu puis téléphone

Cette procédure construit un index E5 local, valide ses empreintes puis analyse un texte d’essai. Elle n’évalue pas à elle seule la qualité du classement. Les poids et index restent hors du dépôt Git.

## 1. Installation PC Ubuntu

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

## 2. Poids, tokenizer et Atlas

Conserver tous les artefacts hors du dépôt :

```bash
mkdir -p "$HOME/.local/share/cerveau/e5" "$HOME/.local/share/cerveau/index" "$HOME/.local/share/cerveau/logs"
export CERVEAU_E5_MODEL_PATH="$HOME/.local/share/cerveau/e5/model.onnx"
export CERVEAU_E5_TOKENIZER_PATH="$HOME/.local/share/cerveau/e5/tokenizer.json"
```

Télécharger le modèle `intfloat/multilingual-e5-small`, ONNX `model_qint8_avx512_vnni.onnx`, révision `6a0d452a575215f80b8f66276dd4ee5d504942c6`, ainsi que le tokenizer ONNX à la révision `ffdcc22a9a5c973ef0470385cef91e1ecb461d9f`. Le constructeur vérifie à l’ouverture les SHA-256 attendus : modèle `dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88`, tokenizer `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`. En cas de mismatch, il refuse de charger le modèle.

Fournir aussi le pack Atlas local à `--atlas-dir`. Pour reproduire le repère du projet, utiliser Atlas `f7a15fcd74fb4f472ed63bc72be768d9d086791c`; les tests réels ultérieurs devront utiliser le pack installé sur l’appareil et conserver son empreinte.

## 3. Construire puis valider l’index

```bash
export ATLAS_DIR="$HOME/atlas"
export CERVEAU_INDEX_PATH="$HOME/.local/share/cerveau/index/atlas-e5.json"
/usr/bin/time -v cerveau index-build --atlas-dir "$ATLAS_DIR" --index "$CERVEAU_INDEX_PATH"
cerveau index-validate --atlas-dir "$ATLAS_DIR" --index "$CERVEAU_INDEX_PATH"
```

La construction écrit atomiquement un index local portant l’empreinte Atlas, le SHA des poids, le SHA du tokenizer et sa révision. La validation doit afficher `valid: true`. Une empreinte différente, un tokenizer/modèle différent, un index absent ou invalide signifie « à vérifier »; relancer `index-build` reconstruit l’index sans entraînement ni réglage.

Pour des métadonnées Atlas d’environ 500 fiches, les benchmarks CPU Linux du projet donnent environ 3–7 secondes de calcul d’index et environ 570 MiB de RSS pour le processus complet de benchmark. Ce ne sont pas des garanties pour ton PC : conserve la sortie de `/usr/bin/time -v` (durée, RSS max) comme mesure réelle. Les poids seuls occupent environ 118 MB.

## 4. Analyser un fichier et garder le journal local

Créer `phrases.txt`, une phrase par ligne, puis lancer :

```bash
cerveau analyser phrases.txt \
  --atlas-dir "$ATLAS_DIR" \
  --index "$CERVEAU_INDEX_PATH" \
  --journal-jsonl "$HOME/.local/share/cerveau/logs/pc.jsonl" \
  --journal-texte "$HOME/.local/share/cerveau/logs/pc.txt"
```

Chaque entrée journalise la phrase, le top-3 et les scores, l’état de l’index, les empreintes Atlas/index/modèle/tokenizer, la décision et son motif. À ce stade, la décision est volontairement toujours « à vérifier » : E5 est un récupérateur de propositions, pas un classifieur NON/BACKLOG, et le CLI ne reçoit pas de preuve de triage. Les journaux contiennent les phrases en clair : ils restent locaux et ne doivent pas être commités.

## 5. Rapport à renvoyer, puis essai téléphone

Pour le PC, renvoyer les empreintes rapportées par `index-validate`, versions OS/Python/ONNX Runtime, CPU et RAM, durée d’indexation, RSS max, nombre de fiches/phrases, éventuelles erreurs, et quelques exemples de rangs **après avoir retiré ou masqué les phrases sensibles**. Ne pas joindre `pc.jsonl` ou `pc.txt` bruts s’ils contiennent du texte privé; envoyer plutôt un résumé expurgé ou demander avant de partager les lignes.

Sur téléphone, ne pas copier le pack d’index PC en supposant la compatibilité. Installer les mêmes révisions de modèle/tokenizer uniquement si le runtime ONNX et les instructions du modèle sont compatibles, construire/valider l’index contre l’Atlas installé, puis noter modèle/appareil, empreinte Atlas, temps froid/chaud, RSS ou mémoire disponible, durée et erreurs. L’export AVX512-VNNI doit être vérifié sur le CPU/runtime du téléphone; si l’exécution échoue, ne pas utiliser de top-3 et rapporter l’erreur. Aucun seuil ou décision n’est à régler à partir de cet essai.

## Interface web locale

Après installation et configuration des chemins Atlas, index, poids et tokenizer, lancer :

```bash
cerveau serveur --port 8766 \
  --atlas-dir "$ATLAS_DIR" \
  --index "$CERVEAU_INDEX_PATH" \
  --feedback "$HOME/.local/share/cerveau/logs/verdicts.jsonl"
```

Le serveur se lie exclusivement à `127.0.0.1`; ouvrir `http://127.0.0.1:8766/` sur le même PC. Choisir un fichier texte ou coller une phrase par ligne, analyser, puis attribuer un verdict par phrase. Les verdicts persistent localement en JSONL sans le texte source. Le rapport exporté ne contient ni les phrases ni les champs textuels; les exemples restent décochés par défaut et, si cochés, n’exportent que numéro de ligne, verdict, identifiants/titres Atlas et scores. Les journaux/verdicts de travail ne doivent jamais être ajoutés à Git.

Pour arrêter le serveur, retourner au terminal où `cerveau serveur` tourne et faire **Ctrl+C**. Le serveur n’est pas un service d’arrière-plan et ne doit pas être exposé au réseau local.
