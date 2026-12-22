from tools.donnees.diagnostic import diagnose


def test_diagnostic_reports_priorities_without_quality_numbers(tmp_path):
    path = tmp_path / "annotations.jsonl"
    path.write_text('{"scope":"user","text_id":"t1","context_mode":"auto","source":{"license":"à documenter"},"placements":[{"decision":"refused","reason":"ambiguity"}]}\n', encoding="utf-8")
    result = diagnose(path)
    assert result["user_texts"] == 1
    assert result["quality_metrics"] is None
    assert result["refusal_reasons"] == {"ambiguity": 1}
    assert result["gold_in_training"] is False
    assert any("149" in item for item in result["priorities"])
