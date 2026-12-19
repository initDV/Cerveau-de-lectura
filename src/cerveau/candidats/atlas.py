"""Propose des fiches à partir de la référence Lectura épinglée et des métadonnées Atlas."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
import zipfile
from collections import OrderedDict
from functools import lru_cache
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
                        "description": str(
                            item.get("description_fr", item.get("description", item.get("descriptionFr", ""))) or ""
                        ).strip(),
                        "source": label,
                    }
                )
    # La même fiche peut apparaître dans une archive/copie de catalogue : identité unique.
    unique = {row["id"]: row for row in items}
    return [unique[key] for key in sorted(unique)]


_ATLAS_CACHE: OrderedDict[str, tuple[dict[str, Any], ...]] = OrderedDict()
_ATLAS_CACHE_MAXSIZE = 4


def _atlas_content_sha256(source: Path) -> str:
    """Empreinte des chemins et octets de tous les JSON (manifestes inclus)."""
    if source.is_file() and zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            files = [
                (name, archive.read(name))
                for name in sorted(archive.namelist())
                if name.lower().endswith(".json")
            ]
    elif source.is_file() and source.suffix.lower() == ".json":
        files = [(source.name, source.read_bytes())]
    elif source.is_dir():
        files = [
            (str(path.relative_to(source)), path.read_bytes())
            for path in sorted(source.rglob("*.json"))
        ]
    else:
        raise FileNotFoundError(f"Atlas introuvable : {source}")

    digest = hashlib.sha256()
    for name, content in files:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(content)
        digest.update(b"\0")
    return digest.hexdigest()


def _load_atlas_cached(source: Path, fingerprint: str) -> tuple[dict[str, Any], ...]:
    if fingerprint not in _ATLAS_CACHE:
        _ATLAS_CACHE[fingerprint] = tuple(_metadata_items(source))
        if len(_ATLAS_CACHE) > _ATLAS_CACHE_MAXSIZE:
            _ATLAS_CACHE.popitem(last=False)
    else:
        _ATLAS_CACHE.move_to_end(fingerprint)
    return _ATLAS_CACHE[fingerprint]


def load_atlas_cards(source: str | Path) -> list[dict[str, Any]]:
    path = Path(source).expanduser().resolve()
    fingerprint = _atlas_content_sha256(path)
    cards = list(_load_atlas_cached(path, fingerprint))
    if not cards:
        raise ValueError(f"Aucune fiche avec déclencheurs reconnue dans {source}")
    return cards


@lru_cache(maxsize=4)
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


def analyze(
    text: str, atlas_dir: str | Path, lectura_root: str | Path
) -> dict[str, list[dict[str, Any]]]:
    """Retourne les placements de ref.py et les autres accroches Atlas présentes dans le texte."""
    cards = load_atlas_cards(atlas_dir)
    ref = _load_reference(Path(lectura_root).expanduser())
    entries = []
    card_by_id = {}
    for card in cards:
        terms: list[str] = []
        phrases: list[set[str]] = []
        for trigger in card["triggers"]:
            normalized = [word for word in ref.norm(trigger) if word not in ref.STOPWORDS]
            for word in normalized:
                if word not in terms:
                    terms.append(word)
            phrase = set(normalized)
            if phrase and phrase not in phrases:
                phrases.append(phrase)
        if terms:
            entries.append({"id": card["id"], "terms": set(terms), "phrases": phrases})
            card_by_id[card["id"]] = card
    lexicon = ref.load_emotion_words()
    placements, _ = ref.preplan(text, entries, lexicon)
    selected = []
    selected_ids = set()
    for placement in placements:
        card = card_by_id[placement["id"]]
        selected_ids.add(card["id"])
        selected.append({"card_id": card["id"], "title": card["title"], "triggers": card["triggers"],
                         "start": placement["de"], "end": placement["a"], "score": placement["score"],
                         "engine_placed": True})

    words: list[tuple[str, int, int]] = []
    for match in re.finditer(r"[\w]+", text, flags=re.UNICODE):
        for token in ref.norm(match.group()):
            words.append((token, match.start(), match.end()))
    heard = {word for word, _, _ in words}
    doc_frequency: dict[str, int] = {}
    for entry in entries:
        for term in entry["terms"]:
            doc_frequency[term] = doc_frequency.get(term, 0) + 1
    alternatives = []
    for entry in entries:
        if entry["id"] in selected_ids:
            continue
        shared = [term for term in entry["terms"] & heard if term not in ref.BANAL]
        if not shared:
            continue
        score = sum(__import__("math").log((len(entries) + 1) / doc_frequency[term]) for term in shared)
        first = next(((start, end) for word, start, end in words if word in shared), None)
        if first is None:
            continue
        card = card_by_id[entry["id"]]
        alternatives.append({"card_id": card["id"], "title": card["title"], "triggers": card["triggers"],
                             "start": first[0], "end": first[1], "score": round(score, 4),
                             "engine_placed": False})
    alternatives.sort(key=lambda row: (-row["score"], row["card_id"]))
    return {"placements": selected, "alternatives": alternatives[:30], "atlas_count": len(cards)}


def search_candidates(
    text: str, position: int | None, atlas_dir: str | Path, lectura_root: str | Path,
    limit: int = 5, query_text: str = ""
) -> list[dict[str, Any]]:
    """Classe cinq fiches candidates par accroches pertinentes autour du mot cliqué."""
    cards = load_atlas_cards(atlas_dir)
    ref = _load_reference(Path(lectura_root).expanduser())
    position = position if isinstance(position, int) else 0
    lower = max(text.rfind(mark, 0, max(0, position)) for mark in (".", "!", "?", "\n")) + 1
    stops = [text.find(mark, position) for mark in (".", "!", "?", "\n") if text.find(mark, position) >= 0]
    upper = min(stops) if stops else len(text)
    snippet = text[lower:upper]
    query = set(ref.norm(snippet)) - ref.STOPWORDS - ref.BANAL
    query.update(set(ref.norm(query_text)) - ref.STOPWORDS - ref.BANAL)
    clicked_tokens = text[position:position + 80].split()
    clicked = set(ref.norm(clicked_tokens[0])) if clicked_tokens else set()
    ranked = []
    for card in cards:
        title_tokens = set(ref.norm(card["title"]))
        trigger_tokens = set()
        for trigger in card["triggers"]:
            trigger_tokens.update(ref.norm(trigger))
        useful = trigger_tokens - ref.STOPWORDS - ref.BANAL
        overlap = useful & query
        if not overlap and not (title_tokens & query):
            continue
        score = len(overlap) * 2 + len(title_tokens & query) * 1.5 + len(useful & clicked) * 2.5
        if score <= 0:
            continue
        ranked.append((score, card))
    ranked.sort(key=lambda item: (-item[0], item[1]["id"]))
    return [{"card_id": card["id"], "title": card["title"], "triggers": card["triggers"],
             "score": score, "start": position, "end": position + 1, "engine_placed": False}
            for score, card in ranked[:limit]]
