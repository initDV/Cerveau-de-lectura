"""Build the committed offline Lectura Atlas bundle from a pinned Atlas checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

EXPECTED_COMMIT = "7916078cd269935f45ae24f01568a7aee1b48257"
EXPECTED_CARDS = 650


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--atlas-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    atlas = args.atlas_dir.resolve()
    output = args.output_dir.resolve()
    revision = subprocess.check_output(
        ["git", "-C", str(atlas), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != EXPECTED_COMMIT:
        raise SystemExit(f"Expected Atlas commit {EXPECTED_COMMIT}, found {revision}")

    domains_doc = json.loads((atlas / "catalog/domains.json").read_text(encoding="utf-8"))
    uncertain_path = atlas / "review/autres-domaines/incertitudes.md"
    uncertain_ids = set(re.findall(r"`([a-z]+-[0-9]{3}-[a-z0-9-]+)`", uncertain_path.read_text(encoding="utf-8")))
    if len(uncertain_ids) != 216:
        raise SystemExit(f"Expected 216 explicitly uncertain pitfalls, found {len(uncertain_ids)}")

    staging = output / "atlas"
    if staging.exists():
        shutil.rmtree(staging)
    images = staging / "images"
    images.mkdir(parents=True)
    rows = []
    domain_rows = []
    seen_ids: set[str] = set()
    for domain in sorted(domains_doc["domains"], key=lambda item: item["slug"]):
        slug = domain["slug"]
        base = atlas / "domains" / slug
        manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
        source_entries = list((base / "holograms").glob("*.json"))
        if len(source_entries) != domain["hologram_count"]:
            raise SystemExit(f"Card count mismatch for {slug}")
        domain_rows.append({
            "domain_id": domain["domain_id"], "slug": slug, "title_fr": domain["title_fr"],
            "version": manifest["version"], "count": len(source_entries),
        })
        for metadata_path in sorted(source_entries):
            card = json.loads(metadata_path.read_text(encoding="utf-8"))
            card_id = card["id"]
            if card_id in seen_ids:
                raise SystemExit(f"Duplicate Atlas card ID: {card_id}")
            seen_ids.add(card_id)
            source_svg = base / "holograms" / Path(card["svg"]).name
            if not source_svg.is_file():
                raise SystemExit(f"Missing SVG for {card_id}")
            image_rel = f"images/{card_id}.svg"
            image_bytes = source_svg.read_bytes()
            (staging / image_rel).write_bytes(image_bytes)
            rows.append({
                "id": card_id,
                "domain_id": card["domain_id"],
                "title_fr": card["title_fr"],
                "description_fr": card.get("what_is_it", ""),
                "when_to_use": card.get("when_to_use", ""),
                "triggers": card.get("triggers", []),
                "pitfalls": card.get("pitfalls", []),
                "pitfalls_uncertain": card_id in uncertain_ids,
                "search_terms": card.get("search_terms", []),
                "animation_description_fr": card.get("animation_description_fr", ""),
                "image": image_rel,
                "image_mime": "image/svg+xml",
                "image_sha256": sha256(image_bytes),
            })
    if len(rows) != EXPECTED_CARDS:
        raise SystemExit(f"Expected {EXPECTED_CARDS} total cards, found {len(rows)}")
    if not uncertain_ids <= seen_ids:
        raise SystemExit("Uncertainty list references IDs not present in the bundle")
    index = {
        "schema": "lectura-atlas-index-v1",
        "source": {
            "repository": "https://github.com/initDV/atlas",
            "branch": "arena/fddc5e6f-atlas",
            "commit": EXPECTED_COMMIT,
        },
        "domains": domain_rows,
        "count": len(rows),
        "pitfalls_uncertain_count": len(uncertain_ids),
        "cards": rows,
    }
    index["content_sha256"] = sha256(canonical(index))
    index_file = staging / "index.json"
    index_file.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    archive = output / "atlas-index-650-v1.zip"
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(path.relative_to(output).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    print(json.dumps({
        "cards": len(rows), "domains": len(domain_rows), "pitfalls_uncertain": len(uncertain_ids),
        "content_sha256": index["content_sha256"], "index_sha256": sha256(index_file.read_bytes()),
        "zip_sha256": sha256(archive.read_bytes()), "zip_bytes": archive.stat().st_size,
        "svg_bytes": sum(path.stat().st_size for path in images.glob("*.svg")),
    }, indent=2))


if __name__ == "__main__":
    main()
