"""Diagnostic de couverture/équilibre et priorités, sans métrique de qualité modèle."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def diagnose(path: Path, target_texts: int = 300) -> dict[str, Any]:
    rows = []
    if path.exists():
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as error:
                    raise ValueError(f"{path}:{n}: JSON invalide") from error
    user = [row for row in rows if row.get("scope", "user") == "user"]
    labels = Counter()
    reasons = Counter()
    contexts = Counter(row.get("context_mode", "non renseigné") for row in user)
    licenses = Counter(row.get("source", {}).get("license", "non renseignée") for row in user)
    for row in user:
        for candidate in row.get("placements", []):
            labels[candidate.get("decision", "non renseigné")] += 1
            if candidate.get("decision") == "refused":
                reasons[candidate.get("reason", "unspecified")] += 1
    count = len({row.get("text_id", row.get("text")) for row in user})
    priorities = []
    if count < 150:
        priorities.append(f"Annoter {150-count} texte(s) utilisateur supplémentaires pour atteindre le repère de 150 textes d’Éclair.")
    if count < target_texts:
        priorities.append(f"Continuer jusqu’à {target_texts} textes pour le lot de départ Lite.")
    if len(set(licenses) - {"non renseignée", "à documenter", "unknown", "inconnue"}) == 0:
        priorities.append("Documenter la provenance/licence des textes avant d’inclure les données dans le pipeline.")
    if len(labels) < 2:
        priorities.append("Ajouter des exemples positifs et négatifs explicites; couverture de décision trop faible.")
    report = {"user_texts": count, "target_texts": target_texts, "candidate_decisions": dict(sorted(labels.items())),
              "refusal_reasons": dict(sorted(reasons.items())), "context_modes": dict(sorted(contexts.items())),
              "source_licenses": dict(sorted(licenses.items())), "gold_in_training": False,
              "quality_metrics": None, "priorities": priorities}
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/annotations/annotations.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/annotations/dataset-diagnostic.json"))
    parser.add_argument("--target", type=int, default=300)
    args = parser.parse_args()
    report = diagnose(args.input, args.target)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Diagnostic : {report['user_texts']}/{report['target_texts']} textes; aucun score de qualité calculé.")
    for priority in report["priorities"]:
        print(f"Priorité : {priority}")


if __name__ == "__main__":
    main()
