"""Validation, dédoublonnage et partition sûre des annotations en données apprenables."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

REASONS = {
    "placed",
    "simple_mention",
    "recently_shown",
    "too_close",
    "out_of_context",
    "weak_trigger",
    "ambiguity",
    "user_blocked",
    "force_conflict",
    "quota_reached",
    "unspecified",
}
MODES = {"auto", "technique", "recit"}


def text_key(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", folded).strip()


def digest(text: str) -> str:
    return hashlib.sha256(text_key(text).encode("utf-8")).hexdigest()


def read_jsonl(path: Path, allow_gold: bool = False) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path}:{line_no}: JSON invalide: {error}") from error
        validate_annotation(record, f"{path}:{line_no}", allow_gold=allow_gold)
        rows.append(record)
    return rows


def validate_annotation(record: dict[str, Any], label: str, allow_gold: bool = False) -> None:
    required = {
        "schema_version",
        "text",
        "context_mode",
        "candidates",
        "decision",
        "reason",
        "source",
        "annotator",
        "date",
    }
    if not isinstance(record, dict) or not required.issubset(record):
        raise ValueError(f"{label}: champs requis manquants")
    if (
        record["schema_version"] != "1.0"
        or not isinstance(record["text"], str)
        or not text_key(record["text"])
    ):
        raise ValueError(f"{label}: version ou texte invalide")
    if record["context_mode"] not in MODES:
        raise ValueError(f"{label}: context_mode invalide")
    if not isinstance(record["candidates"], list) or not isinstance(record["decision"], dict):
        raise TypeError(f"{label}: candidats/décision invalides")
    if record.get("reason_code") not in REASONS:
        raise ValueError(f"{label}: reason_code invalide ou manquant")
    if not isinstance(record.get("source"), dict) or not record["source"].get("license"):
        raise ValueError(f"{label}: licence source obligatoire")
    if str(record["source"]["license"]).strip().casefold() in {
        "à documenter",
        "a documenter",
        "unknown",
        "inconnue",
    }:
        raise ValueError(f"{label}: provenance/licence à vérifier avant inclusion dans les données")
    is_gold = record["source"].get("kind") == "gold" or record.get("split") == "gold"
    if is_gold and not allow_gold:
        raise ValueError(f"{label}: le jeu d’or est interdit dans le pool d’entraînement")
    if allow_gold and record["source"].get("kind") != "gold":
        raise ValueError(f"{label}: une entrée du fichier d’or doit être marquée source.kind=gold")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def build(
    input_path: Path, gold_path: Path, output_dir: Path, seed: int, validation_ratio: float
) -> dict[str, Any]:
    if not 0 < validation_ratio <= 0.5:
        raise ValueError("validation_ratio doit être entre 0 et 0.5 inclus")
    if input_path.resolve() == gold_path.resolve():
        raise ValueError("Le fichier du jeu d’or ne peut jamais être une entrée d’entraînement")
    rows = read_jsonl(input_path)
    gold = read_jsonl(gold_path, allow_gold=True)
    gold_hashes = {digest(row["text"]) for row in gold}
    unique: dict[str, dict[str, Any]] = {}
    duplicates = 0
    for row in rows:
        key = digest(row["text"])
        if key in gold_hashes:
            raise ValueError(
                "Fuite détectée : un texte du jeu d’or apparaît dans le pool d’entraînement"
            )
        if key in unique:
            duplicates += 1
            continue
        unique[key] = row
    groups: dict[str, list[str]] = {}
    for text_hash, row in unique.items():
        source = row.get("source", {})
        source_group = row.get("source_id") or source.get("source_id") or source.get("uri")
        # Un source commun (ex. une même vidéo) reste dans une seule partition.
        group_id = (
            hashlib.sha256(str(source_group).encode("utf-8")).hexdigest()
            if source_group
            else text_hash
        )
        groups.setdefault(group_id, []).append(text_hash)
    group_items = list(groups.items())
    random.Random(seed).shuffle(group_items)
    target_validation = int(len(unique) * validation_ratio)
    if len(unique) >= 2:
        target_validation = max(1, min(len(unique) - 1, target_validation))
    validation_keys: set[str] = set()
    for _, group_hashes in group_items:
        if len(validation_keys) >= target_validation or len(validation_keys) + len(
            group_hashes
        ) >= len(unique):
            continue
        validation_keys.update(group_hashes)
    train_rows, validation_rows = [], []
    for key, row in unique.items():
        (validation_rows if key in validation_keys else train_rows).append(row)
    train_hashes = {digest(row["text"]) for row in train_rows}
    validation_hashes = {digest(row["text"]) for row in validation_rows}
    if (
        train_hashes & validation_hashes
        or train_hashes & gold_hashes
        or validation_hashes & gold_hashes
    ):
        raise AssertionError("Fuite entre partitions détectée")
    output_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(output_dir / "train.jsonl", train_rows)
    write_jsonl(output_dir / "validation.jsonl", validation_rows)
    reasons = Counter(row["reason_code"] for row in rows)
    train_reasons = Counter(row["reason_code"] for row in train_rows)
    validation_reasons = Counter(row["reason_code"] for row in validation_rows)
    train_modes = Counter(row["context_mode"] for row in train_rows)
    validation_modes = Counter(row["context_mode"] for row in validation_rows)
    report = {
        "seed": seed,
        "validation_ratio": validation_ratio,
        "input_records": len(rows),
        "deduplicated_records": len(unique),
        "duplicates_removed": duplicates,
        "train_records": len(train_rows),
        "validation_records": len(validation_rows),
        "gold_records_separate": len(gold),
        "gold_never_in_train": True,
        "reason_counts": dict(sorted(reasons.items())),
        "train_reason_counts": dict(sorted(train_reasons.items())),
        "validation_reason_counts": dict(sorted(validation_reasons.items())),
        "train_context_counts": dict(sorted(train_modes.items())),
        "validation_context_counts": dict(sorted(validation_modes.items())),
        "source_groups": len(groups),
        "validation_group_limited": len(unique) >= 2 and not validation_rows,
        "train_sha256": sorted(train_hashes),
        "validation_sha256": sorted(validation_hashes),
        "gold_sha256": sorted(gold_hashes),
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/annotations.jsonl"))
    parser.add_argument("--gold", type=Path, default=Path("data/gold/or.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/splits"))
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--validation-ratio", type=float, default=0.2)
    args = parser.parse_args()
    report = build(args.input, args.gold, args.output, args.seed, args.validation_ratio)
    print(
        f"Données validées : {report['deduplicated_records']} uniques ; train={report['train_records']} "
        f"validation={report['validation_records']} ; or séparé={report['gold_records_separate']}"
    )


if __name__ == "__main__":
    main()
