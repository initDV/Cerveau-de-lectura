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


ATLAS_V075_SLUGS = (
    "001-processeur",
    "002-electronique",
    "003-informatique",
    "004-reseaux",
    "005-cybersecurite",
    "006-sante",
    "007-histoire",
    "008-geographie",
    "009-mathematiques-statistiques",
    "010-plantes",
)


def _canonical_json_path(name: str, slug: str) -> str:
    """Normalize ZIP paths and prefix each flat pack member with its manifest slug."""
    if name.startswith("/") or "\\" in name:
        raise ValueError(f"Chemin JSON Atlas non sûr: {name!r}")
    parts = [part for part in name.split("/") if part not in {"", "."}]
    if not parts or ".." in parts:
        raise ValueError(f"Chemin JSON Atlas non sûr: {name!r}")
    if parts[0] == "domains":
        if len(parts) < 3 or parts[1] != slug:
            raise ValueError(f"Slug incohérent dans le chemin Atlas: {name!r}")
        parts = parts[2:]
    elif parts[0] == slug:
        parts = parts[1:]
    if not parts or not parts[-1].lower().endswith(".json"):
        raise ValueError(f"Chemin JSON Atlas invalide: {name!r}")
    return f"{slug}/{'/'.join(parts)}"


def _read_packs_index(source: Path) -> tuple[bytes, dict[str, Any]]:
    candidates = (
        source / "packs-index.json",
        source / "packs-index-v0.7.5.json",
        source / "catalog" / "packs-index.json",
    )
    for path in candidates:
        if path.is_file():
            raw = path.read_bytes()
            break
    else:
        raise ValueError("packs-index.json absent; empreinte Atlas partielle refusée")
    try:
        index = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("packs-index.json invalide") from error
    packs = index.get("packs") if isinstance(index, dict) else None
    if not isinstance(packs, list) or len(packs) != len(ATLAS_V075_SLUGS):
        raise ValueError("packs-index.json doit déclarer exactement les dix packs Atlas attendus")
    slugs = [pack.get("slug") for pack in packs if isinstance(pack, dict)]
    if tuple(sorted(slugs)) != tuple(sorted(ATLAS_V075_SLUGS)):
        raise ValueError("Les slugs Atlas ne correspondent pas aux dix packs v0.7.5")
    return raw, index


def _zip_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _add_domain_files(
    files: dict[str, bytes], slug: str, members: list[tuple[str, bytes]], expected_cards: int
) -> None:
    count = 0
    has_manifest = False
    for member_name, content in members:
        if not member_name.lower().endswith(".json"):
            continue
        canonical = _canonical_json_path(member_name, slug)
        if canonical in files:
            raise ValueError(f"Chemin JSON Atlas dupliqué: {canonical}")
        files[canonical] = content
        if canonical == f"{slug}/manifest.json":
            has_manifest = True
        else:
            count += 1
    if not has_manifest or count != expected_cards:
        raise ValueError(
            f"Pack {slug} incomplet: manifeste={has_manifest}, fiches={count}, attendu={expected_cards}"
        )


def _collect_unpacked(source: Path, packs: list[dict[str, Any]]) -> dict[str, bytes] | None:
    domain_base = source / "domains" if (source / "domains").is_dir() else source
    domain_dirs = [domain_base / pack["slug"] for pack in packs]
    if not all(path.is_dir() for path in domain_dirs):
        return None
    files: dict[str, bytes] = {}
    for pack, domain_dir in zip(packs, domain_dirs, strict=True):
        members = [
            (path.relative_to(domain_dir).as_posix(), path.read_bytes())
            for path in sorted(domain_dir.rglob("*.json"))
        ]
        _add_domain_files(files, pack["slug"], members, int(pack["hologram_count"]))
    return files


def _collect_flat_zip_set(source: Path, packs: list[dict[str, Any]]) -> dict[str, bytes]:
    archives = {path.name: path for path in source.glob("*.zip")}
    files: dict[str, bytes] = {}
    found: set[str] = set()
    for pack in packs:
        slug = pack["slug"]
        aliases = {str(pack.get("file", "")), f"{slug}-latest.zip"}
        matched = [(name, path) for name, path in archives.items() if name in aliases]
        if len(matched) != 1:
            raise ValueError(f"ZIP absent ou ambigu pour le pack {slug}")
        filename, archive_path = matched[0]
        if filename in found:
            raise ValueError(f"ZIP réutilisé pour plusieurs packs: {filename}")
        found.add(filename)
        if _zip_sha256(archive_path) != pack.get("sha256"):
            raise ValueError(f"SHA-256 ZIP incorrect pour {filename}")
        with zipfile.ZipFile(archive_path) as archive:
            members = [
                (name, archive.read(name))
                for name in archive.namelist()
                if not name.endswith("/")
            ]
        _add_domain_files(files, slug, members, int(pack["hologram_count"]))
    return files


def _atlas_content_sha256(source: Path) -> str:
    """Hash canonical du dossier décompressé ou du lot complet des dix ZIP plats.

    Le flux contient les JSON de domaines sous ``slug/path``, puis le
    ``packs-index.json`` inchangé. Les entrées sont triées par octets UTF-8;
    chaque chemin et contenu est suivi d'un NUL. Tout jeu incomplet échoue fermé.
    """
    source = Path(source).expanduser().resolve()
    if source.is_file() and zipfile.is_zipfile(source):
        raise ValueError("Un ZIP plat isolé est partiel; fournir le dossier des dix ZIP et packs-index.json")
    if not source.is_dir():
        raise FileNotFoundError(f"Répertoire Atlas ou lot de ZIP introuvable : {source}")
    index_bytes, index = _read_packs_index(source)
    packs = index["packs"]
    files = _collect_unpacked(source, packs)
    if files is None:
        files = _collect_flat_zip_set(source, packs)
    files["packs-index.json"] = index_bytes

    digest = hashlib.sha256()
    for name in sorted(files, key=lambda value: value.encode("utf-8")):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(files[name])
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


def _metadata_only_cache_key(source: Path) -> str:
    """Cache key for legacy single-pack import; never an Atlas release fingerprint."""
    digest = hashlib.sha256()
    if source.is_file():
        digest.update(source.read_bytes())
    elif source.is_dir():
        for path in sorted(source.rglob("*.json")):
            digest.update(path.relative_to(source).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    else:
        raise FileNotFoundError(f"Atlas introuvable : {source}")
    return f"metadata-only:{digest.hexdigest()}"


def load_atlas_cards(source: str | Path) -> list[dict[str, Any]]:
    path = Path(source).expanduser().resolve()
    try:
        fingerprint = _atlas_content_sha256(path)
    except ValueError:
        # Import/search tools may read a single pack, but its key can never validate an index.
        fingerprint = _metadata_only_cache_key(path)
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
