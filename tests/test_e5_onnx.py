import hashlib

import pytest

from cerveau.e5_onnx import E5OnnxEncoder


def test_adapter_rejects_unverified_model_before_loading_runtime(tmp_path):
    model = tmp_path / "weights.onnx"
    tokenizer = tmp_path / "tokenizer.json"
    model.write_bytes(b"not real weights")
    tokenizer.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256 poids E5 inattendu"):
        E5OnnxEncoder(
            model,
            tokenizer,
            expected_model_sha256="0" * 64,
            expected_tokenizer_sha256=hashlib.sha256(b"{}").hexdigest(),
        )


def test_adapter_requires_configured_model_and_tokenizer(monkeypatch):
    monkeypatch.delenv("CERVEAU_E5_MODEL_PATH", raising=False)
    monkeypatch.delenv("CERVEAU_E5_TOKENIZER_PATH", raising=False)
    with pytest.raises(ValueError, match="CERVEAU_E5_MODEL_PATH"):
        E5OnnxEncoder()
