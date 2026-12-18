"""Test CPU du modèle MiniLM publié sur GitHub, avec phrases synthétiques françaises."""
from __future__ import annotations

import hashlib
import json
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from tflite_runtime.interpreter import Interpreter
from tokenizers import Tokenizer

MODEL_PATH = Path(os.environ["MODEL_PATH"])
TOKENIZER_PATH = Path(os.environ["TOKENIZER_PATH"])
MAX_LENGTH = 128


def build_phrases() -> list[str]:
    topics = [
        "Un processeur exécute les instructions d'un ordinateur.",
        "Un réseau relie plusieurs appareils pour échanger des données.",
        "Un mot de passe protège l'accès à un compte.",
        "Une batterie stocke l'énergie électrique.",
        "La capitale du Burkina Faso est Ouagadougou.",
        "Un navigateur affiche les pages du Web.",
        "Un routeur dirige les données entre des réseaux.",
        "Un logiciel malveillant peut endommager un système.",
        "Une carte mémoire conserve des fichiers numériques.",
        "Un écran présente des images et du texte.",
    ]
    return [f"{topics[index % len(topics)]} Exemple de test numéro {index + 1}." for index in range(91)]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    model_hash = sha256(MODEL_PATH)
    tokenizer_hash = sha256(TOKENIZER_PATH)
    phrases = build_phrases()

    # Prepare a local disk input before timing. During the measured pass, read each
    # phrase from disk and analyze it immediately rather than loading a batch first.
    with tempfile.TemporaryDirectory() as temp_dir:
        corpus_path = Path(temp_dir) / "phrases.jsonl"
        corpus_path.write_text("".join(json.dumps(text, ensure_ascii=False) + "\n" for text in phrases))

        start = time.perf_counter()
        tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
        tokenizer.enable_truncation(max_length=MAX_LENGTH)
        pad_id = tokenizer.token_to_id("[PAD]")
        tokenizer.enable_padding(length=MAX_LENGTH, pad_id=pad_id if pad_id is not None else 0)
        interpreter = Interpreter(model_path=str(MODEL_PATH), num_threads=2)
        interpreter.allocate_tensors()
        loaded = time.perf_counter()
        inputs = interpreter.get_input_details()
        outputs = interpreter.get_output_details()
        if len(inputs) < 2 or not outputs:
            raise RuntimeError(f"Entrées/sorties inattendues: {inputs}, {outputs}")

        def named_input(fragment: str) -> dict:
            matches = [item for item in inputs if fragment in item["name"].lower()]
            if len(matches) != 1:
                raise RuntimeError(
                    f"Impossible d'identifier l'entrée {fragment}: {[x['name'] for x in inputs]}"
                )
            return matches[0]

        input_ids = named_input("input_ids")
        attention_mask = named_input("attention_mask")

        def encode(text: str) -> np.ndarray:
            encoded = tokenizer.encode(text)
            ids = np.asarray([encoded.ids], dtype=input_ids["dtype"])
            mask = np.asarray([encoded.attention_mask], dtype=attention_mask["dtype"])
            interpreter.set_tensor(input_ids["index"], ids)
            interpreter.set_tensor(attention_mask["index"], mask)
            interpreter.invoke()
            vector = np.asarray(interpreter.get_tensor(outputs[0]["index"])).reshape(-1)
            vector = vector.astype(np.float32)
            if vector.size != 384 or not np.isfinite(vector).all():
                raise RuntimeError(
                    f"Sortie inattendue: dimension={vector.size}, valeurs finies={np.isfinite(vector).all()}"
                )
            norm = float(np.linalg.norm(vector))
            if not 0.95 <= norm <= 1.05:
                raise RuntimeError(f"Vecteur non normalisé (norme={norm:.4f})")
            return vector

        vectors = []
        first_done = None
        for line in corpus_path.open(encoding="utf-8"):
            phrase = json.loads(line)
            vectors.append(encode(phrase))
            if first_done is None:
                first_done = time.perf_counter()
        complete = time.perf_counter()

        # A tiny functional sanity check: a paraphrase should be closer than an
        # unrelated sentence. This is not an OLO accuracy benchmark.
        related = encode("Le CPU traite les consignes d'un système informatique.")
        unrelated = encode("Une rivière traverse la ville et transporte de l'eau.")
        relation_sanity = float(np.dot(vectors[0], related)) > float(np.dot(vectors[0], unrelated))
        if not relation_sanity:
            raise RuntimeError("Le contrôle simple de similarité des phrases a échoué")

        report = {
            "model": "MiniLM-L12 multilingual TFLite int8 (GitHub release ml-embeddings-v1)",
            "model_sha256": model_hash,
            "tokenizer_sha256": tokenizer_hash,
            "phrases_read_from_disk_and_analyzed": len(vectors),
            "embedding_dimensions": len(vectors[0]),
            "cold_model_and_tokenizer_load_ms": round((loaded - start) * 1000, 1),
            "first_phrase_analysis_after_load_ms": round((first_done - loaded) * 1000, 1),
            "91_phrase_streaming_analysis_ms": round((complete - loaded) * 1000, 1),
            "end_to_end_load_and_analysis_ms": round((complete - start) * 1000, 1),
            "semantic_sanity_check_related_above_unrelated": relation_sanity,
            "max_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
            "status": "passed",
            "notice": "Runner CI Linux CPU; pas une mesure téléphone ni une mesure de justesse OLO.",
        }
        report_text = json.dumps(report, ensure_ascii=False, indent=2)
        print(report_text)
        Path("model-smoke-report.json").write_text(report_text + "\n")
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            Path(summary_path).write_text(
                "## Test MiniLM — mesure CPU du runner GitHub\n\n"
                f"```json\n{report_text}\n```\n"
            )
        # The notice is visible in GitHub's run annotations, even when raw logs
        # cannot be downloaded from the local sandbox.
        print(
            "::notice title=MiniLM benchmark::"
            f"91 phrases en {report['91_phrase_streaming_analysis_ms']} ms après chargement; "
            f"bout-en-bout {report['end_to_end_load_and_analysis_ms']} ms; "
            f"mémoire max {report['max_rss_mb']} MiB; vérification de similarité réussie."
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Model smoke test failed: {error}", file=sys.stderr)
        raise
