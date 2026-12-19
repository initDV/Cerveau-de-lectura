"""Benchmarks exploratoires locaux sur un jeu de développement et Atlas installée."""
from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from cerveau.atlas_index import (
    _atlas_content_sha256,
    _matches,
    _read_index,
    _save_index,
    sha256_file,
)
from cerveau.candidats.atlas import load_atlas_cards

TARGET_IDS = (
    "CPU-024", "CPU-071", "CPU-072", "INFO-084", "INFO-085",
    "HIS-048", "HIS-049", "NET-043", "PLT-003", "MAT-043", "INFO-071",
)
VARIANTS = ("titre", "titre_declencheurs", "titre_declencheurs_description")


def read_phrases(path: Path) -> list[dict[str, Any]]:
    """Read one phrase per line; group headers are labels, never queries."""
    rows: list[dict[str, Any]] = []
    group: str | None = None
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        text = raw.strip()
        if not text:
            continue
        if text.startswith("#"):
            import re

            match = re.match(r"^([A-D])(?:\s|$)", text[1:].strip(), re.IGNORECASE)
            if match:
                group = match.group(1).upper()
            continue
        rows.append({"line": line_number, "group": group, "text": text})
    if not rows:
        raise ValueError(f"Aucune phrase dans {path}")
    return rows


def _representation_text(card: dict[str, Any], variant: str) -> str:
    parts = [card["title"]]
    if variant != "titre":
        parts.extend(card["triggers"])
    if variant == "titre_declencheurs_description" and card.get("description"):
        parts.append(card["description"])
    return " ".join(part.strip() for part in parts if isinstance(part, str) and part.strip())


def _median(values: list[float]) -> float | None:
    return float(statistics.median(values)) if values else None


def _nearest_density(card_vectors: np.ndarray, k: int) -> np.ndarray:
    if len(card_vectors) < 2:
        raise ValueError("Le centrage voisin exige au moins deux fiches Atlas")
    k = max(1, min(k, len(card_vectors) - 1))
    similarities = card_vectors @ card_vectors.T
    np.fill_diagonal(similarities, -np.inf)
    return np.partition(similarities, -k, axis=1)[:, -k:].mean(axis=1)


def _summarize(
    rows: list[dict[str, Any]], cards: list[dict[str, Any]],
    raw_scores: list[np.ndarray], correction: str, densities: np.ndarray | None,
) -> dict[str, Any]:
    card_ids = [card["id"] for card in cards]
    records = []
    top3_counts: Counter[str] = Counter()
    near_counts: list[int] = []
    gaps: list[float] = []
    for query, scores in zip(rows, raw_scores, strict=True):
        adjusted = scores if densities is None else scores - densities
        ranking = np.argsort(-adjusted, kind="stable")
        top10 = []
        for idx in ranking[:10]:
            card = cards[int(idx)]
            item = {"id": card["id"], "title": card["title"], "score_raw": float(scores[idx])}
            if densities is not None:
                item["card_density_mean"] = float(densities[idx])
                item["score_adjusted"] = float(adjusted[idx])
            top10.append(item)
        top3_counts.update(card_ids[int(idx)] for idx in ranking[:3])
        near_counts.append(int(np.sum(adjusted.max() - adjusted < 0.01)))
        gaps.append(float(adjusted[ranking[0]] - adjusted[ranking[1]]) if len(ranking) > 1 else 0.0)
        target_ranks = {}
        for target in TARGET_IDS:
            matches = [i for i, card_id in enumerate(card_ids) if card_id.lower().startswith(target.lower())]
            if matches:
                target_ranks[target] = int(np.where(ranking == matches[0])[0][0]) + 1
        records.append({
            **query,
            "top10": top10,
            "near_top1_count": near_counts[-1],
            "top1_top2_gap": gaps[-1],
            "target_ranks": target_ranks,
        })
    ranks_all: dict[str, list[int]] = {card_id: [] for card_id in TARGET_IDS}
    for record in records:
        for card_id, rank in record["target_ranks"].items():
            ranks_all[card_id].append(rank)
    frequency = [
        {"id": card["id"], "title": card["title"], "top3_count": int(top3_counts[card["id"]])}
        for card in cards
    ]
    frequency.sort(key=lambda item: (-item["top3_count"], item["id"]))
    return {
        "correction": correction,
        "metrics": {
            "near_top1_count_median": _median([float(x) for x in near_counts]),
            "top1_top2_gap_median": _median(gaps),
        },
        "top3_frequency": frequency,
        "target_rank_summary": {
            card_id: {"median_rank": _median([float(r) for r in ranks]), "min_rank": min(ranks) if ranks else None,
                      "max_rank": max(ranks) if ranks else None}
            for card_id, ranks in ranks_all.items()
        },
        "phrases": records,
    }


