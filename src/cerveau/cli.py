"""Commandes locales du projet."""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="cerveau")
    subparsers = parser.add_subparsers(dest="command")
    annotate = subparsers.add_parser("annoter", help="lancer l'outil local d'annotation hors ligne")
    annotate.add_argument("--host", default="127.0.0.1")
    annotate.add_argument("--port", type=int, default=8765)
    annotate.add_argument("--output", default="data/annotations.jsonl")
    annotate.add_argument("--atlas-dir", default="reference/atlas")
    annotate.add_argument("--lectura-root", default="reference/lectura-planificateur")
    args = parser.parse_args()
    if args.command == "annoter":
        from cerveau.annoter import main as annotate_main

        annotate_main_args = [
            "--host",
            args.host,
            "--port",
            str(args.port),
            "--output",
            args.output,
            "--atlas-dir",
            args.atlas_dir,
            "--lectura-root",
            args.lectura_root,
        ]
        import sys

        sys.argv = ["cerveau annoter", *annotate_main_args]
        annotate_main()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
