"""Builders for complete, ten-pack Atlas fixtures used by index tests."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cerveau.candidats.atlas import ATLAS_V075_SLUGS


def write_complete_atlas(root: Path, cards: list[dict[str, Any]]) -> None:
    root = Path(root)
    pack_index = []
    for number, slug in enumerate(ATLAS_V075_SLUGS):
        domain = root / "domains" / slug
        (domain / "holograms").mkdir(parents=True, exist_ok=True)
        (domain / "manifest.json").write_text(json.dumps({"slug": slug}), encoding="utf-8")
        domain_cards = cards if number == 0 else []
        for index, card in enumerate(domain_cards):
            (domain / "holograms" / f"{index}.json").write_text(
                json.dumps(card), encoding="utf-8"
            )
        pack_index.append({
            "slug": slug,
            "file": f"{slug}-latest.zip",
            "sha256": "test-only",
            "hologram_count": len(domain_cards),
        })
    (root / "packs-index.json").write_text(json.dumps({"packs": pack_index}), encoding="utf-8")
