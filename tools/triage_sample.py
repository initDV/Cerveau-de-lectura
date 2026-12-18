"""Prepare and evaluate a small, local NON/BACKLOG triage sample.

Never sends or prints source text. Input/output remain local files; no labels
are changed and no training is performed.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from cerveau.catalogue_triage import (
    CatalogueLabel,
    Coverage,
    NegativeReason,
    TriageEvidence,
    classify_catalogue_status,
)

LABELS = {"OUI", "NON", "BACKLOG_CATALOGUE"}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON invalide ligne {line_no}: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise TypeError(f"La ligne {line_no} doit contenir un objet JSON")
            rows.append(row)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def prepare(args: argparse.Namespace) -> int:
    rows = read_jsonl(args.input)
    normalized = []
    seen = set()
    for index, row in enumerate(rows, 1):
        text = row.get("text", row.get("texte"))
        item_id = row.get("item_id", row.get("text_id", row.get("phrase_numero", str(index))))
        label = row.get("reference_label", row.get("label"))
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Ligne {index}: texte manquant (champ text ou texte)")
        if label not in LABELS:
            raise ValueError(f"Ligne {index}: reference_label/label doit être l'un de {sorted(LABELS)}")
        if str(item_id) in seen:
            raise ValueError(f"Ligne {index}: item_id dupliqué")
        seen.add(str(item_id))
        normalized.append({"item_id": str(item_id), "text": text, "reference_label": label})
    if args.count < 10 or args.count > 20:
        raise ValueError("Le nombre de cas doit être compris entre 10 et 20")
    if len(normalized) < args.count:
        raise ValueError(f"Seulement {len(normalized)} lignes admissibles; {args.count} demandées")

    # Stratify when possible so a tiny random sample does not omit a class.
    buckets = {label: [row for row in normalized if row["reference_label"] == label] for label in LABELS}
    rng = random.Random(args.seed)
    selected: list[dict[str, Any]] = []
    nonempty = [label for label, bucket in buckets.items() if bucket]
    for label in sorted(nonempty):
        rng.shuffle(buckets[label])
    while len(selected) < args.count:
        available = [label for label in sorted(nonempty) if buckets[label]]
        if not available:
            break
        for label in available:
            if len(selected) == args.count:
                break
            selected.append(buckets[label].pop())
    result = []
    for row in selected:
        result.append({
            **row,
            "reason_code": None,
            "triage_evidence": {
                "topic_evidence_code": None,
                "negative_reason_code": None,
                "atlas_coverage": {
                    "status": "unknown",
                    "atlas_revision": None,
                    "scope_code": "",
                    "check_method": "not_checked",
                    "query_code": None,
                    "matching_card_ids": [],
                    "reviewer_code": None,
                },
            },
        })
    write_jsonl(args.output, result)
    print(f"Échantillon local créé: {len(result)} cas; distribution de référence: {dict(Counter(r['reference_label'] for r in result))}")
    print("Le fichier contient le texte source; ne pas le committer ni le joindre à un ticket/artefact.")
    return 0


def evaluate(args: argparse.Namespace) -> int:
    rows = read_jsonl(args.input)
    if not 10 <= len(rows) <= 20:
        raise ValueError(f"L'évaluation attend 10–20 cas annotés; reçu {len(rows)}")
    confusion: Counter[tuple[str, str]] = Counter()
    predicted_counts: Counter[str] = Counter()
    for index, row in enumerate(rows, 1):
        label = row.get("reference_label")
        if label not in LABELS:
            raise ValueError(f"Ligne {index}: référence absente ou invalide")
        evidence = row.get("triage_evidence")
        if not isinstance(evidence, dict):
            raise TypeError(f"Ligne {index}: triage_evidence manquant")
        negative = evidence.get("negative_reason_code")
        try:
            negative_reason = NegativeReason(negative) if negative else None
            if negative_reason is None and row.get("reason_code") in {item.value for item in NegativeReason}:
                negative_reason = NegativeReason(row["reason_code"])
            coverage = Coverage(evidence.get("atlas_coverage", {}).get("status", "unknown"))
        except ValueError as exc:
            raise ValueError(f"Ligne {index}: code de motif ou couverture inconnu") from exc
        atlas = evidence.get("atlas_coverage", {})
        result = classify_catalogue_status(TriageEvidence(
            negative_reason=negative_reason,
            topic_evidence=evidence.get("topic_evidence_code"),
            coverage=coverage,
            matching_atlas_ids=tuple(atlas.get("matching_card_ids", [])),
        ))
        predicted = result.label.value
        predicted_counts[predicted] += 1
        confusion[(label, predicted)] += 1
    prediction_labels = ["NON", "BACKLOG_CATALOGUE", CatalogueLabel.A_VERIFIER.value]
    in_scope_references = ("NON", "BACKLOG_CATALOGUE")
    out_of_scope = Counter(row["reference_label"] for row in rows if row["reference_label"] == "OUI")
    report = {
        "evaluation_type": "rule_consistency_check_on_curated_sample",
        "n_total": len(rows),
        "triage_scope_reference_labels": list(in_scope_references),
        "n_in_scope": sum(row["reference_label"] in in_scope_references for row in rows),
        "excluded_out_of_scope_reference_counts": dict(out_of_scope),
        "predicted_counts_all_rows": dict(predicted_counts),
        "confusion_reference_by_prediction_in_scope": {
            reference: {prediction: confusion[(reference, prediction)] for prediction in prediction_labels}
            for reference in in_scope_references
        },
        "caveat": "Contrôle de cohérence sur des cas dont les preuves ont été enrichies pour cette règle; ce n'est pas une évaluation indépendante de qualité. OUI est hors du périmètre et exclu de la matrice NON/BACKLOG. Aucun résultat n'est une validation produit ni une calibration. Aucune phrase n'est incluse.",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare_parser = subparsers.add_parser("prepare", help="tirer et initialiser un échantillon local de 10–20 lignes")
    prepare_parser.add_argument("--input", type=Path, required=True, help="JSONL local avec text/texte, item ID et label de référence")
    prepare_parser.add_argument("--output", type=Path, required=True, help="nouveau JSONL local à compléter")
    prepare_parser.add_argument("--count", type=int, default=12)
    prepare_parser.add_argument("--seed", type=int, default=20261217)
    prepare_parser.set_defaults(func=prepare)
    eval_parser = subparsers.add_parser("evaluate", help="évaluer localement les preuves saisies; n'affiche que des agrégats")
    eval_parser.add_argument("--input", type=Path, required=True)
    eval_parser.set_defaults(func=evaluate)
    args = parser.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Erreur: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
