import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "android-learning-pilot" / "assets"
EXPECTED_ATLAS_HASH = "46350dec1b3bc283770d9c16c72d0852c07527ada32ff4efab0fb141fdc63526"
EXPECTED_ATLAS_ZIP_SHA256 = "d8708d668ff17ad17d76a59d6ea02725538874f53073e48153e8db83c1924206"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_atlas_index_has_650_pinned_cards_and_verified_svg_assets():
    index_path = ASSETS / "atlas" / "index.json"
    manifest = json.loads(index_path.read_text(encoding="utf-8"))
    expected_hash = manifest.pop("content_sha256")
    assert sha256(json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()) == expected_hash
    assert expected_hash == EXPECTED_ATLAS_HASH
    assert manifest["source"]["commit"] == "7916078cd269935f45ae24f01568a7aee1b48257"
    assert manifest["source"]["branch"] == "arena/fddc5e6f-atlas"
    cards = manifest["cards"]
    assert len(cards) == 650
    assert len({card["id"] for card in cards}) == 650
    assert len(manifest["domains"]) == 10
    assert sum(domain["count"] for domain in manifest["domains"]) == 650
    assert manifest["pitfalls_uncertain_count"] == sum(card["pitfalls_uncertain"] for card in cards) == 216
    assert all(re.fullmatch(r"[a-z]+-[0-9]{3}-[a-z0-9-]+", card["id"]) for card in cards)
    for card in cards:
        assert card["title_fr"].strip()
        assert card["description_fr"].strip()
        assert card["when_to_use"].strip()
        image = ASSETS / "atlas" / card["image"]
        assert image.is_file()
        assert sha256(image.read_bytes()) == card["image_sha256"]


def test_downloadable_atlas_zip_contains_index_and_all_images():
    bundle = ASSETS / "atlas-index-650-v1.zip"
    assert sha256(bundle.read_bytes()) == EXPECTED_ATLAS_ZIP_SHA256
    with zipfile.ZipFile(bundle) as archive:
        names = set(archive.namelist())
        assert "atlas/index.json" in names
        assert len([name for name in names if name.endswith(".svg")]) == 650
        assert all(not name.startswith("/") and ".." not in Path(name).parts for name in names)
        assert sha256(archive.read("atlas/index.json")) == sha256((ASSETS / "atlas" / "index.json").read_bytes())


def test_mobile_minilm_manifest_is_pinned_to_official_arm64_artifact():
    source = (ROOT / "android-learning-pilot/core/src/main/java/org/lectura/cerveau/core/ProcessorMiniLmBundle.kt").read_text()
    assert "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2" in source
    assert "model_qint8_arm64.onnx" in source
    assert "783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672" in source
    assert "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8" in source
    assert "AVX512" not in source


def test_atlas_build_tool_requires_exact_source_commit():
    script = (ROOT / "tools/build_android_atlas_bundle.py").read_text()
    assert "7916078cd269935f45ae24f01568a7aee1b48257" in script
    assert "uncertain_ids" in script
    assert "pitfalls_uncertain" in script
