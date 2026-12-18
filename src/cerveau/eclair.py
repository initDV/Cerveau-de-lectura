"""Cerveau Éclair: deterministic CPU-only linear scorer with auditable signals."""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any, Protocol

FEATURES = (
    "trigger_strength", "theme_context", "subject_role", "simple_mention",
    "recent_repeat", "distance_previous", "context_auto", "context_technique",
    "context_recit", "banal_words",
)
BANAL = {"dire", "faire", "chose", "truc", "grand", "petit", "important", "vraiment", "être", "avoir"}
DEMO = [
    ("Le processeur traduit l’adresse virtuelle avec le TLB.", "TLB", True),
    ("Le TLB contient des entrées de traduction d’adresses.", "TLB", True),
    ("Le mot TLB apparaît dans une liste de termes.", "TLB", False),
    ("TLB est cité dans le titre, sans explication.", "TLB", False),
    ("La table de pages associe adresse virtuelle et cadre physique.", "table de pages", True),
    ("Le terme table de pages apparaît dans le sommaire.", "table de pages", False),
    ("Android gère les composants et le cycle de vie de l’application.", "Android", True),
    ("Android figure parmi les plateformes prises en charge.", "Android", False),
    ("La programmation dynamique réutilise les sous-problèmes calculés.", "programmation dynamique", True),
    ("Le mot dynamique est seulement mentionné.", "dynamique", False),
    ("Elle est triste après avoir appris la nouvelle.", "triste", True),
    ("Le mot triste figure dans cette phrase.", "triste", False),
]


class Scorer(Protocol):
    def score(self, text: str, candidate: dict[str, Any], context_mode: str = "auto",
              placed: list[dict[str, Any]] | None = None) -> dict[str, Any]: ...


def _tokens(text: str) -> list[str]:
    return re.findall(r"[\w'-]+", text.casefold(), flags=re.UNICODE)


def extract_features(text: str, candidate: dict[str, Any], context_mode: str = "auto",
                     placed: list[dict[str, Any]] | None = None) -> dict[str, float]:
    triggers = [str(x) for x in candidate.get("triggers", []) if str(x).strip()]
    title = str(candidate.get("title", ""))
    start, end = int(candidate.get("start", 0) or 0), int(candidate.get("end", 0) or 0)
    if not triggers:
        triggers = [title]
    span = text[max(0, start):max(start, end)] if end > start else ""
    nearby = text[max(0, start - 90):min(len(text), end + 90)] if end > start else text[:180]
    words = _tokens(nearby)
    matched = max((len(set(_tokens(t)) & set(words)) / max(1, len(set(_tokens(t)))) for t in triggers), default=0.0)
    theme = len(set(_tokens(title)) & set(words)) / max(1, len(set(_tokens(title)))) if title else 0.0
    phrase_lower = text.casefold()
    phrase = max(triggers, key=len, default=title).casefold()
    occurrences = [m.start() for m in re.finditer(re.escape(phrase), phrase_lower)] if phrase else []
    repeated = len(occurrences) > 1
    subject = False
    if span:
        before = text[max(0, start - 45):start].casefold()
        sentence_start = max((before.rfind(mark) for mark in ".!?\n"), default=-1)
        prefix = before[sentence_start + 1:].strip()
        subject = bool(prefix == "" or re.search(r"^(?:le|la|les|un|une|l['’])\s*$", prefix))
    mention_markers = ("le mot", "le terme", "apparaît", "figure", "mention", "cité", "liste", "titre", "sommaire", "commentaire")
    mention = any(marker in nearby.casefold() for marker in mention_markers)
    previously = [int(p.get("start", 0) or 0) for p in (placed or []) if p.get("card_id") != candidate.get("card_id")]
    distance = min((abs(start - pos) for pos in previously), default=160)
    banal_count = sum(token in BANAL for token in words) / max(1, len(words))
    mode = context_mode if context_mode in {"auto", "technique", "recit"} else "auto"
    return {
        "trigger_strength": round(matched, 6), "theme_context": round(theme, 6),
        "subject_role": float(subject), "simple_mention": float(mention),
        "recent_repeat": float(repeated), "distance_previous": min(1.0, distance / 160),
        "context_auto": float(mode == "auto"), "context_technique": float(mode == "technique"),
        "context_recit": float(mode == "recit"), "banal_words": round(banal_count, 6),
    }


