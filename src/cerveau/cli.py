"""Commandes locales du projet."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _add_e5_commands(subparsers: argparse._SubParsersAction) -> None:
    tokens = subparsers.add_parser("tokens-reference", help="exporter les IDs du tokenizer épinglé en JSONL")
    tokens.add_argument("--tokenizer", type=Path, required=True)
    tokens.add_argument("--phrases", type=Path, required=True)
    tokens.add_argument("--sortie", type=Path, required=True)

    build = subparsers.add_parser("index-build", help="construire ou mettre à jour l'index E5 local")
    build.add_argument("--atlas-dir", type=Path, required=True)
    build.add_argument("--index", type=Path, required=True)
    build.add_argument("--representation", choices=(
        "titre", "titre_declencheurs", "titre_declencheurs_description"
    ), default="titre_declencheurs_description",
        help="seule titre_declencheurs_description est production; les autres sont des ablations")

    validate = subparsers.add_parser("index-validate", help="valider les empreintes d'un index E5")
    validate.add_argument("--atlas-dir", type=Path, required=True)
    validate.add_argument("--index", type=Path, required=True)
    validate.add_argument("--representation", choices=(
        "titre", "titre_declencheurs", "titre_declencheurs_description"
    ), default="titre_declencheurs_description")

    analyze = subparsers.add_parser("analyser", help="classer localement un fichier, une phrase par ligne")
    analyze.add_argument("input", type=Path)
    analyze.add_argument("--atlas-dir", type=Path, required=True)
    analyze.add_argument("--index", type=Path, required=True)
    analyze.add_argument(
        "--journal-jsonl",
        type=Path,
        default=Path.home() / ".local/share/cerveau/logs/analysis.jsonl",
    )
    analyze.add_argument(
        "--journal-texte",
        type=Path,
        default=Path.home() / ".local/share/cerveau/logs/analysis.txt",
    )

    dev = subparsers.add_parser(
        "benchmark-dev", help="benchmark exploratoire local des phrases de développement"
    )
    dev.add_argument("--phrases", type=Path, required=True)
    dev.add_argument("--sortie", type=Path, required=True)
    dev.add_argument("--atlas-dir", type=Path, default=Path(os.environ.get(
        "CERVEAU_ATLAS_PATH", Path.home() / ".local/share/cerveau/atlas/v0.7.5"
    )))
    dev.add_argument("--index", type=Path, default=Path.home() / ".local/share/cerveau/index/atlas-e5-v0.7.5.json")
    dev.add_argument("--k-voisins", type=int, default=10,
                     help="k du centrage local (défaut: 10; aucun seuil de décision)")
    dev.add_argument("--experiment-centrage", action="store_true",
                     help="inclure le centrage voisin expérimental, non utilisé en production")
    dev.add_argument("--cibles", type=Path,
                     help="JSON local des lignes et fiches attendues pour top-1/top-3 gold")

    server = subparsers.add_parser("serveur", help="interface web locale de test E5")
    server.add_argument("--host", choices=("127.0.0.1",), default="127.0.0.1", help="loopback uniquement")
    server.add_argument("--port", type=int, default=8766)
    server.add_argument(
        "--atlas-dir",
        type=Path,
        default=Path(os.environ.get("CERVEAU_ATLAS_PATH", "reference/atlas")),
    )
    server.add_argument(
        "--index",
        type=Path,
        default=Path.home() / ".local/share/cerveau/index/atlas-e5.json",
    )
    server.add_argument(
        "--feedback",
        type=Path,
        default=Path.home() / ".local/share/cerveau/logs/verdicts.jsonl",
    )
    server.add_argument(
        "--export",
        type=Path,
        default=Path.home() / ".local/share/cerveau/exports/phrases-dev-export.jsonl",
    )


def _encoder():
    from cerveau.e5_onnx import E5OnnxEncoder

    base = Path.home() / ".local/share/cerveau"
    os.environ.setdefault("CERVEAU_E5_MODEL_PATH", str(base / "e5/model.onnx"))
    os.environ.setdefault("CERVEAU_E5_TOKENIZER_PATH", str(base / "e5/tokenizer.json"))
    return E5OnnxEncoder()


def _run_benchmark_dev(args: argparse.Namespace) -> int:
    from cerveau.benchmark_dev import _load_gold_targets, run_benchmark

    if args.k_voisins < 1:
        raise ValueError("--k-voisins doit être supérieur ou égal à 1")
    run_benchmark(
        args.phrases, args.sortie, args.atlas_dir, args.index,
        _encoder(), k_neighbors=args.k_voisins,
        gold_targets=_load_gold_targets(args.cibles),
        include_neighbor_experiment=args.experiment_centrage,
    )
    return 0


def _index_metadata(index_path: Path) -> dict:
    import json

    from cerveau.atlas_index import sha256_file

    payload = json.loads(index_path.read_text(encoding="utf-8"))
    return {
        "index_sha256": sha256_file(index_path),
        "model_sha256": payload["model_sha256"],
        "tokenizer_sha256": payload["tokenizer_sha256"],
        "tokenizer_version": payload["tokenizer_version"],
        "atlas_sha256": payload["atlas_sha256"],
        "representation": payload.get("representation"),
    }


def _run_index_build(args: argparse.Namespace) -> int:
    from cerveau.atlas_index import IndexStatus, load_or_rebuild_index

    result = load_or_rebuild_index(
        args.atlas_dir, args.index, encoder=_encoder(), representation=args.representation
    )
    metadata = _index_metadata(args.index) if args.index.is_file() else {}
    print(json.dumps({"status": result.status.value, "reason": result.reason, **metadata}, ensure_ascii=False))
    return 0 if result.status in {IndexStatus.READY, IndexStatus.REBUILT} else 2


def _run_index_validate(args: argparse.Namespace) -> int:
    from cerveau.atlas_index import _atlas_content_sha256, _matches, _read_index, sha256_file

    encoder = _encoder()
    index = _read_index(args.index)
    atlas_sha = _atlas_content_sha256(args.atlas_dir.expanduser().resolve())
    valid = _matches(index, atlas_sha, encoder, args.representation)
    report = {
        "valid": valid,
        "status": "ready" if valid else "à vérifier",
        "atlas_sha256_current": atlas_sha,
        "index_sha256": sha256_file(args.index) if args.index.is_file()
        else None,
        "model_sha256_expected": encoder.model_sha256,
        "tokenizer_sha256_expected": encoder.tokenizer_sha256,
        "tokenizer_version_expected": encoder.tokenizer_version,
        "representation_expected": args.representation,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if valid else 1


def _run_analysis(args: argparse.Namespace) -> int:
    from cerveau.atlas_index import IndexStatus, load_or_rebuild_index

    encoder = _encoder()
    args.journal_jsonl.parent.mkdir(parents=True, exist_ok=True)
    args.journal_texte.parent.mkdir(parents=True, exist_ok=True)
    records = []
    for line_number, line in enumerate(args.input.read_text(encoding="utf-8").splitlines(), start=1):
        phrase = line.strip()
        if not phrase:
            continue
        result = load_or_rebuild_index(
            args.atlas_dir, args.index, encoder=encoder, query=phrase
        )
        if result.status is IndexStatus.VERIFY:
            top3 = []
            decision_reason = result.reason
        else:
            top3 = list(result.top3)
            decision_reason = "E5 récupère des propositions mais ne décide pas NON/BACKLOG; preuve de règle absente."
        # Abstention volontaire: aucune preuve triage n'est fournie par le fichier texte.
        record = {
            "line": line_number,
            "text": phrase,
            "top3": top3,
            "decision": "à vérifier",
            "reason": decision_reason,
            "atlas_sha256": result.atlas_sha256,
            "index_sha256": _index_metadata(args.index).get("index_sha256") if args.index.exists() else None,
            "index_status": result.status.value,
            "model_sha256": encoder.model_sha256,
            "tokenizer_sha256": encoder.tokenizer_sha256,
            "tokenizer_version": encoder.tokenizer_version,
        }
        records.append(record)
    with args.journal_jsonl.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    with args.journal_texte.open("w", encoding="utf-8") as stream:
        for record in records:
            top = "; ".join(
                f"{item['id']} — {item['title']} ({item['score']:.4f})"
                for item in record["top3"]
            ) or "aucune proposition (index absent/périmé)"
            stream.write(
                f"L{record['line']}: {record['text']}\n"
                f"  Top-3: {top}\n"
                f"  Décision: {record['decision']} — {record['reason']}\n"
                f"  Atlas: {record['atlas_sha256']} | index: {record['index_sha256']}\n"
            )
    print(f"{len(records)} phrases; journaux locaux écrits sous {args.journal_jsonl.parent}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="cerveau")
    subparsers = parser.add_subparsers(dest="command")
    annotate = subparsers.add_parser("annoter", help="lancer l'outil local d'annotation hors ligne")
    annotate.add_argument("--host", default="127.0.0.1")
    annotate.add_argument("--port", type=int, default=8765)
    annotate.add_argument("--output", default="data/annotations.jsonl")
    annotate.add_argument("--atlas-dir", default="reference/atlas")
    annotate.add_argument("--lectura-root", default="reference/lectura-planificateur")
    _add_e5_commands(subparsers)
    args = parser.parse_args()
    if args.command == "tokens-reference":
        from cerveau.tokens_reference import export_reference

        result = export_reference(args.tokenizer, args.phrases, args.sortie)
        print(json.dumps(result, ensure_ascii=False))
    elif args.command == "annoter":
        from cerveau.annoter import main as annotate_main

        sys.argv = [
            "cerveau annoter", "--host", args.host, "--port", str(args.port),
            "--output", args.output, "--atlas-dir", args.atlas_dir,
            "--lectura-root", args.lectura_root,
        ]
        annotate_main()
    elif args.command == "index-build":
        raise SystemExit(_run_index_build(args))
    elif args.command == "index-validate":
        raise SystemExit(_run_index_validate(args))
    elif args.command == "analyser":
        raise SystemExit(_run_analysis(args))
    elif args.command == "benchmark-dev":
        raise SystemExit(_run_benchmark_dev(args))
    elif args.command == "serveur":
        from cerveau.serveur import LocalTestService, make_server

        service = LocalTestService(args.atlas_dir, args.index, args.feedback, export_path=args.export)
        server = make_server(args.port, service)
        print(f"Cerveau écoute uniquement sur http://127.0.0.1:{args.port}/ (Ctrl+C pour arrêter)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nArrêt du serveur local.")
        finally:
            server.server_close()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
