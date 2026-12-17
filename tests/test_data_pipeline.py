import json

import pytest

from tools.donnees.pipeline import build


def annotation(text, source="rak_correction", source_id=None):
    record = {
        "schema_version": "1.0",
        "text": text,
        "context_mode": "auto",
        "candidates": [],
        "decision": {"action": "reject", "card_id": ""},
        "reason_code": "weak_trigger",
        "reason": "Déclencheur isolé.",
        "source": {"kind": source, "license": "original"},
        "annotator": "Rak",
        "date": "2026-12-17",
    }
    if source_id:
        record["source_id"] = source_id
    return record


def write(path, records):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8"
    )


def test_pipeline_deduplicates_and_keeps_gold_out(tmp_path):
    pool, gold = tmp_path / "pool.jsonl", tmp_path / "gold.jsonl"
    write(
        pool,
        [annotation("Premier texte"), annotation("Premier   texte"), annotation("Deuxième texte")],
    )
    write(gold, [annotation("Texte or réservé", "gold")])
    report = build(pool, gold, tmp_path / "splits", seed=42, validation_ratio=0.5)
    assert report["duplicates_removed"] == 1
    assert report["train_records"] + report["validation_records"] == 2
    assert report["gold_never_in_train"] is True
    assert "Texte or réservé" not in (tmp_path / "splits/train.jsonl").read_text(encoding="utf-8")
    assert "Texte or réservé" not in (tmp_path / "splits/validation.jsonl").read_text(
        encoding="utf-8"
    )


def test_pipeline_detects_gold_leak_and_gold_as_input(tmp_path):
    pool, gold = tmp_path / "pool.jsonl", tmp_path / "gold.jsonl"
    write(pool, [annotation("Même texte")])
    write(gold, [annotation("Même texte", "gold")])
    with pytest.raises(ValueError, match="Fuite"):
        build(pool, gold, tmp_path / "out", seed=1, validation_ratio=0.2)
    with pytest.raises(ValueError, match="ne peut jamais"):
        build(gold, gold, tmp_path / "out", seed=1, validation_ratio=0.2)


def test_pipeline_is_deterministic(tmp_path):
    pool, gold = tmp_path / "pool.jsonl", tmp_path / "gold.jsonl"
    write(pool, [annotation(f"Texte numéro {i}") for i in range(10)])
    write(gold, [])
    first = build(pool, gold, tmp_path / "a", seed=77, validation_ratio=0.2)
    second = build(pool, gold, tmp_path / "b", seed=77, validation_ratio=0.2)
    assert first["train_sha256"] == second["train_sha256"]
    assert first["validation_sha256"] == second["validation_sha256"]


def test_source_group_never_splits_across_train_and_validation(tmp_path):
    pool, gold = tmp_path / "pool.jsonl", tmp_path / "gold.jsonl"
    write(
        pool,
        [
            annotation("Même video segment 1", source_id="video-1"),
            annotation("Même video segment 2", source_id="video-1"),
            annotation("Autre source A"),
            annotation("Autre source B"),
        ],
    )
    write(gold, [])
    build(pool, gold, tmp_path / "out", seed=13, validation_ratio=0.5)
    train = [
        json.loads(line)
        for line in (tmp_path / "out/train.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    valid = [
        json.loads(line)
        for line in (tmp_path / "out/validation.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert not ({r.get("source_id") for r in train} & {r.get("source_id") for r in valid} - {None})
