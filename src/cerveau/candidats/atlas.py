"""Propose des fiches à partir de la référence Lectura épinglée et des métadonnées Atlas."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Any

PINNED_LECTURA_COMMIT = "e563bbbdea5553ec62842a0e1a7b214bffeb1fd4"


def _metadata_items(source: Path) -> list[dict[str, Any]]:
    """Lit les métadonnées Atlas source ou archive de pack, sans charger SVG ni images."""
    paths: list[tuple[str, bytes]] = []
    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            paths = [
                (name, archive.read(name)) for name in archive.namelist() if name.endswith(".json")
            ]
    elif source.is_file() and source.suffix == ".json":
        paths = [(source.name, source.read_bytes())]
    elif source.is_dir():
        paths = [
            (str(path.relative_to(source)), path.read_bytes())
            for path in sorted(source.rglob("*.json"))
        ]
    else:
        raise FileNotFoundError(f"Atlas introuvable : {source}")
    items = []
    for label, raw in paths:
        try:
            data = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(data, list):
            candidates = data
        elif isinstance(data, dict) and isinstance(data.get("holograms"), list):
            # Index/catalogue : pas de déclencheurs, les cartes détaillées sont des fichiers séparés.
            candidates = data["holograms"]
        else:
            candidates = [data]
        for item in candidates:
            if not isinstance(item, dict):
                continue
            triggers = item.get("triggers", item.get("declencheurs", item.get("expressions", [])))
            if isinstance(triggers, str):
                triggers = [triggers]
            if not isinstance(triggers, list):
                continue
            # Lectura Android fiches.json : expressions et nom ; Atlas source : title_fr.
            card_id = item.get("id")
            title = item.get("title_fr", item.get("titre", item.get("nom", "")))
            if card_id and title and any(isinstance(t, str) and t.strip() for t in triggers):
                items.append(
                    {
                        "id": str(card_id),
                        "title": str(title),
                        "triggers": [
                            str(t).strip() for t in triggers if isinstance(t, str) and t.strip()
                        ],
                        "source": label,
                    }
                )
    # La même fiche peut apparaître dans une archive/copie de catalogue : identité unique.
    unique = {row["id"]: row for row in items}
    return [unique[key] for key in sorted(unique)]


def load_atlas_cards(source: str | Path) -> list[dict[str, Any]]:
    cards = _metadata_items(Path(source).expanduser())
    if not cards:
        raise ValueError(f"Aucune fiche avec déclencheurs reconnue dans {source}")
    return cards


def _load_reference(root: Path):
    commit = (
        __import__("subprocess")
        .check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True)
        .strip()
    )
    if commit != PINNED_LECTURA_COMMIT:
        raise ValueError(f"La référence doit être {PINNED_LECTURA_COMMIT}, reçu {commit}")
    file = root / "tools/preplanificateur/ref.py"
    spec = importlib.util.spec_from_file_location("lectura_pinned_ref_candidates", file)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def suggest(text: str, atlas_dir: str | Path, lectura_root: str | Path) -> list[dict[str, Any]]:
    """Retourne les placements proposés par ref.py avec les déclencheurs Atlas correspondants."""
    if not text.strip():
        return []
    cards = load_atlas_cards(atlas_dir)
    ref = _load_reference(Path(lectura_root).expanduser())
    entries = []
    card_by_id = {}
    for card in cards:
        terms: list[str] = []
        phrases: list[set[str]] = []
        for trigger in card["triggers"]:
            normalized = [w for w in ref.norm(trigger) if w not in ref.STOPWORDS]
            for word in normalized:
                if word not in terms:
                    terms.append(word)
            phrase = set(normalized)
            if phrase and phrase not in phrases:
                phrases.append(phrase)
        if not terms:
            continue
        entries.append(
            {"id": card["id"], "title": card["title"], "terms": set(terms), "phrases": phrases}
        )
        card_by_id[card["id"]] = card
    if not entries:
        return []
    lexicon = ref.load_emotion_words()
    placed, _ = ref.preplan(text, entries, lexicon)
    results = []
    for placement in placed:
        card = card_by_id.get(placement["id"])
        if not card:
            continue
        results.append(
            {
                "card_id": placement["id"],
                "title": card["title"],
                "triggers": card["triggers"],
                "start": placement["de"],
                "end": placement["a"],
                "score": placement["score"],
                "status": "reference",
            }
        )
    return results


def configured_paths() -> tuple[Path, Path]:
    lectura = Path(os.environ.get("LECTURA_REFERENCE_DIR", "reference/lectura-planificateur"))
    atlas = Path(os.environ.get("LECTURA_ATLAS_DIR", "reference/atlas"))
    return lectura, atlas
