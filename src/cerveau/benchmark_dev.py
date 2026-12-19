"""Benchmarks exploratoires locaux sur un jeu de développement et Atlas installée."""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from cerveau.atlas_index import (
    DEFAULT_CARD_REPRESENTATION,
    _atlas_content_sha256,
    _matches,
    _read_index,
    _save_index,
    sha256_file,
)
from cerveau.candidats.atlas import load_atlas_cards

EXPERIMENT_STATUS = {
    "champs_max": "expérimental; dégrade sur le jeu de développement rapporté par l’utilisateur",
    "centrage_voisin": "expérimental; dégrade sur le jeu de développement rapporté par l’utilisateur",
}

TARGET_IDS = (
    "CPU-024", "CPU-071", "CPU-072", "INFO-084", "INFO-085",
    "HIS-048", "HIS-049", "NET-043", "PLT-003", "MAT-043", "INFO-071",
)
LENGTH_DIAGNOSTIC_IDS = ("PLT-009", "INFO-084", "INFO-085")
NEAR_TOP1_UNCERTAIN_THRESHOLD = 10  # Signal UI/rapport seulement, jamais décision.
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


def _matches_expected(card_id: str, expected: list[str]) -> bool:
    folded = card_id.casefold()
    return any(
        folded == target.casefold() or folded.startswith(target.casefold())
        for target in expected
    )


