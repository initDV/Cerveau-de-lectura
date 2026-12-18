"""Compare E5-small et MiniLM sur un index Atlas et 30 requêtes fixes, CPU only."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import time
from pathlib import Path

import numpy as np
from encoder_benchmark_data import PHRASES, atlas_cards
from tokenizers import Tokenizer

ATLAS = Path(os.environ["ATLAS_DIR"])
ENCODER = os.environ["ENCODER"]
TOKENIZER_PATH = Path(os.environ["TOKENIZER_PATH"])


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def main() -> None:
    start = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    cards = atlas_cards(ATLAS)
    if ENCODER == "e5":
        import onnxruntime as ort

        model_path = Path(os.environ["E5_MODEL_PATH"])
        tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        session = ort.InferenceSession(str(model_path), sess_options=options, providers=["CPUExecutionProvider"])
        model_inputs = {item.name: item for item in session.get_inputs()}
        if "input_ids" not in model_inputs or "attention_mask" not in model_inputs:
            raise RuntimeError(f"Entrées E5 ONNX inattendues: {list(model_inputs)}")
        output_name = session.get_outputs()[0].name
        runtime_name = f"onnxruntime {ort.__version__} CPU"

        def embed(text: str, card: bool) -> np.ndarray:
            encoded = tokenizer.encode(("passage: " if card else "query: ") + text)
            feed = {
                "input_ids": np.asarray([encoded.ids], dtype=np.int64),
                "attention_mask": np.asarray([encoded.attention_mask], dtype=np.int64),
            }
            if "token_type_ids" in model_inputs:
                feed["token_type_ids"] = np.asarray([encoded.type_ids], dtype=np.int64)
            raw = np.asarray(session.run([output_name], feed)[0], dtype=np.float32)
            if raw.ndim == 3:
                mask = np.asarray(feed["attention_mask"], dtype=np.float32)[..., None]
                vector = (raw * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
            elif raw.ndim == 2:
                vector = raw
            else:
                raise RuntimeError(f"Sortie E5 ONNX inattendue: {raw.shape}")
            vector = vector.reshape(-1)
            return normalize(vector)

        weights = model_path
    elif ENCODER == "minilm":
        from tflite_runtime.interpreter import Interpreter

        model_path = Path(os.environ["MINILM_MODEL_PATH"])
        tokenizer.enable_truncation(max_length=128)
        pad_id = tokenizer.token_to_id("[PAD]")
        tokenizer.enable_padding(length=128, pad_id=pad_id if pad_id is not None else 0)
        interpreter = Interpreter(model_path=str(model_path), num_threads=2)
        interpreter.allocate_tensors()
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()

        def find_input(fragment: str) -> dict:
            found = [item for item in input_details if fragment in item["name"].lower()]
            if len(found) != 1:
                raise RuntimeError(f"Entrée MiniLM {fragment} absente: {[x['name'] for x in input_details]}")
            return found[0]

        ids_input = find_input("input_ids")
        mask_input = find_input("attention_mask")

        def embed(text: str, card: bool) -> np.ndarray:
            encoded = tokenizer.encode(text)
            interpreter.set_tensor(ids_input["index"], np.asarray([encoded.ids], dtype=ids_input["dtype"]))
            interpreter.set_tensor(mask_input["index"], np.asarray([encoded.attention_mask], dtype=mask_input["dtype"]))
            interpreter.invoke()
            return normalize(np.asarray(interpreter.get_tensor(output_details[0]["index"]), dtype=np.float32).reshape(-1))

        weights = model_path
        runtime_name = "tflite-runtime CPU, 2 threads"
    else:
        raise ValueError("ENCODER doit valoir e5 ou minilm")

    loaded = time.perf_counter()
    index_start = time.perf_counter()
    card_vectors = np.vstack([embed(card["text"], True) for card in cards])
    indexed = time.perf_counter()
    query_started = time.perf_counter()
    query_vectors = [embed(text, False) for text in PHRASES]
    ranked = []
    for number, vector in enumerate(query_vectors, start=1):
        scores = card_vectors @ vector
        top = np.argsort(-scores)[:3]
        ranked.append({"phrase": number, "top3": [
            {"id": cards[int(i)]["id"], "title": cards[int(i)]["title"], "similarity": round(float(scores[i]), 4)}
            for i in top
        ]})
    done = time.perf_counter()
    query_time = done - query_started
    report = {
        "model": "intfloat/multilingual-e5-small ONNX qint8" if ENCODER == "e5" else "MiniLM-L12 multilingual TFLite int8",
        "encoder": ENCODER,
        "model_sha256": sha256(weights),
        "tokenizer_sha256": sha256(TOKENIZER_PATH),
        "runtime": runtime_name,
        "os": platform.platform(),
        "cpu": cpu_name(),
        "threads": 2,
        "phrases": len(PHRASES),
        "atlas_cards": len(cards),
        "load_model_tokenizer_and_atlas_ms": round((loaded - start) * 1000, 1),
        "atlas_index_cold_ms": round((indexed - index_start) * 1000, 1),
        "30_queries_after_index_ms": round(query_time * 1000, 1),
        "query_ms_each_after_index": round(query_time * 1000 / len(PHRASES), 2),
        "end_to_end_cold_ms": round((done - start) * 1000, 1),
        "rss_max_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "interpretation": "Mesure technique seulement; suggestions non validées et similarités non calibrées.",
        "suggestions": ranked,
    }
    out = Path(f"encoder-{ENCODER}-benchmark.json")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(
        f"::notice title={ENCODER} CPU comparison::"
        f"index cold {report['atlas_index_cold_ms']} ms; 30 queries {report['30_queries_after_index_ms']} ms "
        f"({report['query_ms_each_after_index']} ms/query); end-to-end {report['end_to_end_cold_ms']} ms; "
        f"RSS {report['rss_max_mib']} MiB; CPU {report['cpu']}"
    )


def normalize(raw: np.ndarray) -> np.ndarray:
    vector = np.asarray(raw, dtype=np.float32).reshape(-1)
    if vector.size != 384 or not np.isfinite(vector).all():
        raise RuntimeError(f"Vecteur invalide: dimensions={vector.size}")
    norm = float(np.linalg.norm(vector))
    if norm <= 1e-12:
        raise RuntimeError("Vecteur nul")
    return vector / norm


if __name__ == "__main__":
    main()
