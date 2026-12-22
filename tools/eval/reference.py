"""Run the pinned Lectura baseline without copying its fixtures into this repository."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

PINNED_COMMIT = "e563bbbdea5553ec62842a0e1a7b214bffeb1fd4"


def load_ref(path: Path):
    module_path = path / "tools/preplanificateur/ref.py"
    if not module_path.is_file():
        raise FileNotFoundError(f"{module_path} introuvable; fournir le checkout Lectura épinglé")
    spec = importlib.util.spec_from_file_location("lectura_preplan_ref", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("impossible de charger ref.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run(root: Path) -> dict:
    root = root.resolve()
    commit = (
        __import__("subprocess")
        .check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True)
        .strip()
    )
    if commit != PINNED_COMMIT:
        raise ValueError(f"Référence non épinglée : {commit}; attendu {PINNED_COMMIT}")
    ref = load_ref(root)
    corpus = json.loads(
        (root / "tests/fixtures/preplanificateur/corpus.json").read_text(encoding="utf-8")
    )
    expected = json.loads(
        (root / "tests/fixtures/preplanificateur/attendu.json").read_text(encoding="utf-8")
    )
    entries = ref.load_entries(root / "tests/fixtures/holo/atlas-declencheurs-400.json")
    lexicon = ref.load_emotion_words()
    exact = tp = fp = fn = 0
    rows = []
    for item in corpus:
        placements, stats = ref.preplan(item["texte"], entries, lexicon)
        actual = [row["id"] for row in placements]
        wanted = expected.get(item["id"], {}).get("ids")
        if wanted is None:
            raise ValueError(f"Attendu absent pour {item['id']}")
        exact += actual == wanted
        a_set, w_set = set(actual), set(wanted)
        tp += len(a_set & w_set)
        fp += len(a_set - w_set)
        fn += len(w_set - a_set)
        rows.append(
            {
                "id": item["id"],
                "genre": item["genre"],
                "expected_ids": wanted,
                "actual_ids": actual,
                "exact_match": actual == wanted,
                "placements": len(actual),
                "stats": stats,
            }
        )
    return {
        "reference_commit": commit,
        "corpus_count": len(corpus),
        "exact_match_count": exact,
        "matching_unique_ids": tp,
        "extra_unique_ids": fp,
        "missing_unique_ids": fn,
        "cases": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lectura-root",
        type=Path,
        required=True,
        help="checkout initDV/Lectura à la révision exacte indiquée",
    )
    parser.add_argument("--json", type=Path, help="écrire le rapport JSON à ce chemin")
    args = parser.parse_args()
    report = run(args.lectura_root)
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.json:
        args.json.write_text(output, encoding="utf-8")
    print(f"Référence {report['reference_commit']} — {report['corpus_count']} cas")
    print(
        f"Accord exact avec attendu.json : {report['exact_match_count']}/{report['corpus_count']}"
    )
    print(
        f"Accord des identifiants de fiches (non métrique gold) : "
        f"accord={report['matching_unique_ids']} désaccords-sortie={report['extra_unique_ids']} "
        f"attendus-absents={report['missing_unique_ids']}"
    )
    print("Ces accords mesurent la reproductibilité des fixtures, pas une qualité humaine/gold.")


if __name__ == "__main__":
    main()
