"""Exploratory E5 retrieval and abstention tests on the approved 100-item lot."""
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
    card_by_id = {card["id"]: card for card in cards}
    evaluated: list[dict] = []
    oui_diagnostics: list[dict] = []
    missing_expected_cards = 0
    oui_number = 0
    for row in cases:
        vector = embed(row["text"], "query: ")
        scores = card_vectors @ vector
        order = np.argsort(-scores)
        first, second = int(order[0]), int(order[1])
        top_score = float(scores[first])
        margin = top_score - float(scores[second])
        top_id = ids[first]
        record = {"label": row["label"], "top_score": top_score, "margin": margin, "top_id": top_id}
        if row["label"] == "OUI":
            oui_number += 1
            expected = row.get("card_id", "")
            if expected not in ids:
                missing_expected_cards += 1
                continue
            rank = int(np.where(order == ids.index(expected))[0][0]) + 1
            record["expected_card_id"] = expected
            record["expected_rank"] = rank
            target_score = float(scores[ids.index(expected)])
            record["target_score"] = target_score
            top3 = [
                {"id": ids[int(i)], "title": card_by_id[ids[int(i)]]['title'], "score": round(float(scores[int(i)]), 4)}
                for i in order[:3]
            ]
            oui_diagnostics.append({
                "case": oui_number,
                "expected_id": expected,
                "expected_title": card_by_id[expected]["title"],
                "rank": rank,
                "top_score": round(top_score, 4),
                "target_score": round(target_score, 4),
                "top1_margin": round(margin, 4),
                "top3": top3,
            })
        evaluated.append(record)

    if missing_expected_cards:
        raise ValueError(f"{missing_expected_cards} fiche(s) OUI absente(s) de l'Atlas épinglé")
    done = time.perf_counter()
    hits1 = sum(item["rank"] == 1 for item in oui_diagnostics)
    hits3 = sum(item["rank"] <= 3 for item in oui_diagnostics)
    hits5 = sum(item["rank"] <= 5 for item in oui_diagnostics)
    mrr = sum(1 / item["rank"] for item in oui_diagnostics) / len(oui_diagnostics)

    # Fixed exploratory policy grid, not calibrated or selected on an independent development set.
    rule_results = []
    for threshold, margin_required, lexical_required in [
        (0.80, 0.00, False),
        (0.84, 0.00, False),
        (0.88, 0.00, False),
        (0.84, 0.02, False),
    ]:
        accepted = [item for item in evaluated if item["top_score"] >= threshold and item["margin"] >= margin_required]
        true_oui = [item for item in accepted if item["label"] == "OUI"]
        false_non = sum(item["label"] == "NON" for item in accepted)
        false_backlog = sum(item["label"] == "BACKLOG_CATALOGUE" for item in accepted)
        correct_card = sum(item["expected_rank"] == 1 for item in true_oui)
        rule_results.append({
            "rule": f"top_score>={threshold:.2f} and margin>={margin_required:.2f}",
            "accepted_as_oui": len(accepted),
            "true_oui": len(true_oui),
            "false_oui_on_non": false_non,
            "false_oui_on_backlog": false_backlog,
            "abstained_oui": 9 - len(true_oui),
            "exact_target_card_among_accepted_oui": correct_card,
            "precision_of_oui_accepts": round(len(true_oui) / len(accepted), 4) if accepted else None,
            "recall_of_oui": round(len(true_oui) / 9, 4),
        })

    top_by_label = {label: [] for label in ("OUI", "NON", "BACKLOG_CATALOGUE")}
    margins_by_label = {label: [] for label in top_by_label}
    for item in evaluated:
        top_by_label[item["label"]].append(item["top_score"])
        margins_by_label[item["label"]].append(item["margin"])
    report = {
        "model": "intfloat/multilingual-e5-small ONNX qint8 AVX512 VNNI",
        "model_revision": "6a0d452a575215f80b8f66276dd4ee5d504942c6",
        "model_sha256": sha256(model),
        "tokenizer_sha256": sha256(tokenizer_path),
        "runtime": f"onnxruntime {ort.__version__} CPU; 2 intra-op threads",
        "cpu": cpu_name(),
        "os": platform.platform(),
        "atlas_cards": len(cards),
        "user_lot_counts": {label: sum(row["label"] == label for row in cases) for label in top_by_label},
        "positive_known_card_retrieval": {
            "n": len(oui_diagnostics), "hit_at_1": hits1, "hit_at_3": hits3, "hit_at_5": hits5,
            "mrr": round(mrr, 4),
        },
        "top_similarity_by_label": {label: quantiles(values) for label, values in top_by_label.items()},
        "top1_margin_by_label": {label: quantiles(values) for label, values in margins_by_label.items()},
        "exploratory_abstention_rules": rule_results,
        "oui_case_diagnostics_without_text": oui_diagnostics,
        "model_tokenizer_atlas_load_ms": round((loaded - start) * 1000, 1),
        "load_and_atlas_index_ms": round((index_ready - start) * 1000, 1),
        "lot_inference_ms": round((done - index_ready) * 1000, 1),
        "rss_max_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "caveats": [
            "Exploratory threshold grid is not calibrated and not selected for deployment.",
            "Small user lot; no generalization or tri-class accuracy claim.",
            "Embedding threshold can gate OUI vs review, but cannot by itself distinguish NON from BACKLOG_CATALOGUE.",
            "No training, fine-tuning, or gold usage.",
            "Report contains no phrase text; OUI diagnostics list only Atlas card IDs/titles and ranks.",
        ],
    }
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    Path("e5-quality-aggregate.json").write_text(output)
    rule_summary = "; ".join(
        f"{item['rule']}: oui={item['true_oui']}, FP-NON={item['false_oui_on_non']}, "
        f"FP-BACKLOG={item['false_oui_on_backlog']}"
        for item in rule_results
    )
    misses = [item for item in oui_diagnostics if item["rank"] > 1]
    miss_summary = "; ".join(
        f"OUI#{item['case']} target={item['expected_id']}@{item['rank']} top="
        + ",".join(candidate["id"] for candidate in item["top3"])
        for item in misses
    ) or "aucun"
    summary = (
        "## E5-small — lot utilisateur; diagnostic OUI et règles exploratoires\n\n"
        f"Récupération OUI connue : Hit@1 {hits1}/9, Hit@3 {hits3}/9, Hit@5 {hits5}/9, MRR {mrr:.4f}.\n\n"
        f"Seuils (exploratoires, non calibrés) : {rule_summary}.\n\n"
        f"Cas OUI dont la cible n’est pas top 1 (sans texte) : {miss_summary}.\n\n"
        "Les règles ne font qu’accepter OUI ou s’abstenir; elles ne séparent pas automatiquement NON de BACKLOG. Aucun texte de phrase n’est inclus.\n"
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(summary)
    print(
        "::notice title=E5 quality and abstention::"
        f"OUI hit@1/3/5 {hits1}/{hits3}/{hits5} of 9; MRR {mrr:.4f}; "
        f"rules {rule_summary}; misses {miss_summary}; cpu {cpu_name()}; no tri-class claim."
    )


if __name__ == "__main__":
    main()
