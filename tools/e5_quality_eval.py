"""Exploratory, no-training E5 retrieval evaluation on the approved 100-item user lot."""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import os
import platform
import resource
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from encoder_benchmark_data import atlas_cards
from tokenizers import Tokenizer


def load_cases() -> list[dict[str, str]]:
    payload = os.environ.get("QUALITY_PAYLOAD_B64", "")
    if not payload:
        raise ValueError("QUALITY_PAYLOAD_B64 est vide")
    decoded = gzip.decompress(base64.b64decode(payload, validate=True)).decode("utf-8")
    cases = [json.loads(line) for line in decoded.splitlines() if line.strip()]
    counts = {label: sum(row.get("label") == label for row in cases) for label in ("OUI", "NON", "BACKLOG_CATALOGUE")}
    if counts != {"OUI": 9, "NON": 50, "BACKLOG_CATALOGUE": 41}:
        raise ValueError(f"Lot non conforme aux effectifs validés attendus: {counts}")
    if any(not isinstance(row.get("text"), str) or not row["text"].strip() for row in cases):
        raise ValueError("Le lot contient une phrase vide")
    return cases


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


def quantiles(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"min": None, "median": None, "p90": None, "max": None}
    data = np.asarray(values, dtype=np.float64)
    return {
        "min": round(float(np.min(data)), 4),
        "median": round(float(np.median(data)), 4),
        "p90": round(float(np.quantile(data, 0.9)), 4),
        "max": round(float(np.max(data)), 4),
    }