def _summarize(
    rows: list[dict[str, Any]], cards: list[dict[str, Any]],
    raw_scores: list[np.ndarray], correction: str, densities: np.ndarray | None,
    gold_targets: dict[int, list[str] | None] | None = None,
    winning_fields: list[list[str]] | None = None,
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
        query_pos = len(records)
        for idx in ranking[:10]:
            card = cards[int(idx)]
            item = {"id": card["id"], "title": card["title"], "score_raw": float(scores[idx])}
            if densities is not None:
                item["card_density_mean"] = float(densities[idx])
                item["score_adjusted"] = float(adjusted[idx])
            if winning_fields is not None:
                item["winning_field"] = winning_fields[query_pos][int(idx)]
            top10.append(item)
        top3_counts.update(card_ids[int(idx)] for idx in ranking[:3])
        near_counts.append(int(np.sum(adjusted.max() - adjusted < 0.01)))
        gaps.append(float(adjusted[ranking[0]] - adjusted[ranking[1]]) if len(ranking) > 1 else 0.0)
        target_ranks = {}
        for target in TARGET_IDS:
            matches = [i for i, card_id in enumerate(card_ids) if card_id.lower().startswith(target.lower())]
            if matches:
                target_ranks[target] = int(np.where(ranking == matches[0])[0][0]) + 1
        expected = gold_targets.get(int(query["line"])) if gold_targets else None
        gold_top1 = gold_top3 = None
        if expected is not None:
            gold_top1 = bool(expected) and _matches_expected(card_ids[int(ranking[0])], expected)
            gold_top3 = bool(expected) and any(
                _matches_expected(card_ids[int(idx)], expected) for idx in ranking[:3]
            )
        records.append({
            **query,
            "expected_ids": expected,
            "gold_status": (
                "indeterminate" if gold_targets is not None and expected is None
                else "no_card_expected" if expected == []
                else "targeted" if expected
                else None
            ),
            "gold_top1": gold_top1,
            "gold_top3": gold_top3,
            "decision": "à vérifier" if expected == [] else None,
            "no_card_top3_proposal_count": min(3, len(top10)) if expected == [] else 0,
            "top10": top10,
            "near_top1_count": near_counts[-1],
            "ranking_uncertain": near_counts[-1] >= NEAR_TOP1_UNCERTAIN_THRESHOLD,
            "ranking_uncertain_threshold": NEAR_TOP1_UNCERTAIN_THRESHOLD,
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
            "ranking_uncertain_phrase_count": sum(value >= NEAR_TOP1_UNCERTAIN_THRESHOLD for value in near_counts),
        },
        "gold_evaluation": None if gold_targets is None else {
            "targetable_phrases_scored": sum(record["gold_status"] == "targeted" for record in records),
            "top1_hits": sum(record["gold_top1"] is True for record in records),
            "top3_hits": sum(record["gold_top3"] is True for record in records),
            "indeterminate_excluded": sum(record["gold_status"] == "indeterminate" for record in records),
            "no_card_expected": sum(record["gold_status"] == "no_card_expected" for record in records),
            "no_card_top3_proposals": sum(record["no_card_top3_proposal_count"] for record in records),
            "no_card_phrases": [
                {"line": record["line"], "top3_ids": [x["id"] for x in record["top10"][:3]],
                 "proposal_count": record["no_card_top3_proposal_count"], "decision": record["decision"]}
                for record in records if record["gold_status"] == "no_card_expected"
            ],
        },
        "top3_frequency": frequency,
        "target_rank_summary": {
            card_id: {"median_rank": _median([float(r) for r in ranks]), "min_rank": min(ranks) if ranks else None,
                      "max_rank": max(ranks) if ranks else None}
            for card_id, ranks in ranks_all.items()
        },
        "phrases": records,
    }


def _load_gold_targets(path: Path | None) -> dict[int, list[str] | None] | None:
    if path is None:
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    mapping = payload.get("expected_by_line") if isinstance(payload, dict) else None
    if not isinstance(mapping, dict):
        raise TypeError("Le fichier cibles doit contenir {\"expected_by_line\": {\"2\": [\"cpu-024\"]}}")
    result: dict[int, list[str] | None] = {}
    for line, ids in mapping.items():
        if isinstance(ids, dict) and ids == {"status": "indeterminate"}:
            result[int(line)] = None
            continue
        if isinstance(ids, str):
            ids = [ids]
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError(
                f"Cibles invalides pour la ligne {line}; utiliser [] pour aucune fiche, "
                "ou {\"status\": \"indeterminate\"} pour exclure"
            )
        result[int(line)] = ids
    return result


def _token_info(encoder: Any, text: str) -> dict[str, Any] | None:
    if not hasattr(encoder, "token_lengths"):
        return None
    info = encoder.token_lengths(text, role="passage")
    return {**info, "characters": len(text), "words": len(text.split())}


def _diagnose_card_lengths(encoder: Any, cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    diagnostics = []
    for target in LENGTH_DIAGNOSTIC_IDS:
        for card in cards:
            if not card["id"].casefold().startswith(target.casefold()):
                continue
            fields = {"titre": card["title"]}
            fields.update({f"declencheur_{i+1}": trigger for i, trigger in enumerate(card["triggers"])})
            if card.get("description"):
                fields["description"] = card["description"]
            combined = _representation_text(card, DEFAULT_CARD_REPRESENTATION)
            diagnostics.append({
                "target": target, "id": card["id"], "title": card["title"],
                "combined": _token_info(encoder, combined),
                "fields": {name: _token_info(encoder, text) for name, text in fields.items()},
            })
    return diagnostics


def run_benchmark(
    phrases_path: Path, output_dir: Path, atlas_dir: Path, active_index_path: Path,
    encoder: Any, *, k_neighbors: int = 10,
    gold_targets: dict[int, list[str] | None] | None = None,
    include_neighbor_experiment: bool = False,
) -> dict[str, Any]:
    if k_neighbors < 1:
        raise ValueError("k_neighbors doit être supérieur ou égal à 1")
    rows = read_phrases(phrases_path)
    cards = load_atlas_cards(atlas_dir)
    atlas_sha = _atlas_content_sha256(atlas_dir.expanduser().resolve())
    active_index_path = active_index_path.expanduser().resolve()
    installed_index = _read_index(active_index_path)
    if gold_targets is not None:
        phrase_lines = {int(row["line"]) for row in rows}
        unknown_lines = set(gold_targets) - phrase_lines
        missing_lines = phrase_lines - set(gold_targets)
        if unknown_lines or missing_lines:
            raise ValueError(
                f"Lignes cibles invalides; inconnues={sorted(unknown_lines)}, "
                f"sans statut={sorted(missing_lines)}"
            )
        for expected_ids in gold_targets.values():
            for target in expected_ids or []:
                if not any(card["id"].casefold().startswith(target.casefold()) for card in cards):
                    raise ValueError(f"Cible inconnue dans Atlas: {target}")
    if not _matches(installed_index, atlas_sha, encoder, DEFAULT_CARD_REPRESENTATION):
        raise ValueError("Index actif absent, périmé ou incompatible; reconstruisez-le avec titre+déclencheurs+description")
    output_dir = output_dir.expanduser().resolve()
    if output_dir == active_index_path:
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
        variants[variant] = {
            "index_file": index_file.name,
            "base": _summarize(rows, cards, scores_by_query, "aucune", None, gold_targets),
        }
        if include_neighbor_experiment:
            densities = _nearest_density(vectors, k_neighbors)
            variants[variant]["centrage_voisin_experimental"] = _summarize(
                rows, cards, scores_by_query,
                f"cosine - moyenne des {min(k_neighbors, len(cards)-1)} voisins Atlas",
                densities, gold_targets,
            )

    # EXPERIMENTAL ONLY: multi-field max degraded on the reported development set;
    # never used by the production index or query path.
    fields_by_card: list[list[tuple[str, list[float]]]] = []
    for card in cards:
        field_texts = [("titre", card["title"])]
        field_texts.extend((f"declencheur_{i+1}", trigger) for i, trigger in enumerate(card["triggers"]))
        if card.get("description"):
            field_texts.append(("description", card["description"]))
        fields_by_card.append([
            (field_name, encoder.embed(field_text, role="passage"))
            for field_name, field_text in field_texts if field_text.strip()
        ])
    multi_score_rows: list[np.ndarray] = []
    multi_winner_rows: list[list[str]] = []
    for query in query_vectors:
        card_scores, card_winners = [], []
        for card_fields in fields_by_card:
            field_scores = [float(np.dot(query, np.asarray(vector, dtype=np.float32)))
                            for _, vector in card_fields]
            winner = int(np.argmax(field_scores))
            card_scores.append(field_scores[winner])
            card_winners.append(card_fields[winner][0])
        multi_score_rows.append(np.asarray(card_scores, dtype=np.float32))
        multi_winner_rows.append(card_winners)
    multi_index = output_dir / "index-champs-max.json"
    _save_index(multi_index, {
        "format": "cerveau-dev-multifield-index-v1", "score": "maximum cosine across fields",
        "atlas_sha256": atlas_sha, "model_sha256": encoder.model_sha256,
        "tokenizer_sha256": encoder.tokenizer_sha256,
        "tokenizer_version": encoder.tokenizer_version,
        "cards": [{"id": card["id"], "title": card["title"], "fields": [
            {"name": name, "vector": vector} for name, vector in fields
        ]} for card, fields in zip(cards, fields_by_card, strict=True)],
    })
    variants["champs_max"] = {
        "index_file": multi_index.name,
        "base": _summarize(rows, cards, multi_score_rows, "max cosine par champ", None,
                            gold_targets, multi_winner_rows),
    }

    result = {
        "report": "benchmark_dev_exploratoire", "exploratory_only": True,
        "training": False, "external_neutral_corpus": False,
        "phrases_file": str(phrases_path.expanduser().resolve()), "phrase_count": len(rows),
        "group_counts": {g: sum(row["group"] == g for row in rows) for g in "ABCD"},
        "atlas_path": str(atlas_dir.expanduser().resolve()), "atlas_sha256": atlas_sha,
        "active_index_path": str(active_index_path), "active_index_sha256": sha256_file(active_index_path),
        "model_sha256": encoder.model_sha256, "tokenizer_sha256": encoder.tokenizer_sha256,
        "tokenizer_version": encoder.tokenizer_version, "k_neighbors": min(k_neighbors, len(cards)-1),
        "production_representation": DEFAULT_CARD_REPRESENTATION,
        "neighbor_experiment_enabled": include_neighbor_experiment,
        "experiments": EXPERIMENT_STATUS,
        "target_ids": list(TARGET_IDS), "variants": variants,
        "token_lengths_targets": _diagnose_card_lengths(encoder, cards),
        "gold_target_source": "local mapping" if gold_targets else None,
    }
    report_json = output_dir / "benchmark-dev.json"
    report_json.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    _write_markdown(result, output_dir / "benchmark-dev.md")
    _print_markdown(result)
    print(f"Détails locaux : {report_json} ; index isolés : {output_dir}/index-*.json")
    return result


def _markdown(result: dict[str, Any]) -> str:
    lines = ["| Représentation | Méthode | Médiane near_top1_count | Médiane écart top1-top2 | Classements incertains | Top-1 gold | Top-3 gold | Propositions top-3 sans fiche | Indécidables exclus |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method == "index_file":
                continue
            metrics = summary["metrics"]
            gold = summary["gold_evaluation"]
            top1 = "—" if gold is None else f"{gold['top1_hits']}/{gold['targetable_phrases_scored']}"
            top3 = "—" if gold is None else f"{gold['top3_hits']}/{gold['targetable_phrases_scored']}"
            no_card = "—" if gold is None else f"{gold['no_card_top3_proposals']} / {gold['no_card_expected']} phrases"
            unknown = "—" if gold is None else str(gold["indeterminate_excluded"])
            label = f"{rep} (expérimental; dégrade sur dev)" if rep == "champs_max" else rep
            method_label = f"{method} (expérimental; dégrade sur dev)" if method == "centrage_voisin_experimental" else method
            lines.append(f"| {label} | {method_label} | {metrics['near_top1_count_median']:.1f} | {metrics['top1_top2_gap_median']:.8f} | {metrics['ranking_uncertain_phrase_count']} | {top1} | {top3} | {no_card} | {unknown} |")
    lines += ["", "| Variante | Méthode | ID | Fiche | Top-3 fréquence |", "|---|---|---|---|---:|"]
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method == "index_file":
                continue
            for item in summary["top3_frequency"]:
                lines.append(f"| {rep} | {method} | {item['id']} | {item['title']} | {item['top3_count']} |")
    lines += ["", "| Représentation | Méthode | ID ciblé | Rang médian / min–max |", "|---|---|---|---:|"]
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method == "index_file":
                continue
            for card_id, stats in summary["target_rank_summary"].items():
                val = "—" if stats["median_rank"] is None else f"{stats['median_rank']:.1f} / {stats['min_rank']}–{stats['max_rank']}"
                lines.append(f"| {rep} | {method} | {card_id} | {val} |")
    lines += ["", "### Statut des variantes\n"]
    for name, note in result["experiments"].items():
        lines.append(f"- `{name}` : {note}.")
    lines += ["", "### Longueurs tokenizer des fiches ciblées\n", "```json", json.dumps(result["token_lengths_targets"], ensure_ascii=False, indent=2), "```"]
    return "\n".join(lines) + "\n"


def _write_markdown(result: dict[str, Any], path: Path) -> None:
    path.write_text(
        "Exploratoire uniquement; jeu de développement, pas test indépendant; aucun entraînement.\n\n"
        + _markdown(result), encoding="utf-8"
    )


def _print_markdown(result: dict[str, Any]) -> None:
    print("Exploratoire uniquement — développement; aucun entraînement ni seuil de décision.")
    print("| Représentation | Méthode | Médiane near_top1_count | Médiane écart | Incertains | Top-1 gold | Top-3 gold | Propositions top-3 sans fiche | Indécidables exclus |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for rep, data in result["variants"].items():
        for method, summary in data.items():
            if method == "index_file":
                continue
            metrics, gold = summary["metrics"], summary["gold_evaluation"]
            top1 = "—" if gold is None else f"{gold['top1_hits']}/{gold['targetable_phrases_scored']}"
            top3 = "—" if gold is None else f"{gold['top3_hits']}/{gold['targetable_phrases_scored']}"
            no_card = "—" if gold is None else f"{gold['no_card_top3_proposals']} / {gold['no_card_expected']} phrases"
            unknown = "—" if gold is None else str(gold["indeterminate_excluded"])
            label = f"{rep} (expérimental; dégrade sur dev)" if rep == "champs_max" else rep
            method_label = f"{method} (expérimental; dégrade sur dev)" if method == "centrage_voisin_experimental" else method
            print(f"| {label} | {method_label} | {metrics['near_top1_count_median']:.1f} | {metrics['top1_top2_gap_median']:.8f} | {metrics['ranking_uncertain_phrase_count']} | {top1} | {top3} | {no_card} | {unknown} |")
    print("Top-3 complets, rangs et diagnostics de longueur : benchmark-dev.md / benchmark-dev.json.")