def run_benchmark(
    phrases_path: Path, output_dir: Path, atlas_dir: Path, active_index_path: Path,
    encoder: Any, *, k_neighbors: int = 10,
) -> dict[str, Any]:
    if k_neighbors < 1:
        raise ValueError("k_neighbors doit être supérieur ou égal à 1")
    rows = read_phrases(phrases_path)
    cards = load_atlas_cards(atlas_dir)
    atlas_sha = _atlas_content_sha256(atlas_dir.expanduser().resolve())
    installed_index = _read_index(active_index_path.expanduser())
    if not _matches(installed_index, atlas_sha, encoder):
        raise ValueError("Index actif absent, périmé ou incompatible avec Atlas/poids/tokenizer; aucun benchmark lancé")
    output_dir = output_dir.expanduser().resolve()
    if output_dir == active_index_path.expanduser().resolve():
        raise ValueError("Le répertoire de sortie ne peut pas remplacer l'index actif")
    output_dir.mkdir(parents=True, exist_ok=True)

    query_vectors = np.asarray([encoder.embed(row["text"], role="query") for row in rows], dtype=np.float32)
    variants: dict[str, dict[str, Any]] = {}
    for variant in VARIANTS:
        vectors = np.asarray([
            encoder.embed(_representation_text(card, variant), role="passage") for card in cards
        ], dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[1] != query_vectors.shape[1] or not np.isfinite(vectors).all():
            raise ValueError(f"Vecteurs invalides pour la représentation {variant}")
        norm = np.linalg.norm(vectors, axis=1)
        if np.any(norm <= 1e-12):
            raise ValueError(f"Vecteur nul pour la représentation {variant}")
        vectors = vectors / norm[:, None]
        index_file = output_dir / f"index-{variant}.json"
        _save_index(index_file, {
            "format": "cerveau-dev-benchmark-index-v1", "representation": variant,
            "atlas_sha256": atlas_sha, "model_sha256": encoder.model_sha256,
            "tokenizer_sha256": encoder.tokenizer_sha256,
            "tokenizer_version": encoder.tokenizer_version,
            "cards": [{"id": card["id"], "title": card["title"], "vector": vector.tolist()}
                      for card, vector in zip(cards, vectors, strict=True)],
        })
        scores_by_query = [vectors @ query for query in query_vectors]
        densities = _nearest_density(vectors, k_neighbors)
        variants[variant] = {
            "index_file": index_file.name,
            "base": _summarize(rows, cards, scores_by_query, "aucune", None),
            "centrage_voisin": _summarize(rows, cards, scores_by_query,
                                             f"cosine - moyenne des {min(k_neighbors, len(cards)-1)} voisins Atlas",
                                             densities),
        }

    result = {
        "report": "benchmark_dev_exploratoire", "exploratory_only": True,
        "training": False, "external_neutral_corpus": False,
        "phrases_file": str(phrases_path.expanduser().resolve()), "phrase_count": len(rows),
        "group_counts": {g: sum(row["group"] == g for row in rows) for g in "ABCD"},
        "atlas_path": str(atlas_dir.expanduser().resolve()), "atlas_sha256": atlas_sha,
        "active_index_path": str(active_index_path.expanduser().resolve()),
        "active_index_sha256": sha256_file(active_index_path.expanduser()),
        "model_sha256": encoder.model_sha256, "tokenizer_sha256": encoder.tokenizer_sha256,
        "tokenizer_version": encoder.tokenizer_version, "k_neighbors": min(k_neighbors, len(cards)-1),
        "target_ids": list(TARGET_IDS), "variants": variants,
    }
    (output_dir / "benchmark-dev.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    _write_markdown(result, output_dir / "benchmark-dev.md")
    _print_markdown(result)
    print(f"Détails locaux : {output_dir / 'benchmark-dev.json'} ; index isolés : {output_dir}/index-*.json")
    return result


def _markdown(result: dict[str, Any]) -> str:
    lines = ["| Représentation | Correction | Médiane near_top1_count | Médiane écart top1-top2 |", "|---|---|---:|---:|"]
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method in {"base", "centrage_voisin"}:
                metrics = summary["metrics"]
                lines.append(f"| {rep} | {method} | {metrics['near_top1_count_median']:.1f} | {metrics['top1_top2_gap_median']:.8f} |")
    lines += ["", "| Variante | Correction | ID | Fiche | Top-3 fréquence |", "|---|---|---|---|---:|"]
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method not in {"base", "centrage_voisin"}: continue
            for item in summary["top3_frequency"]:
                lines.append(f"| {rep} | {method} | {item['id']} | {item['title']} | {item['top3_count']} |")
    lines += ["", "| Représentation | Correction | ID ciblé | Rang médian / min–max sur les phrases |", "|---|---|---|---:|"]
    for rep, data in result["variants"].items():
        for method in ("base", "centrage_voisin"):
            summary = data[method]
            for card_id, stats in summary["target_rank_summary"].items():
                val = "—" if stats["median_rank"] is None else f"{stats['median_rank']:.1f} / {stats['min_rank']}–{stats['max_rank']}"
                lines.append(f"| {rep} | {method} | {card_id} | {val} |")
    return "\n".join(lines) + "\n"


def _write_markdown(result: dict[str, Any], path: Path) -> None:
    path.write_text("Exploratoire uniquement; développement (pas test indépendant), aucun entraînement.\n\n" + _markdown(result), encoding="utf-8")


def _print_markdown(result: dict[str, Any]) -> None:
    print("Exploratoire uniquement — 30 phrases de développement, aucun entraînement ni seuil de décision.")
    # Console concise: metrics and target IDs; frequency details live in the markdown file.
    print("| Représentation | Correction | Médiane near_top1_count | Médiane écart |")
    print("|---|---|---:|---:|")
    for rep, data in result["variants"].items():
        for method in ("base", "centrage_voisin"):
            m = data[method]["metrics"]
            print(f"| {rep} | {method} | {m['near_top1_count_median']:.1f} | {m['top1_top2_gap_median']:.8f} |")
    print("\nAimants top-3 — cinq fréquences les plus élevées par variante :")
    print("| Représentation | Correction | Top fiches (ID × fréquence) |")
    print("|---|---|---|")
    for rep, data in result["variants"].items():
        for method in ("base", "centrage_voisin"):
            magnets = [item for item in data[method]["top3_frequency"] if item["top3_count"]]
            leaders = ", ".join(f"{item['id']} × {item['top3_count']}" for item in magnets[:5]) or "aucune"
            print(f"| {rep} | {method} | {leaders} |")
    print("\nRangs médians des fiches ciblées (toutes phrases) : benchmark-dev.md / benchmark-dev.json.")
