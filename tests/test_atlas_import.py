import json
import zipfile

from cerveau.candidats.atlas import (
    _ATLAS_CACHE,
    _ATLAS_CACHE_MAXSIZE,
    _atlas_content_sha256,
    load_atlas_cards,
)


def test_import_atlas_metadata_with_native_triggers(tmp_path):
    card = {"id": "cpu-040-demo", "title_fr": "CPU-040 — TLB", "triggers": ["TLB · table de pages"]}
    path = tmp_path / "domains" / "processor" / "holograms" / "cpu-040.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(card), encoding="utf-8")
    result = load_atlas_cards(tmp_path)
    assert result == [
        {
            "id": "cpu-040-demo",
            "title": "CPU-040 — TLB",
            "triggers": ["TLB · table de pages"],
            "description": "",
            "source": "domains/processor/holograms/cpu-040.json",
        }
    ]


def test_import_released_pack_zip_with_lectura_fiche_format(tmp_path):
    archive = tmp_path / "pack.zip"
    with zipfile.ZipFile(archive, "w") as pack:
        pack.writestr(
            "fiches.json",
            json.dumps(
                [{"id": "android-example", "nom": "Android", "expressions": ["Android composants"]}]
            ),
        )
    assert load_atlas_cards(archive)[0]["id"] == "android-example"


def test_replacing_zip_pack_at_same_path_invalidates_cache_and_hashes_manifest(tmp_path):
    archive = tmp_path / "pack.zip"

    def write_pack(card_id, version):
        with zipfile.ZipFile(archive, "w") as pack:
            pack.writestr("manifest.json", json.dumps({"version": version}))
            pack.writestr(
                "domains/demo/holograms/card.json",
                json.dumps({"id": card_id, "title_fr": card_id, "triggers": [card_id]}),
            )

    write_pack("first", 1)
    first_hash = _atlas_content_sha256(archive)
    assert load_atlas_cards(archive)[0]["id"] == "first"

    write_pack("first", 2)
    assert _atlas_content_sha256(archive) != first_hash  # manifest seul mis à jour
    assert load_atlas_cards(archive)[0]["id"] == "first"

    write_pack("second", 3)
    assert _atlas_content_sha256(archive) != first_hash
    assert load_atlas_cards(archive)[0]["id"] == "second"


def test_atlas_cache_is_bounded_to_four_content_versions(tmp_path):
    _ATLAS_CACHE.clear()
    for index in range(_ATLAS_CACHE_MAXSIZE + 1):
        pack = tmp_path / f"pack-{index}"
        pack.mkdir()
        (pack / "card.json").write_text(
            json.dumps({"id": str(index), "title_fr": str(index), "triggers": [str(index)]}),
            encoding="utf-8",
        )
        load_atlas_cards(pack)
    assert len(_ATLAS_CACHE) == _ATLAS_CACHE_MAXSIZE
