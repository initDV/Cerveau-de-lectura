import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "android-learning-pilot" / "assets"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_processor_index_has_100_pinned_cards_and_verified_svg_assets():
    index_path = ASSETS / "processor" / "index.json"
    manifest = json.loads(index_path.read_text(encoding="utf-8"))
    expected_hash = manifest.pop("content_sha256")
    assert sha256(json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()) == expected_hash
    assert expected_hash == "1b596971797c18a42cf3f40fdbe7c7aa2b183c56b6c332d685fb2f28f8abfe27"
    assert manifest["source"]["commit"] == "657c75136f4415d654934968552e0cf03b4e551f"
    cards = manifest["cards"]
    assert len(cards) == 100
    assert len({card["id"] for card in cards}) == 100
    for card in cards:
        assert card["title_fr"].strip()
        assert card["description_fr"].strip()
        image = ASSETS / "processor" / card["image"]
        assert image.is_file()
        assert sha256(image.read_bytes()) == card["image_sha256"]


def test_downloadable_processor_zip_contains_index_and_all_images():
    bundle = ASSETS / "processor-index-v1.zip"
    with zipfile.ZipFile(bundle) as archive:
        names = set(archive.namelist())
        assert "processor/index.json" in names
        assert len([name for name in names if name.endswith(".svg")]) == 100
        assert all(not name.startswith("/") and ".." not in Path(name).parts for name in names)
        assert sha256(archive.read("processor/index.json")) == sha256(
            (ASSETS / "processor" / "index.json").read_bytes()
        )


def test_mobile_minilm_manifest_is_pinned_to_official_arm64_artifact():
    source = (ROOT / "android-learning-pilot/core/src/main/java/org/lectura/cerveau/core/ProcessorMiniLmBundle.kt").read_text()
    assert "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2" in source
    assert "model_qint8_arm64.onnx" in source
    assert "783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672" in source
    assert "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8" in source
    assert "AVX512" not in source
