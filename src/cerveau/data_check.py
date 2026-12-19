"""Contrôle basique des fichiers d'exemples versionnés."""

import json
from pathlib import Path


def main() -> None:
    samples = Path("data/samples")
    files = list(samples.glob("*.jsonl")) if samples.exists() else []
    seen: set[str] = set()
    count = 0
    for path in files:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            item = json.loads(line)
            text = item.get("text", "").strip()
            if not text:
                raise ValueError(f"{path}:{line_no}: texte vide")
            if text in seen:
                raise ValueError(f"doublon détecté dans {path}:{line_no}")
            seen.add(text)
            count += 1
    print(f"{count} exemple(s) JSONL validé(s) ; aucun corpus annoté n'est fourni.")


if __name__ == "__main__":
    main()
