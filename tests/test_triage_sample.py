import json
from argparse import Namespace

from tools.triage_sample import evaluate


def test_evaluate_excludes_oui_from_non_backlog_matrix(tmp_path, capsys):
    cases = []
    for index in range(4):
        cases.append({
            "item_id": f"oui-{index}",
            "reference_label": "OUI",
            "text": "local test text",
            "triage_evidence": {
                "topic_evidence_code": None,
                "atlas_coverage": {"status": "unknown", "matching_card_ids": []},
            },
        })
    for index in range(3):
        cases.append({
            "item_id": f"non-{index}",
            "reference_label": "NON",
            "text": "local test text",
            "reason_code": "out_of_context",
            "triage_evidence": {
                "negative_reason_code": "out_of_context",
                "topic_evidence_code": None,
                "atlas_coverage": {"status": "unknown", "matching_card_ids": []},
            },
        })
    for index in range(3):
        cases.append({
            "item_id": f"backlog-{index}",
            "reference_label": "BACKLOG_CATALOGUE",
            "text": "local test text",
            "triage_evidence": {
                "topic_evidence_code": "named_concept_explained",
                "atlas_coverage": {
                    "status": "confirmed_absent",
                    "matching_card_ids": [],
                },
            },
        })
    path = tmp_path / "sample.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in cases), encoding="utf-8")

    assert evaluate(Namespace(input=path)) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["n_total"] == 10
    assert report["n_in_scope"] == 6
    assert report["excluded_out_of_scope_reference_counts"] == {"OUI": 4}
    assert report["confusion_reference_by_prediction_in_scope"] == {
        "NON": {"NON": 3, "BACKLOG_CATALOGUE": 0, "à vérifier": 0},
        "BACKLOG_CATALOGUE": {"NON": 0, "BACKLOG_CATALOGUE": 3, "à vérifier": 0},
    }
    assert "indépendante de qualité" in report["caveat"]
