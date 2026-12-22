"""Index Atlas versionné avec abstention sûre si modèle/index indisponible.

Le module fournit l'orchestration et le format d'index; la qualité des vecteurs
est entièrement déterminée par l'encodeur injecté.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from cerveau.candidats.atlas import _atlas_content_sha256, load_atlas_cards


class TextEncoder(Protocol):
    model_sha256: str
    tokenizer_version: str
    tokenizer_sha256: str

    def embed(self, text: str, *, role: str) -> list[float]: ...


class IndexStatus(str, Enum):
    READY = "ready"
    REBUILT = "rebuilt"
    VERIFY = "à vérifier"


@dataclass(frozen=True)
class IndexResult:
    status: IndexStatus
    atlas_sha256: str
    index_path: Path
    reason: str
    top3: tuple[dict[str, str | float], ...] = ()
    top1_top2_gap: float | None = None
    near_top1_count: int = 0


def _valid_vector(vector: list[float]) -> bool:
    return bool(vector) and all(
        isinstance(value, (int, float)) and math.isfinite(value) for value in vector
    )


CARD_REPRESENTATIONS = (
    "titre",
    "titre_declencheurs",
    "titre_declencheurs_description",
)
DEFAULT_CARD_REPRESENTATION = "titre_declencheurs_description"


def _card_text(card: dict, representation: str = DEFAULT_CARD_REPRESENTATION) -> str:
    if representation not in CARD_REPRESENTATIONS:
        raise ValueError(f"Représentation inconnue: {representation}")
    parts = [card["title"]]
    if representation != "titre":
        parts.extend(card["triggers"])
    if representation == "titre_declencheurs_description" and card.get("description"):
        parts.append(card["description"])
    return " ".join(parts)


def _read_index(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _save_index(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _matches(
    index: dict | None,
    atlas_sha: str,
    encoder: TextEncoder,
    representation: str = DEFAULT_CARD_REPRESENTATION,
) -> bool:
    return bool(
        index
        and index.get("format") == "cerveau-atlas-index-v2"
        and index.get("representation") == representation
        and index.get("atlas_sha256") == atlas_sha
        and index.get("model_sha256") == encoder.model_sha256
        and index.get("tokenizer_version") == encoder.tokenizer_version
        and index.get("tokenizer_sha256") == encoder.tokenizer_sha256
        and isinstance(index.get("cards"), list)
        and all(isinstance(card, dict) and _valid_vector(card.get("vector", [])) for card in index["cards"])
    )


def load_or_rebuild_index(
    atlas_path: str | Path,
    index_path: str | Path,
    *,
    encoder: TextEncoder | None,
    query: str | None = None,
    representation: str = DEFAULT_CARD_REPRESENTATION,
) -> IndexResult:
    """Charge l'index courant, le reconstruit si possible, sinon s'abstient.

    Appeler à l'initialisation et avant les requêtes après notification/changement
    de pack. Une empreinte de contenu différente déclenche la reconstruction.
    """
    source = Path(atlas_path).expanduser().resolve()
    destination = Path(index_path).expanduser()
    atlas_sha = _atlas_content_sha256(source)
    existing = _read_index(destination)
    if encoder is None:
        if existing and existing.get("atlas_sha256") == atlas_sha:
            # Un index ne peut être authentifié/modèle-vérifié sans métadonnées attendues.
            return IndexResult(IndexStatus.VERIFY, atlas_sha, destination, "encodeur indisponible")
        return IndexResult(IndexStatus.VERIFY, atlas_sha, destination, "index absent ou Atlas modifié; encodeur indisponible")

    if representation not in CARD_REPRESENTATIONS:
        return IndexResult(IndexStatus.VERIFY, atlas_sha, destination, f"représentation inconnue: {representation}")
    rebuilt = not _matches(existing, atlas_sha, encoder, representation)
    try:
        if rebuilt:
            cards = load_atlas_cards(source)
            indexed = []
            for card in cards:
                vector = encoder.embed(_card_text(card, representation), role="passage")
                if not _valid_vector(vector):
                    raise ValueError("vecteur de fiche invalide")
                indexed.append({"id": card["id"], "title": card["title"], "vector": vector})
            payload = {
                "format": "cerveau-atlas-index-v2",
                "representation": representation,
                "atlas_sha256": atlas_sha,
                "model_sha256": encoder.model_sha256,
                "tokenizer_version": encoder.tokenizer_version,
                "tokenizer_sha256": encoder.tokenizer_sha256,
                "cards": indexed,
            }
            _save_index(destination, payload)
        else:
            payload = existing
        top3: tuple[dict[str, str | float], ...] = ()
        top1_top2_gap: float | None = None
        near_top1_count = 0
        if query is not None:
            query_vector = encoder.embed(query, role="query")
            if not _valid_vector(query_vector):
                raise ValueError("vecteur de requête invalide")
            ranked = []
            for card in payload["cards"]:
                vector = card["vector"]
                if len(vector) != len(query_vector):
                    raise ValueError("dimensions incompatibles avec l'index")
                score = sum(a * b for a, b in zip(query_vector, vector, strict=True))
                ranked.append({"id": card["id"], "title": card["title"], "score": score})
            ranked.sort(key=lambda row: row["score"], reverse=True)
            top3 = tuple(ranked[:3])
            if ranked:
                top1_score = float(ranked[0]["score"])
                near_top1_count = sum(top1_score - float(row["score"]) < 0.01 for row in ranked)
                if len(ranked) > 1:
                    top1_top2_gap = top1_score - float(ranked[1]["score"])
    except (OSError, ValueError, RuntimeError) as error:
        return IndexResult(IndexStatus.VERIFY, atlas_sha, destination, f"index indisponible: {error}")
    return IndexResult(
        IndexStatus.REBUILT if rebuilt else IndexStatus.READY,
        atlas_sha,
        destination,
        "index recalculé" if rebuilt else "index à jour",
        top3,
        top1_top2_gap,
        near_top1_count,
    )


def configured_model_path() -> Path | None:
    """Chemin configurable des poids; aucun poids n'est inclus au dépôt."""
    value = os.environ.get("CERVEAU_E5_MODEL_PATH")
    return Path(value).expanduser() if value else None


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
