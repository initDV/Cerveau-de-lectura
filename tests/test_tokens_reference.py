import json

import pytest

from cerveau import tokens_reference


def _tiny_tokenizer(path):
    tokenizers = pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models, pre_tokenizers, processors

    tokenizer = Tokenizer(models.WordLevel({"[UNK]": 0, "[CLS]": 1, "[SEP]": 2, "hello": 3, "world": 4}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]",
        pair="[CLS] $A [SEP] $B:1 [SEP]:1",
        special_tokens=[("[CLS]", 1), ("[SEP]", 2)],
    )
    tokenizer.save(str(path))
    return tokenizers


def test_export_reference_has_stable_ids_and_truncation(tmp_path, monkeypatch):
    tokenizer_path = tmp_path / "tokenizer.json"
    _tiny_tokenizer(tokenizer_path)
    monkeypatch.setattr(tokens_reference, "EXPECTED_TOKENIZER_SHA256", tokens_reference._sha256(tokenizer_path))
    phrases_path = tmp_path / "phrases.jsonl"
    phrases_path.write_text(
        json.dumps({"id": "short", "text": "hello world"}) + "\n"
        + json.dumps({"id": "long", "text": "hello " * 260}) + "\n"
        + json.dumps({"id": "empty", "text": ""}) + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "reference.jsonl"

    result = tokens_reference.export_reference(tokenizer_path, phrases_path, output)
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert result["phrases"] == 3
    assert result["encodings"] == 6
    assert rows[0]["record_type"] == "header"
    short_query = rows[1]
    assert short_query["prefix"] == "query: "
    assert short_query["tokens"] == ["[CLS]", "[UNK]", "hello", "world", "[SEP]"]
    assert short_query["ids"] == [1, 0, 3, 4, 2]
    assert short_query["attention_mask"] == [1] * 5
    long_query = next(row for row in rows if row.get("id") == "long" and row["prefix"] == "query: ")
    assert long_query["token_count_before_truncation"] == 263
    assert long_query["truncated_at_256"] is True
    assert len(long_query["ids"]) == 256
    assert long_query["ids"][0] == 1 and long_query["ids"][-1] == 2


def test_hash_mismatch_stops_before_writing_output(tmp_path, monkeypatch):
    tokenizer_path = tmp_path / "tokenizer.json"
    tokenizer_path.write_text("{}", encoding="utf-8")
    phrases_path = tmp_path / "phrases.jsonl"
    phrases_path.write_text('{"id":"one","text":"hello"}\n', encoding="utf-8")
    output = tmp_path / "must-not-exist.jsonl"
    monkeypatch.setattr(tokens_reference, "EXPECTED_TOKENIZER_SHA256", "0" * 64)

    with pytest.raises(ValueError, match="SHA-256 tokenizer incorrect"):
        tokens_reference.export_reference(tokenizer_path, phrases_path, output)
    assert not output.exists()
