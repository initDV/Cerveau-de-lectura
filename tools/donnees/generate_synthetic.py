"""Produit un petit lot synthétique étiqueté pour tester le pipeline, jamais un gold."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

CASES = [
    ("Le mot BANAL apparaît une fois dans un titre.", "reject", "weak_trigger"),
    ("Android est cité dans une liste de plateformes.", "reject", "simple_mention"),
    ("Le cycle de vie Android et ses composants sont expliqués.", "accept", "placed"),
    ("Elle est triste après la nouvelle.", "reject", "out_of_context"),
    ("La table est près de la page.", "reject", "weak_trigger"),
    ("La programmation du festival commence demain.", "reject", "out_of_context"),
    ("Le comportement du système est dynamique.", "reject", "ambiguity"),
    ("CPU-040 apparaît dans un fragment HTML sans explication du TLB.", "reject", "simple_mention"),
    ("INFO-019 est cité dans un commentaire JavaScript.", "reject", "simple_mention"),
    ("Le TLB traduit les adresses virtuelles à l'aide des tables de pages.", "accept", "placed"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic/rare-cases.jsonl"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        for i, (text, action, reason) in enumerate(CASES, 1):
            record = {
                "schema_version": "1.0",
                "text": text,
                "context_mode": "auto",
                "candidates": [],
                "decision": {"action": action, "card_id": ""},
                "reason_code": reason,
                "reason": "Cas synthétique de test ; validation humaine requise.",
                "source": {"kind": "synthetic", "license": "original"},
                "annotator": "generator",
                "date": date.today().isoformat(),
                "synthetic": True,
                "synthetic_id": f"rare-{i:02d}",
            }
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"{len(CASES)} cas synthétiques exportés vers {args.output}; validation humaine requise.")


if __name__ == "__main__":
    main()
