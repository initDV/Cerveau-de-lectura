import json
import zipfile

import pytest

from cerveau.atlas_index import IndexStatus, _card_text, load_or_rebuild_index
from cerveau.candidats.atlas import _atlas_content_sha256


class FakeEncoder:
    model_sha256 = "fake-model-sha"
    tokenizer_version = "fake-tokenizer-v1"
    tokenizer_sha256 = "fake-tokenizer-sha"

    def embed(self, text, *, role):
        # Déterministe et artificiel : vérifie le flux, pas la qualité sémantique.
        return [float(len(text)), 1.0]


def _write_atlas_cards(root, cards):
    from cerveau.candidats.atlas import ATLAS_V075_SLUGS

    domain_root = root / "domains"
    pack_index = []
    for slug in ATLAS_V075_SLUGS:
        domain = domain_root / slug
        (domain / "holograms").mkdir(parents=True, exist_ok=True)
        (domain / "manifest.json").write_text(json.dumps({"slug": slug}), encoding="utf-8")
        domain_cards = cards if slug == ATLAS_V075_SLUGS[0] else []
        for index, card in enumerate(domain_cards):
            (domain / "holograms" / f"{index}.json").write_text(json.dumps(card), encoding="utf-8")
        pack_index.append({
            "slug": slug,
            "file": f"{slug}-latest.zip",
            "sha256": "test-only",
            "hologram_count": len(domain_cards),
        })
    (root / "packs-index.json").write_text(json.dumps({"packs": pack_index}), encoding="utf-8")


def _write_atlas(root, card_id, title):
    _write_atlas_cards(root, [{"id": card_id, "title_fr": title, "triggers": [title]}])


def test_canonical_atlas_fingerprint_matches_unpacked_tree_and_flat_zip_set(tmp_path):
    from cerveau.candidats.atlas import ATLAS_V075_SLUGS, _zip_sha256

    unpacked = tmp_path / "unpacked"
    domain_root = unpacked / "domains"
    zip_set = tmp_path / "release-zips"
    domain_root.mkdir(parents=True)
    zip_set.mkdir()
    packs = []
    for slug in ATLAS_V075_SLUGS:
        manifest = json.dumps({"domain": slug}, separators=(",", ":")).encode()
        card = json.dumps({"id": slug, "title_fr": slug, "triggers": [slug]}, separators=(",", ":")).encode()
        target = domain_root / slug
        (target / "holograms").mkdir(parents=True)
        (target / "manifest.json").write_bytes(manifest)
        (target / "holograms" / "card.json").write_bytes(card)
        filename = f"{slug}-latest.zip"
        archive_path = zip_set / filename
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("./manifest.json", manifest)
            archive.writestr("./holograms/./card.json", card)
        packs.append({
            "slug": slug,
            "file": filename,
            "sha256": _zip_sha256(archive_path),
            "hologram_count": 1,
        })
    index = json.dumps({"schema_version": 1, "packs": packs}, separators=(",", ":")).encode()
    (unpacked / "packs-index.json").write_bytes(index)
    (zip_set / "packs-index-v0.7.5.json").write_bytes(index)

    assert _atlas_content_sha256(unpacked) == _atlas_content_sha256(zip_set)


def test_canonical_atlas_fingerprint_rejects_missing_index_or_pack(tmp_path):
    missing = tmp_path / "missing-index"
    missing.mkdir()
    with pytest.raises(ValueError, match="packs-index.json absent"):
        _atlas_content_sha256(missing)

    incomplete = tmp_path / "incomplete-zip-set"
    incomplete.mkdir()
    (incomplete / "packs-index.json").write_text(
        json.dumps({"packs": [{"slug": slug} for slug in (
            "001-processeur", "002-electronique", "003-informatique", "004-reseaux",
            "005-cybersecurite", "006-sante", "007-histoire", "008-geographie",
            "009-mathematiques-statistiques", "010-plantes",
        )]}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="ZIP absent ou ambigu"):
        _atlas_content_sha256(incomplete)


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
    _write_atlas_cards(atlas, [
        {"id": card_id, "title_fr": title, "triggers": [trigger]}
        for card_id, title, trigger in (("a", "A", "one"), ("b", "B", "two"), ("c", "C", "three"))
    ])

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