class LinearScorer:
    def __init__(self, model: dict[str, Any]):
        self.model = model

    def score(self, text: str, candidate: dict[str, Any], context_mode: str = "auto",
              placed: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        values = extract_features(text, candidate, context_mode, placed)
        weights = self.model["weights"]
        contributions = {key: values[key] * weights[key] for key in FEATURES}
        logit = self.model["bias"] + sum(contributions.values())
        probability = 1 / (1 + math.exp(-max(-40, min(40, logit))))
        reasons = []
        if probability < self.model.get("threshold", 0.5):
            negatives = sorted((v, k) for k, v in contributions.items() if v < 0)
            reason_map = {
                "simple_mention": "Le contexte indique une simple mention, pas une explication.",
                "recent_repeat": "Le déclencheur est répété dans ce passage.",
                "trigger_strength": "Les mots déclencheurs sont faiblement présents autour du passage.",
                "theme_context": "Le thème de la fiche correspond peu au contexte local.",
                "banal_words": "Le passage contient surtout des mots banals pour cette fiche.",
                "distance_previous": "Un autre hologramme est très proche dans le passage.",
            }
            reasons = [reason_map[key] for _, key in negatives[:2] if key in reason_map]
        return {"place": probability >= self.model.get("threshold", 0.5),
                "probability": round(probability, 6), "features": values,
                "contributions": contributions, "reasons_fr": reasons}


def _examples() -> list[tuple[str, dict[str, Any], str, int]]:
    out = []
    for text, trigger, positive in DEMO:
        start = text.casefold().find(trigger.casefold())
        candidate = {"card_id": "demo", "title": trigger, "triggers": [trigger],
                     "start": max(0, start), "end": max(0, start) + len(trigger)}
        out.append((text, candidate, "auto", int(positive)))
    return out


def _read_examples(path: Path) -> tuple[list[tuple[str, dict[str, Any], str, int]], int]:
    rows = []
    real_texts = set()
    if not path.exists():
        return rows, 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("scope") != "user" or row.get("statut") != "valide":
            continue
        real_texts.add(row.get("text_id", row.get("text", "")))
        row_examples = 0
        for item in row.get("placements", []):
            decision = item.get("decision")
            if decision not in {"placed", "added", "refused", "not_selected"}:
                continue
            candidate = {"card_id": item.get("candidate_id", ""), "title": item.get("title", ""),
                         "triggers": item.get("triggers", [item.get("title", "")]),
                         "start": item.get("start", 0), "end": item.get("end", 0)}
            rows.append((row["text"], candidate, row.get("context_mode", "auto"),
                         int(decision in {"placed", "added"})))
            row_examples += 1
        if row_examples == 0:
            top_decision = row.get("decision", {})
            action = top_decision.get("action") if isinstance(top_decision, dict) else top_decision
            if action in {"reject", "all_good", "corrected"}:
                rows.append((row["text"], {"card_id": "", "title": "", "triggers": [],
                                            "start": 0, "end": 0},
                             row.get("context_mode", "auto"), 0))
    return rows, len(real_texts)


def _fit(examples: list[tuple[str, dict[str, Any], str, int]]) -> tuple[float, dict[str, float]]:
    # Deterministic batch gradient descent; fixed iterations and no third-party dependencies.
    bias, weights = 0.0, {key: 0.0 for key in FEATURES}
    prepared = [(extract_features(text, cand, mode), label) for text, cand, mode, label in examples]
    rate, regularization = 0.16, 0.015
    for _ in range(500):
        gb = 0.0
        gradients = {key: 0.0 for key in FEATURES}
        for vector, label in prepared:
            z = bias + sum(weights[key] * vector[key] for key in FEATURES)
            p = 1 / (1 + math.exp(-max(-40, min(40, z))))
            error = p - label
            gb += error
            for key in FEATURES:
                gradients[key] += error * vector[key]
        n = len(prepared)
        bias -= rate * gb / n
        for key in FEATURES:
            weights[key] -= rate * (gradients[key] / n + regularization * weights[key])
    return bias, {k: round(v, 8) for k, v in weights.items()}


def train(annotation_path: Path, output_path: Path, demo_path: Path | None = None) -> dict[str, Any]:
    examples, text_count = _read_examples(annotation_path)
    demo_mode = not examples
    if demo_mode:
        examples = _examples()
    if not examples:
        raise ValueError("Aucun exemple d’entraînement valide.")
    bias, weights = _fit(examples)
    model = {"model": "cerveau-eclair-linear-v1", "reference_commit": "e563bbbdea5553ec62842a0e1a7b214bffeb1fd4", "features": list(FEATURES),
             "bias": round(bias, 8), "weights": weights, "threshold": 0.5,
             "training_mode": "données de démonstration" if demo_mode else "annotations humaines",
             "annotated_texts": text_count, "training_examples": len(examples),
             "small_sample_warning": (not demo_mode and text_count < 150),
             "quality_metrics": None if demo_mode or text_count < 150 else "à évaluer sur le jeu d’or indépendant"}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(model, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return model


def compare_gold(model: dict[str, Any], gold_path: Path) -> dict[str, Any]:
    if model["training_mode"] == "données de démonstration":
        raise ValueError("Données de démonstration : aucun verdict de qualité ne peut être publié.")
    if not gold_path.exists():
        raise FileNotFoundError(f"Jeu d’or absent : {gold_path}")
    scorer = LinearScorer(model)
    correct_model = correct_reference = total = 0
    mistakes = []
    for line in gold_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("scope") != "gold-pass-1":
            raise ValueError("Le comparateur accepte uniquement les résultats de la première passe gold.")
        for candidate in row.get("placements", []):
            label = candidate.get("decision") in {"placed", "added"}
            features_candidate = {"card_id": candidate.get("candidate_id"), "title": candidate.get("title", ""),
                                  "triggers": candidate.get("triggers", []), "start": candidate.get("start", 0),
                                  "end": candidate.get("end", 0)}
            prediction = scorer.score(row["text"], features_candidate, row.get("context_mode", "auto"))["place"]
            reference = bool(candidate.get("engine_placed", False))
            correct_model += prediction == label
            correct_reference += reference == label
            total += 1
            if prediction != label:
                mistakes.append({"text_id": row.get("text_id"), "candidate_id": candidate.get("candidate_id"),
                                 "human": label, "eclair": prediction, "reference": reference})
    if total == 0:
        raise ValueError("Aucun jugement candidat trouvé dans l’export gold.")
    return {"examples": total, "eclair_accuracy": correct_model / total,
            "reference_accuracy": correct_reference / total,
            "difference_points": round(100 * (correct_model - correct_reference), 2),
            "mistakes": mistakes}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/annotations/annotations.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("models/eclair.json"))
    parser.add_argument("--compare-gold", type=Path, help="Comparer à la référence sur gold-pass-1.jsonl")
    args = parser.parse_args()
    model = train(args.input, args.output)
    print(f"Cerveau Éclair entraîné : {model['training_mode']} ; {model['training_examples']} exemples ; {args.output}")
    if model["training_mode"] == "données de démonstration":
        print(f"Données de démonstration — données annotées : {model['annotated_texts']}. Aucun chiffre de qualité n’est calculé.")
        if args.compare_gold:
            print("Données de démonstration — verdict interdit; fournissez des annotations humaines admissibles.")
    else:
        print(f"{model['annotated_texts']} textes utilisateur validés utilisés.")
        if model["small_sample_warning"]:
            print("Petit échantillon : aucune métrique de qualité ne sera revendiquée sans évaluation gold indépendante.")
        if args.compare_gold:
            result = compare_gold(model, args.compare_gold)
            lead = "meilleur" if result["difference_points"] > 0 else "moins bon" if result["difference_points"] < 0 else "à égalité"
            print(f"Verdict : {lead} de {abs(result['difference_points']):.2f} points face à la référence figée; erreurs : {len(result['mistakes'])}/{result['examples']}.")
            for mistake in result["mistakes"]:
                print(json.dumps(mistake, ensure_ascii=False))


if __name__ == "__main__":
    main()
