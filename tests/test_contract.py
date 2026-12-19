import pytest

from cerveau.contract import validate_case


def case():
    return {
        "schema_version": "1.0",
        "input": {
            "text": "Le serveur démarre.",
            "context_mode": "technique",
            "candidates": [],
            "manual_decisions": [],
        },
        "output": {
            "placements": [],
            "abstentions": [],
            "conflicts": [],
            "model_version": "lite-untrained",
            "signature": "abc",
        },
    }


def test_valid_minimal_contract():
    validate_case(case())


def test_all_abstentions_need_reason():
    value = case()
    value["output"]["abstentions"] = [
        {
            "position": 2,
            "candidate_card_id": "X",
            "reason_code": "weak_trigger",
            "reason_text": "Accroche trop faible.",
        }
    ]
    validate_case(value)
    value["output"]["abstentions"][0]["reason_text"] = " "
    with pytest.raises(ValueError):
        validate_case(value)


def test_rejects_unknown_mode_and_version():
    value = case()
    value["input"]["context_mode"] = "anglais"
    with pytest.raises(ValueError):
        validate_case(value)
    value = case()
    value["schema_version"] = "2"
    with pytest.raises(ValueError):
        validate_case(value)


def test_thirty_shared_vectors_have_valid_contract():
    import json
    from pathlib import Path

    data = json.loads(Path("tests/vectors/contract-v1.json").read_text(encoding="utf-8"))
    assert len(data["vectors"]) == 30
    for vector in data["vectors"]:
        value = {
            "schema_version": data["schema_version"],
            "input": {
                key: vector[key]
                for key in ("text", "context_mode", "candidates", "manual_decisions")
            },
            "output": {
                "placements": vector["expected"]["placements"],
                "abstentions": vector["expected"]["abstentions"],
                "conflicts": [],
                "model_version": "vector",
                "signature": vector["id"],
            },
        }
        validate_case(value)
