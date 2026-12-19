import json

import numpy as np
import pytest

from cerveau.atlas_index import load_or_rebuild_index
from cerveau.benchmark_dev import (
    _load_gold_targets,
    _nearest_density,
    _representation_text,
    read_phrases,
    run_benchmark,
)


class FakeEncoder:
    model_sha256 = "fake-model"
    tokenizer_sha256 = "fake-tokenizer"
    tokenizer_version = "fake-v1"

    def embed(self, text, *, role):
        value = sum(ord(ch) for ch in text) + (1 if role == "query" else 0)
        vector = np.array([value % 17 + 1, len(text) % 11 + 1, 1], dtype=np.float32)
        return (vector / np.linalg.norm(vector)).tolist()


def test_read_phrases_ignores_headers_and_preserves_groups(tmp_path):
    phrases = tmp_path / "phrases.txt"
    phrases.write_text("# A - tech\nphrase a\n# note\n# D - récit\nphrase d\n", encoding="utf-8")
    result = read_phrases(phrases)
    assert [(row["group"], row["text"]) for row in result] == [("A", "phrase a"), ("D", "phrase d")]


def test_gold_targets_allow_explicit_no_card(tmp_path):
    targets = tmp_path / "cibles.json"
    targets.write_text(
        json.dumps({
            "expected_by_line": {
                "2": ["cpu-024"],
                "4": [],
                "7": {"status": "indeterminate"},
            }
        }), encoding="utf-8"
    )
    assert _load_gold_targets(targets) == {2: ["cpu-024"], 4: [], 7: None}


def test_card_representations_and_neighbor_density():
    card = {"title": "Titre", "triggers": ["déclencheur"], "description": "Explication."}
    assert _representation_text(card, "titre") == "Titre"
    assert _representation_text(card, "titre_declencheurs") == "Titre déclencheur"
    assert _representation_text(card, "titre_declencheurs_description") == "Titre déclencheur Explication."
    vectors = np.asarray([[1, 0], [0.9, 0.1], [0, 1]], dtype=np.float32)
    density = _nearest_density(vectors, 1)
    assert density[0] == pytest.approx(0.9)


def test_run_benchmark_writes_separate_indexes_and_full_precision_records(tmp_path):
    atlas = tmp_path / "atlas"
    atlas.mkdir()
    cards = [
        {"id": "cpu-024-cycle", "title_fr": "Cycle", "triggers": ["processeur"], "description": "Instructions."},
        {"id": "info-084-chiffrement", "title_fr": "Chiffrement", "triggers": ["clé"], "description": "Données protégées."},
        {"id": "plantes-001", "title_fr": "Plante", "triggers": ["racine"], "description": "Croissance."},
    ]
    for number, card in enumerate(cards):
        (atlas / f"{number}.json").write_text(json.dumps(card), encoding="utf-8")
    encoder = FakeEncoder()
    active_index = tmp_path / "active.json"
    assert load_or_rebuild_index(atlas, active_index, encoder=encoder).status.value == "rebuilt"
    active_before = active_index.read_bytes()
    phrases = tmp_path / "phrases.txt"
    phrases.write_text("# A - tech\nphrase one\n# B - out\nphrase two\n", encoding="utf-8")
    output = tmp_path / "out"
    report = run_benchmark(
        phrases, output, atlas, active_index, encoder, k_neighbors=1,
        gold_targets={2: ["cpu-024"], 4: []},
    )
    assert report["phrase_count"] == 2
    assert report["group_counts"]["A"] == 1
    assert report["group_counts"]["B"] == 1
    assert report["neighbor_experiment_enabled"] is False
    assert "centrage_voisin_experimental" not in report["variants"]["titre"]
    assert "dégrade" in report["experiments"]["champs_max"]
    assert len(list(output.glob("index-*.json"))) == 4
    assert len(report["variants"]["titre"]["base"]["phrases"][0]["top10"]) == 3
    assert report["variants"]["champs_max"]["base"]["gold_evaluation"]["targetable_phrases_scored"] == 1
    assert report["variants"]["champs_max"]["base"]["gold_evaluation"]["top3_hits"] == 1
    assert report["variants"]["titre"]["base"]["gold_evaluation"]["no_card_top3_proposals"] == 3
    no_card = report["variants"]["titre"]["base"]["gold_evaluation"]["no_card_phrases"][0]
    assert no_card["decision"] == "à vérifier"
    assert report["variants"]["champs_max"]["base"]["phrases"][0]["top10"][0]["winning_field"]
    assert report["variants"]["titre"]["base"]["phrases"][0]["top10"][0]["score_raw"] <= 1
    assert active_index.read_bytes() == active_before
    assert (output / "benchmark-dev.json").is_file()
    assert (output / "benchmark-dev.md").is_file()
