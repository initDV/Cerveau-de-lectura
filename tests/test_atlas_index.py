import json

import pytest

from cerveau.atlas_index import IndexStatus, _card_text, load_or_rebuild_index


class FakeEncoder:
    model_sha256 = "fake-model-sha"
    tokenizer_version = "fake-tokenizer-v1"
    tokenizer_sha256 = "fake-tokenizer-sha"

    def embed(self, text, *, role):
        # Déterministe et artificiel : vérifie le flux, pas la qualité sémantique.
        return [float(len(text)), 1.0]


def _write_atlas(root, card_id, title):
    root.mkdir(exist_ok=True)
    (root / "manifest.json").write_text(json.dumps({"release": card_id}), encoding="utf-8")
    (root / "card.json").write_text(
        json.dumps({"id": card_id, "title_fr": title, "triggers": [title]}),
        encoding="utf-8",
    )


def test_versioned_card_representations():
    card = {"title": "Titre", "triggers": ["déclencheur"], "description": "Description"}
    assert _card_text(card) == "Titre déclencheur Description"
    assert _card_text(card, "titre") == "Titre"
    assert _card_text(card, "titre_declencheurs") == "Titre déclencheur"


def test_missing_or_stale_index_abstains_without_encoder(tmp_path):
    atlas = tmp_path / "atlas"
    index_path = tmp_path / "index.json"
    _write_atlas(atlas, "one", "Un sujet")

    missing = load_or_rebuild_index(atlas, index_path, encoder=None)
    assert missing.status is IndexStatus.VERIFY
    assert not index_path.exists()

    built = load_or_rebuild_index(atlas, index_path, encoder=FakeEncoder())
    assert built.status is IndexStatus.REBUILT
    _write_atlas(atlas, "two", "Un autre sujet")
    stale = load_or_rebuild_index(atlas, index_path, encoder=None)
    assert stale.status is IndexStatus.VERIFY


def test_index_reports_full_precision_gap_and_near_top1_count(tmp_path):
    from cerveau.atlas_index import IndexStatus, load_or_rebuild_index

    atlas = tmp_path / "atlas"
    atlas.mkdir()
    cards = [("a", "A", "one"), ("b", "B", "two"), ("c", "C", "three")]
    for card_id, title, trigger in cards:
        (atlas / f"{card_id}.json").write_text(
            json.dumps({"id": card_id, "title_fr": title, "triggers": [trigger]}),
            encoding="utf-8",
        )

    class RankedEncoder(FakeEncoder):
        def embed(self, text, *, role):
            return {
                "query: query": [1.0, 0.0],
                "A one": [1.0, 0.0],
                "B two": [0.99995, 0.01],
                "C three": [0.98, 0.2],
            }["query: query" if role == "query" else text]

    result = load_or_rebuild_index(atlas, tmp_path / "ranked.json", encoder=RankedEncoder(), query="query")
    assert result.status is IndexStatus.REBUILT
    assert result.top1_top2_gap == pytest.approx(0.00005)
    assert result.near_top1_count == 2  # includes top-1; third differs by at least 0.01


def test_fake_encoder_rebuilds_after_atlas_change_and_checks_index_versions(tmp_path):
    atlas = tmp_path / "atlas"
    index_path = tmp_path / "cache" / "index.json"
    _write_atlas(atlas, "one", "Premier thème")
    encoder = FakeEncoder()

    first = load_or_rebuild_index(atlas, index_path, encoder=encoder, query="une phrase")
    assert first.status is IndexStatus.REBUILT
    assert first.top3[0]["id"] == "one"
    ready = load_or_rebuild_index(atlas, index_path, encoder=encoder)
    assert ready.status is IndexStatus.READY

    old_sha = first.atlas_sha256
    _write_atlas(atlas, "two", "Deuxième thème")
    updated = load_or_rebuild_index(atlas, index_path, encoder=encoder)
    assert updated.status is IndexStatus.REBUILT
    assert updated.atlas_sha256 != old_sha
    stored = json.loads(index_path.read_text(encoding="utf-8"))
    assert stored["cards"][0]["id"] == "two"
    assert stored["tokenizer_sha256"] == encoder.tokenizer_sha256
    assert stored["format"] == "cerveau-atlas-index-v2"
    assert stored["representation"] == "titre_declencheurs_description"
    title_only = load_or_rebuild_index(atlas, index_path, encoder=encoder, representation="titre")
    assert title_only.status is IndexStatus.REBUILT
    assert json.loads(index_path.read_text(encoding="utf-8"))["representation"] == "titre"
    restored_default = load_or_rebuild_index(atlas, index_path, encoder=encoder)
    assert restored_default.status is IndexStatus.REBUILT

    changed_encoder = FakeEncoder()
    changed_encoder.model_sha256 = "different-model-sha"
    model_stale = load_or_rebuild_index(atlas, index_path, encoder=changed_encoder)
    assert model_stale.status is IndexStatus.REBUILT
    changed_encoder.tokenizer_version = "different-tokenizer"
    tokenizer_stale = load_or_rebuild_index(atlas, index_path, encoder=changed_encoder)
    assert tokenizer_stale.status is IndexStatus.REBUILT
    changed_encoder.tokenizer_sha256 = "different-tokenizer-sha"
    tokenizer_hash_stale = load_or_rebuild_index(atlas, index_path, encoder=changed_encoder)
    assert tokenizer_hash_stale.status is IndexStatus.REBUILT
