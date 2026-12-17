import json
import zipfile

from cerveau.candidats.atlas import load_atlas_cards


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
