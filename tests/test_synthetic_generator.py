import json

from tools.donnees.generate_synthetic import CASES, main


def test_synthetic_examples_are_explicitly_marked(tmp_path, monkeypatch):
    output = tmp_path / "rare.jsonl"
    monkeypatch.setattr("sys.argv", ["generate_synthetic", "--output", str(output)])
    main()
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(records) == len(CASES)
    assert all(row["synthetic"] is True and row["source"]["kind"] == "synthetic" for row in records)
