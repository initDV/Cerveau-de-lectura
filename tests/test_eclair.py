import json

import pytest

from cerveau.eclair import LinearScorer, compare_gold, extract_features, train


def test_training_is_deterministic_and_marks_demo_data(tmp_path):
    path = tmp_path / "weights.json"
    first = train(tmp_path / "missing.jsonl", path)
    content = path.read_text(encoding="utf-8")
    second = train(tmp_path / "missing.jsonl", path)
    assert content == path.read_text(encoding="utf-8")
    assert first == second
    assert first["training_mode"] == "données de démonstration"
    assert first["quality_metrics"] is None
    assert json.loads(content)["model"] == "cerveau-eclair-linear-v1"
    with pytest.raises(ValueError, match="démonstration"):
        compare_gold(first, tmp_path / "gold.jsonl")


def test_user_only_training_counts_validation_status_and_no_match_negatives(tmp_path):
    path = tmp_path / "annotations.jsonl"
    output = tmp_path / "weights.json"
    rows = [
        {"scope": "user", "statut": "valide", "text_id": "approved", "text": "Phrase neutre.",
         "decision": {"action": "reject"}, "placements": []},
        {"scope": "user", "statut": "brouillon", "text_id": "draft", "text": "Draft.",
         "decision": {"action": "accept"}, "placements": []},
        {"scope": "demo", "statut": "valide", "text_id": "demo", "text": "Demo.", "placements": []},
        {"scope": "backlog", "statut": "valide", "text_id": "backlog", "text": "Backlog.", "decision": {"action": "reject"}, "placements": []},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    model = train(path, output)
    assert model["training_mode"] == "annotations humaines"
    assert model["annotated_texts"] == 1
    assert model["training_examples"] == 1
    assert model["small_sample_warning"] is True
    assert model["quality_metrics"] is None


def test_features_and_french_explanation_are_signal_based():
    model = {"weights": {"trigger_strength": -1, "theme_context": 0, "subject_role": 0,
              "simple_mention": -3, "recent_repeat": -1, "distance_previous": 0,
              "context_auto": 0, "context_technique": 0, "context_recit": 0,
              "banal_words": 0}, "bias": 0, "threshold": 0.5}
    text = "Le mot TLB apparaît dans une liste de termes."
    start = text.find("TLB")
    candidate = {"title": "TLB", "triggers": ["TLB"], "start": start, "end": start + 3}
    features = extract_features(text, candidate)
    assert features["simple_mention"] == 1
    result = LinearScorer(model).score(text, candidate)
    assert not result["place"]
    assert "simple mention" in result["reasons_fr"][0]
