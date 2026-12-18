"""Benchmark CPU reproductible du multilingual-e5-small sur phrases synthétiques et Atlas."""
from __future__ import annotations

import hashlib
import json
import os
import resource
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from encoder_benchmark_data import PHRASES, atlas_cards
from tokenizers import Tokenizer

MODEL = Path(os.environ["E5_MODEL_PATH"])
TOKENIZER = Path(os.environ["E5_TOKENIZER_PATH"])
ATLAS = Path(os.environ["ATLAS_DIR"])


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    if not MODEL.is_file() or not TOKENIZER.is_file():
        raise FileNotFoundError("Poids ONNX ou tokenizer absent")
    start = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=256)
    cards = atlas_cards(ATLAS)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ort.InferenceSession(str(MODEL), sess_options=options, providers=["CPUExecutionProvider"])
    inputs = {x.name: x for x in session.get_inputs()}
    if "input_ids" not in inputs or "attention_mask" not in inputs:
        raise RuntimeError(f"Entrées ONNX inattendues: {list(inputs)}")
    output_name = session.get_outputs()[0].name
    loaded = time.perf_counter()

    def embed(text: str, prefix: str) -> np.ndarray:
        enc = tokenizer.encode(prefix + text)
        feed = {
            "input_ids": np.asarray([enc.ids], dtype=np.int64),
            "attention_mask": np.asarray([enc.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in inputs:
            feed["token_type_ids"] = np.asarray([enc.type_ids], dtype=np.int64)
        raw = np.asarray(session.run([output_name], feed)[0], dtype=np.float32)
        if raw.ndim == 3:
            mask = np.asarray(feed["attention_mask"], dtype=np.float32)[..., None]
            vec = (raw * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
        elif raw.ndim == 2:
            vec = raw
        else:
            raise RuntimeError(f"Sortie ONNX de rang inattendu: {raw.shape}")
        vec = vec.reshape(-1)
        if vec.size != 384 or not np.isfinite(vec).all():
            raise RuntimeError(f"Vecteur invalide: dim={vec.size}")
        norm = float(np.linalg.norm(vec))
        if norm < 1e-12:
            raise RuntimeError("Vecteur nul")
        return vec / norm

    # Cache Atlas calculé une seule fois, puis 30 requêtes classées sur le même index.
    index_start = time.perf_counter()
    card_vectors = np.vstack([embed(card["text"], "passage: ") for card in cards])
    indexed = time.perf_counter()
    query_vectors = [embed(text, "query: ") for text in PHRASES]
    ranked = []
    for number, vector in enumerate(query_vectors, start=1):
        scores = card_vectors @ vector
        top = np.argsort(-scores)[:3]
        ranked.append({"phrase": number, "top3": [
            {"id": cards[int(i)]["id"], "title": cards[int(i)]["title"], "similarity": round(float(scores[i]), 4)}
            for i in top
        ]})
    done = time.perf_counter()
    report = {
        "model": "intfloat/multilingual-e5-small ONNX qint8 AVX512 VNNI",
        "model_revision": "6a0d452a575215f80b8f66276dd4ee5d504942c6",
        "model_sha256": sha256(MODEL),
        "tokenizer_sha256": sha256(TOKENIZER),
        "runtime": f"onnxruntime {ort.__version__}",
        "threads": 2,
        "phrases": len(PHRASES),
        "atlas_cards": len(cards),
        "load_model_tokenizer_ms": round((loaded - start) * 1000, 1),
        "atlas_index_cold_ms": round((indexed - index_start) * 1000, 1),
        "30_queries_after_index_ms": round((done - indexed) * 1000, 1),
        "end_to_end_cold_ms": round((done - start) * 1000, 1),
        "query_ms_each_after_index": round((done - indexed) * 1000 / len(PHRASES), 2),
        "rss_max_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "interpretation": "Technique uniquement. Les suggestions et similarités ne sont ni vérité terrain ni qualité validée.",
        "suggestions": ranked,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    Path("e5-encoder-benchmark.json").write_text(rendered + "\n")
    summary = (
        "## E5-small encoder — mesure CPU runner GitHub\n\n"
        f"- Index Atlas froid : {report['atlas_index_cold_ms']} ms ({report['atlas_cards']} fiches)\n"
        f"- 30 requêtes après index : {report['30_queries_after_index_ms']} ms "
        f"({report['query_ms_each_after_index']} ms/phrase)\n"
        f"- Chargement modèle/tokenizer : {report['load_model_tokenizer_ms']} ms\n"
        f"- Bout-en-bout froid : {report['end_to_end_cold_ms']} ms; RSS max {report['rss_max_mib']} MiB\n\n"
        "Mesure technique sur runner Linux CI; pas une mesure téléphone ni une mesure de justesse.\n"
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(rendered)
    print(
        "::notice title=E5-small benchmark::"
        f"Atlas cold {report['atlas_index_cold_ms']} ms; 30 queries {report['30_queries_after_index_ms']} ms "
        f"({report['query_ms_each_after_index']} ms/query); end-to-end {report['end_to_end_cold_ms']} ms; "
        f"RSS {report['rss_max_mib']} MiB"
    )


if __name__ == "__main__":
    main()
