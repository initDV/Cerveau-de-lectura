"""Classe des fiches Atlas par similarité sémantique, sans annoter ni entraîner."""
from __future__ import annotations

import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np
from tflite_runtime.interpreter import Interpreter
from tokenizers import Tokenizer

MODEL_PATH = Path(os.environ["MODEL_PATH"])
TOKENIZER_PATH = Path(os.environ["TOKENIZER_PATH"])
ATLAS_DIR = Path(os.environ["ATLAS_DIR"])
MAX_LENGTH = 128


def cards_from_atlas(root: Path) -> list[dict[str, str]]:
    cards: dict[str, dict[str, str]] = {}
    for path in sorted((root / "domains").rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        records = data if isinstance(data, list) else [data]
        for item in records:
            if not isinstance(item, dict):
                continue
            card_id = item.get("id")
            title = item.get("title_fr", "")
            triggers = item.get("triggers", [])
            if isinstance(triggers, str):
                triggers = [triggers]
            if not card_id or not title or not isinstance(triggers, list):
                continue
            text = " ".join(
                part for part in [str(title), str(item.get("description_fr", "")),
                                  " ".join(str(t) for t in triggers if isinstance(t, str))]
                if part.strip()
            )
            if text.strip():
                cards[str(card_id)] = {"id": str(card_id), "title": str(title), "text": text}
    if not cards:
        raise RuntimeError(f"Aucune fiche Atlas exploitable sous {root}")
    return [cards[key] for key in sorted(cards)]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    payload = os.environ.get("PHRASES_JSONL", "")
    phrases = [json.loads(line) for line in payload.splitlines() if line.strip()]
    if not phrases:
        raise ValueError("Aucune phrase fournie pour les propositions")
    if len(phrases) > 100:
        raise ValueError("Limite de test : 100 phrases par exécution")
    if any(not isinstance(row.get("texte"), str) or not row["texte"].strip() for row in phrases):
        raise ValueError("Chaque entrée doit fournir un texte non vide")

    start = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.enable_truncation(max_length=MAX_LENGTH)
    pad_id = tokenizer.token_to_id("[PAD]")
    tokenizer.enable_padding(length=MAX_LENGTH, pad_id=pad_id if pad_id is not None else 0)
    cards = cards_from_atlas(ATLAS_DIR)
    interpreter = Interpreter(model_path=str(MODEL_PATH), num_threads=2)
    interpreter.allocate_tensors()
    loaded = time.perf_counter()
    inputs = interpreter.get_input_details()
    outputs = interpreter.get_output_details()

    def get_input(fragment: str) -> dict:
        matches = [item for item in inputs if fragment in item["name"].lower()]
        if len(matches) != 1:
            raise RuntimeError(f"Entrée {fragment} introuvable: {[x['name'] for x in inputs]}")
        return matches[0]

    ids_input = get_input("input_ids")
    mask_input = get_input("attention_mask")

    def embed(text: str) -> np.ndarray:
        encoded = tokenizer.encode(text)
        interpreter.set_tensor(ids_input["index"], np.asarray([encoded.ids], dtype=ids_input["dtype"]))
        interpreter.set_tensor(
            mask_input["index"], np.asarray([encoded.attention_mask], dtype=mask_input["dtype"])
        )
        interpreter.invoke()
        vector = np.asarray(interpreter.get_tensor(outputs[0]["index"])).reshape(-1).astype(np.float32)
        if vector.size != 384 or not np.isfinite(vector).all():
            raise RuntimeError("Sortie modèle invalide")
        norm = float(np.linalg.norm(vector))
        if norm == 0:
            raise RuntimeError("Le modèle a renvoyé un vecteur nul")
        return vector / norm

    card_vectors = np.vstack([embed(card["text"]) for card in cards])
    indexed: dict[str, list[dict]] = {}
    for row in phrases:
        key = str(row.get("phrase_numero", row.get("id", len(indexed) + 1)))
        query = embed(row["texte"])
        scores = card_vectors @ query
        top_indices = np.argsort(-scores)[:3]
        indexed[key] = [
            {"id": cards[int(index)]["id"], "titre": cards[int(index)]["title"],
             "score_similarite": round(float(scores[index]), 4)}
            for index in top_indices
        ]
    complete = time.perf_counter()
    report = {
        "model": "MiniLM-L12 multilingual TFLite int8",
        "model_sha256": sha256(MODEL_PATH),
        "phrases_count": len(phrases),
        "atlas_cards_count": len(cards),
        "model_and_tokenizer_load_ms": round((loaded - start) * 1000, 1),
        "atlas_index_and_phrase_ranking_ms": round((complete - loaded) * 1000, 1),
        "end_to_end_ms": round((complete - start) * 1000, 1),
        "max_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "interpretation": "Le premier ID est un candidat sémantique, pas une décision validée; scores non calibrés.",
        "suggestions": indexed,
    }
    output = json.dumps(report, ensure_ascii=False, indent=2)
    Path("atlas-proposals-report.json").write_text(output + "\n")
    summary_rows = [
        f"| {number} | {', '.join(item['id'] + ' (' + str(item['score_similarite']) + ')' for item in candidates)} |"
        for number, candidates in indexed.items()
    ]
    summary = (
        "## Candidats OLO MiniLM — brouillon à relire\n\n"
        f"{len(phrases)} phrases · {len(cards)} fiches Atlas · "
        f"chargement+index+classement {report['end_to_end_ms']} ms sur runner GitHub.\n\n"
        "Le score mesure une ressemblance de texte, pas la justesse d’un OLO. Aucun candidat n’est une vérité terrain.\n\n"
        "| Phrase | Trois fiches classées (score) |\n|---:|---|\n"
        + "\n".join(summary_rows)
        + "\n"
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(
        "::notice title=Atlas OLO candidates::"
        f"{len(phrases)} phrases; {len(cards)} fiches Atlas; "
        f"classement bout-en-bout {report['end_to_end_ms']} ms; résultats détaillés en résumé et artefact."
    )
    compact_rows = [
        f"{number}:" + ",".join(f"{item['id']}={item['score_similarite']}" for item in candidates)
        for number, candidates in indexed.items()
    ]
    for index in range(0, len(compact_rows), 15):
        chunk = " | ".join(compact_rows[index:index + 15])
        print(f"::notice title=OLO ranks {index + 1}-{min(index + 15, len(compact_rows))}::{chunk}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Atlas proposal test failed: {error}", file=sys.stderr)
        raise
