import json

import pytest

from cerveau import tokens_reference


def _tiny_tokenizer(path, kind="WordLevel"):
    pytest.importorskip("tokenizers")
    from tokenizers import Tokenizer, models, pre_tokenizers, processors

    if kind == "Unigram":
        vocab = [
            ("<unk>", 0.0), ("▁", 0.0), ("h", 0.0), ("e", 0.0), ("l", 0.0),
            ("o", 0.0), ("w", 0.0), ("r", 0.0), ("d", 0.0), ("▁hello", 0.0),
            ("▁world", 0.0), ("query", 0.0), (":", 0.0), ("passage", 0.0),
        ]
        model = models.Unigram(vocab, unk_id=0, byte_fallback=False)
        tokenizer = Tokenizer(model)
        tokenizer.pre_tokenizer = pre_tokenizers.Metaspace(replacement="▁", prepend_scheme="always")
    else:
        tokenizer = Tokenizer(models.WordLevel(
            {"[UNK]": 0, "[CLS]": 1, "[SEP]": 2, "hello": 3, "world": 4}, unk_token="[UNK]"
        ))
        tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer.add_special_tokens(["[CLS]", "[SEP]"])
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]",
        pair="[CLS] $A [SEP] $B:1 [SEP]:1",
        special_tokens=[("[CLS]", tokenizer.token_to_id("[CLS]")), ("[SEP]", tokenizer.token_to_id("[SEP]"))],
    )
    tokenizer.save(str(path))
    return tokenizer


def _phrases_file(path):
    path.write_text(
        json.dumps({"id": "short", "text": "hello world"}) + "\n"
        + json.dumps({"id": "long", "text": "hello " * 260}) + "\n"
        + json.dumps({"id": "empty", "text": ""}) + "\n",
        encoding="utf-8",
    )


def test_export_reference_has_stable_ids_and_truncation(tmp_path, monkeypatch):
    tokenizer_path = tmp_path / "tokenizer.json"
    _tiny_tokenizer(tokenizer_path)
    monkeypatch.setattr(tokens_reference, "EXPECTED_TOKENIZER_SHA256", tokens_reference._sha256(tokenizer_path))
    phrases_path = tmp_path / "phrases.jsonl"
    _phrases_file(phrases_path)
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


def test_unigram_list_vocab_header_and_complete_export(tmp_path, monkeypatch):
    tokenizer_path = tmp_path / "unigram-tokenizer.json"
    _tiny_tokenizer(tokenizer_path, kind="Unigram")
    config = json.loads(tokenizer_path.read_text(encoding="utf-8"))
    assert config["model"]["type"] == "Unigram"
    assert isinstance(config["model"]["vocab"], list)
    monkeypatch.setattr(tokens_reference, "EXPECTED_TOKENIZER_SHA256", tokens_reference._sha256(tokenizer_path))
    phrases_path = tmp_path / "phrases.jsonl"
    _phrases_file(phrases_path)
    output = tmp_path / "unigram-reference.jsonl"

    result = tokens_reference.export_reference(tokenizer_path, phrases_path, output)
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    header = rows[0]
    assert result["encodings"] == 6
    assert header["model_type"] == "Unigram"
    assert header["vocabulary_size"] == 14
    assert header["unk_id"] == 0
    assert header["unk_token"] == "<unk>"
    assert header["special_token_ids"] == {"[CLS]": 14, "[SEP]": 15, "<unk>": 0}
    assert rows[1]["ids"] == [14, 1, 11, 12, 9, 10, 15]
    assert rows[1]["tokens"] == ["[CLS]", "▁", "query", ":", "▁hello", "▁world", "[SEP]"]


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
