import json
from argparse import Namespace

from cerveau import cli


class FakeEncoder:
    model_sha256 = "m-sha"
    tokenizer_version = "tok-v1"
    tokenizer_sha256 = "t-sha"

    def embed(self, text, *, role):
        return [float(len(text)), 1.0]


def test_analyse_writes_local_jsonl_with_top3_version_and_safe_decision(tmp_path, monkeypatch):
    atlas = tmp_path / "atlas"
    atlas.mkdir()
    (atlas / "card.json").write_text(
        json.dumps({"id": "c1", "title_fr": "Sujet", "triggers": ["Sujet"]}),
        encoding="utf-8",
    )
    text_file = tmp_path / "input.txt"
    text_file.write_text("Phrase de test\nAutre phrase\n", encoding="utf-8")
    jsonl = tmp_path / "logs" / "run.jsonl"
    readable = tmp_path / "logs" / "run.txt"
    monkeypatch.setattr(cli, "_encoder", lambda: FakeEncoder())

    result = cli._run_analysis(
        Namespace(
            input=text_file,
            atlas_dir=atlas,
            index=tmp_path / "cache" / "index.json",
            journal_jsonl=jsonl,
            journal_texte=readable,
        )
    )

    rows = [json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines()]
    assert result == 0
    assert len(rows) == 2
    assert rows[0]["decision"] == "à vérifier"
    assert rows[0]["top3"][0]["id"] == "c1"
    assert rows[0]["model_sha256"] == "m-sha"
    assert rows[0]["tokenizer_sha256"] == "t-sha"
    assert "Atlas:" in readable.read_text(encoding="utf-8")