def main() -> None:
    cases = load_cases()
    model = Path(os.environ["E5_MODEL_PATH"])
    tokenizer_path = Path(os.environ["E5_TOKENIZER_PATH"])
    atlas_root = Path(os.environ["ATLAS_DIR"])
    start = time.perf_counter()
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=256)
    cards = atlas_cards(atlas_root)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ort.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    inputs = {item.name: item for item in session.get_inputs()}
    if "input_ids" not in inputs or "attention_mask" not in inputs:
        raise RuntimeError(f"Entrées ONNX inattendues: {list(inputs)}")
    output_name = session.get_outputs()[0].name
    loaded = time.perf_counter()

    def embed(text: str, prefix: str) -> np.ndarray:
        encoded = tokenizer.encode(prefix + text)
        feed = {
            "input_ids": np.asarray([encoded.ids], dtype=np.int64),
            "attention_mask": np.asarray([encoded.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in inputs:
            feed["token_type_ids"] = np.asarray([encoded.type_ids], dtype=np.int64)
        raw = np.asarray(session.run([output_name], feed)[0], dtype=np.float32)
        if raw.ndim == 3:
            mask = np.asarray(feed["attention_mask"], dtype=np.float32)[..., None]
            vector = (raw * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
        elif raw.ndim == 2:
            vector = raw
        else:
            raise RuntimeError(f"Sortie ONNX inattendue: {raw.shape}")
        vector = vector.reshape(-1)
        if vector.size != 384 or not np.isfinite(vector).all():
            raise RuntimeError(f"Vecteur invalide (dimension {vector.size})")
        norm = float(np.linalg.norm(vector))
        if norm <= 1e-12:
            raise RuntimeError("Vecteur nul")
        return vector / norm

    card_vectors = np.vstack([embed(card["text"], "passage: ") for card in cards])
    index_ready = time.perf_counter()
    ids = [card["id"] for card in cards]
    positive_ranks: list[int] = []
    positive_top_scores: list[float] = []
    negative_top_scores: dict[str, list[float]] = {"NON": [], "BACKLOG_CATALOGUE": []}
    missing_expected_cards = 0
    for row in cases:
        vector = embed(row["text"], "query: ")
        scores = card_vectors @ vector
        order = np.argsort(-scores)
        if row["label"] == "OUI":
            expected = row.get("card_id", "")
            if expected not in ids:
                missing_expected_cards += 1
                continue
            positive_ranks.append(int(np.where(order == ids.index(expected))[0][0]) + 1)
            positive_top_scores.append(float(scores[order[0]]))
        else:
            negative_top_scores[row["label"]].append(float(scores[order[0]]))

    if missing_expected_cards:
        raise ValueError(f"{missing_expected_cards} fiche(s) OUI de référence absente(s) de l'Atlas épinglé")
    done = time.perf_counter()
    hits1 = sum(rank == 1 for rank in positive_ranks)
    hits3 = sum(rank <= 3 for rank in positive_ranks)
    hits5 = sum(rank <= 5 for rank in positive_ranks)
    mrr = sum(1 / rank for rank in positive_ranks) / max(len(positive_ranks), 1)
    report = {
        "model": "intfloat/multilingual-e5-small ONNX qint8 AVX512 VNNI",
        "model_revision": "6a0d452a575215f80b8f66276dd4ee5d504942c6",
        "model_sha256": sha256(model),
        "tokenizer_sha256": sha256(tokenizer_path),
        "runtime": f"onnxruntime {ort.__version__} CPU; 2 intra-op threads",
        "cpu": cpu_name(),
        "os": platform.platform(),
        "atlas_cards": len(cards),
        "user_lot_counts": {label: sum(row["label"] == label for row in cases) for label in ("OUI", "NON", "BACKLOG_CATALOGUE")},
        "positive_known_card_retrieval": {
            "n": len(positive_ranks),
            "hit_at_1": hits1,
            "hit_at_3": hits3,
            "hit_at_5": hits5,
            "mrr": round(mrr, 4),
            "rank_median": round(float(np.median(positive_ranks)), 2) if positive_ranks else None,
            "rank_p90": round(float(np.quantile(positive_ranks, 0.9)), 2) if positive_ranks else None,
        },
        "top_similarity_by_user_label": {
            "OUI": quantiles(positive_top_scores),
            "NON": quantiles(negative_top_scores["NON"]),
            "BACKLOG_CATALOGUE": quantiles(negative_top_scores["BACKLOG_CATALOGUE"]),
        },
        "model_tokenizer_atlas_load_ms": round((loaded - start) * 1000, 1),
        "load_and_atlas_index_ms": round((index_ready - start) * 1000, 1),
        "lot_inference_ms": round((done - index_ready) * 1000, 1),
        "rss_max_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "caveats": [
            "Exploratory ranking evaluation only; no training, fine-tuning, or threshold selection.",
            "Hit@k only measures retrieval of the user-accepted Atlas card on OUI examples.",
            "NON and BACKLOG_CATALOGUE similarities are score distributions, not tri-class accuracy or abstention performance.",
            "Small lot; not a gold benchmark and not a claim of generalization.",
            "No text or per-example output is included in this report.",
        ],
    }
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    Path("e5-quality-aggregate.json").write_text(output)
    score_lines = []
    for label, values in [("OUI", positive_top_scores), *negative_top_scores.items()]:
        stats = quantiles(values)
        score_lines.append(f"{label}: médiane {stats['median']}, P90 {stats['p90']}")
    score_summary = "; ".join(score_lines)
    summary = (
        "## E5-small — évaluation exploratoire du lot utilisateur (sans entraînement)\n\n"
        f"OUI, recherche de fiche connue : Hit@1 {hits1}/{len(positive_ranks)}, "
        f"Hit@3 {hits3}/{len(positive_ranks)}, Hit@5 {hits5}/{len(positive_ranks)}, MRR {mrr:.4f}.\n\n"
        f"Meilleur score de similarité par classe (médiane/P90) : {score_summary}.\n\n"
        f"Atlas {len(cards)} fiches · chargement/index {report['load_and_atlas_index_ms']} ms · "
        f"lot inféré {report['lot_inference_ms']} ms · RSS {report['rss_max_mib']} MiB.\n\n"
        "NON et BACKLOG_CATALOGUE : les scores sont seulement descriptifs; aucune règle d’abstention ni précision tri-classe n’est évaluée. Aucun texte ni détail par phrase n’est inclus.\n"
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(summary)
    print(
        "::notice title=E5 quality exploratory::"
        f"OUI known card hit@1 {hits1}/{len(positive_ranks)}, hit@3 {hits3}/{len(positive_ranks)}, "
        f"hit@5 {hits5}/{len(positive_ranks)}, MRR {mrr:.4f}; "
        f"top-score medians OUI/NON/BACKLOG: {quantiles(positive_top_scores)['median']}/"
        f"{quantiles(negative_top_scores['NON'])['median']}/"
        f"{quantiles(negative_top_scores['BACKLOG_CATALOGUE'])['median']}; "
        f"P90 OUI/NON/BACKLOG: {quantiles(positive_top_scores)['p90']}/"
        f"{quantiles(negative_top_scores['NON'])['p90']}/"
        f"{quantiles(negative_top_scores['BACKLOG_CATALOGUE'])['p90']}; CPU {cpu_name()}; no tri-class quality claim."
    )


if __name__ == "__main__":
    main()
