#!/usr/bin/env bash
# Installe et lance un test local Cerveau + Atlas v0.7.5 + E5-small ONNX.
set -Eeuo pipefail

BRANCH="arena/468778f3-cerveau-de-lectura"
BASE="${CERVEAU_HOME:-$HOME/.local/share/cerveau}"
REPO="$BASE/source"
VENV="$BASE/venv"
ATLAS_PATH="$BASE/atlas/v0.7.5"
DOWNLOADS="$BASE/downloads"
MODEL_DIR="$BASE/e5"
INDEX_PATH="$BASE/index/atlas-e5-v0.7.5.json"

fail() { echo "ERREUR installer-test.sh: $*" >&2; exit 1; }
trap 'rc=$?; echo "Installation interrompue (code $rc, ligne $LINENO). Aucun hash incorrect ne sera utilisé." >&2' ERR

for command in git python3 curl sha256sum unzip; do
  command -v "$command" >/dev/null 2>&1 || fail "commande manquante: $command"
done
mkdir -p "$BASE"

if [[ -d "$REPO/.git" ]]; then
  git -C "$REPO" remote get-url origin | grep -q 'initDV/Cerveau-de-lectura' || fail "$REPO n'est pas le dépôt Cerveau attendu"
  git -C "$REPO" diff --quiet || fail "modifications locales dans $REPO; sauvegarde-les avant mise à jour"
  git -C "$REPO" fetch origin "$BRANCH"
  if git -C "$REPO" show-ref --verify --quiet "refs/heads/$BRANCH"; then
    git -C "$REPO" checkout "$BRANCH"
  else
    git -C "$REPO" checkout --track -b "$BRANCH" "origin/$BRANCH"
  fi
  git -C "$REPO" pull --ff-only origin "$BRANCH"
else
  git clone --single-branch --branch "$BRANCH" https://github.com/initDV/Cerveau-de-lectura.git "$REPO"
fi

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install -e "$REPO[e5]"

mkdir -p "$DOWNLOADS" "$ATLAS_PATH" "$MODEL_DIR" "$BASE/index" "$BASE/logs"
ATLAS_RELEASE="https://github.com/initDV/atlas/releases/download/v0.7.5"
# Format: asset|sha256|directory name. Checksums are the release asset digests.
ATLAS_ASSETS=(
  '001-processeur-latest.zip|0e325c5ea63b3c9aa2dc884702db0cd4abddcd6c7890adc44dce114ddc7cf11d|001-processeur'
  '002-electronique-latest.zip|efa19a86982f21cb2fedc9e88c7aa9afdeac165e3ed605cc221981f9fc310aaf|002-electronique'
  '003-informatique-latest.zip|2809488474e989934223dee9abd7c98f7769367840d921587cee3810ccaff155|003-informatique'
  '004-reseaux-latest.zip|3d5c0c00301d0ce8c0c4a39c168336c9e14750dea9318a708a448c5c6ce9895c|004-reseaux'
  '005-cybersecurite-latest.zip|41802c075816a8232c915b3720eb884c4414134eb023535b2dad7fe766da77d3|005-cybersecurite'
  '006-sante-latest.zip|20cfb152357cc21e82bcdc7dfe46a98596885dd94e2504c1d6992a44e7447960|006-sante'
  '007-histoire-latest.zip|82efa2f861d9361e7792a1728f6e7a0ebd9477cbcc84eeaed8d4a41cccb75ca7|007-histoire'
  '008-geographie-latest.zip|6128fc2aea99d1c89bb590e35239feedcae167e927c5a80181ec6cc448b1c8fe|008-geographie'
  '009-mathematiques-statistiques-latest.zip|a0fd1f8a9babc68fe9b1f62e427383087f5389518f459a74d0151a19e314eb92|009-mathematiques-statistiques'
  '010-plantes-latest.zip|82b9a1cdef34943a8da3d42481e4ff5e7ad797dac99b26f0c3cae96d193aa7d9|010-plantes'
)
for entry in "${ATLAS_ASSETS[@]}"; do
  IFS='|' read -r asset expected domain <<< "$entry"
  archive="$DOWNLOADS/$asset"
  curl --fail --location --retry 3 "$ATLAS_RELEASE/$asset" -o "$archive"
  printf '%s  %s\n' "$expected" "$archive" | sha256sum --check --status || fail "SHA-256 incorrect pour Atlas $asset"
  mkdir -p "$ATLAS_PATH/$domain"
  unzip -oq "$archive" -d "$ATLAS_PATH/$domain"
done

# Verify and retain the release-level catalog index too.
PACKS_INDEX="$DOWNLOADS/packs-index-v0.7.5.json"
curl --fail --location --retry 3 "$ATLAS_RELEASE/packs-index.json" -o "$PACKS_INDEX"
printf '%s  %s\n' '2458edeb8ceaef19c3f6e0d02ec53b006db8db9879048d49fe6976fa0ac691ca' "$PACKS_INDEX" | sha256sum --check --status || fail 'SHA-256 incorrect pour packs-index.json'
cp "$PACKS_INDEX" "$ATLAS_PATH/packs-index.json"

MODEL_REVISION="6a0d452a575215f80b8f66276dd4ee5d504942c6"
TOKENIZER_REVISION="ffdcc22a9a5c973ef0470385cef91e1ecb461d9f"
curl --fail --location --retry 3 \
  "https://huggingface.co/intfloat/multilingual-e5-small/resolve/$MODEL_REVISION/onnx/model_qint8_avx512_vnni.onnx" \
  -o "$MODEL_DIR/model.onnx"
curl --fail --location --retry 3 \
  "https://huggingface.co/intfloat/multilingual-e5-small/resolve/$TOKENIZER_REVISION/onnx/tokenizer.json" \
  -o "$MODEL_DIR/tokenizer.json"
printf '%s  %s\n' 'dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88' "$MODEL_DIR/model.onnx" | sha256sum --check --status || fail 'SHA-256 incorrect pour poids E5'
printf '%s  %s\n' '0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39' "$MODEL_DIR/tokenizer.json" | sha256sum --check --status || fail 'SHA-256 incorrect pour tokenizer E5'

export CERVEAU_E5_MODEL_PATH="$MODEL_DIR/model.onnx"
export CERVEAU_E5_TOKENIZER_PATH="$MODEL_DIR/tokenizer.json"
export CERVEAU_ATLAS_PATH="$ATLAS_PATH"

# Keep the Atlas pack and weights outside the cloned Git checkout.
"$VENV/bin/cerveau" index-build --atlas-dir "$CERVEAU_ATLAS_PATH" --index "$INDEX_PATH"
"$VENV/bin/cerveau" index-validate --atlas-dir "$CERVEAU_ATLAS_PATH" --index "$INDEX_PATH"
echo "Atlas v0.7.5 et index validés. Serveur local: http://127.0.0.1:8765/ — Ctrl+C pour arrêter."
exec "$VENV/bin/cerveau" serveur --host 127.0.0.1 --port 8765 \
  --atlas-dir "$CERVEAU_ATLAS_PATH" --index "$INDEX_PATH" \
  --feedback "$BASE/logs/verdicts-v0.7.5.jsonl"
