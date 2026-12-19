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


def test_token_lengths_reports_actual_limit_and_full_length():
    class Encoded:
        def __init__(self, ids):
            self.ids = ids

    class TokenizerStub:
        truncation = True

        def encode(self, text):
            count = len(text.split()) + 1  # simulated leading special token
            return Encoded([0] * min(count, 256) if self.truncation else [0] * count)

        def no_truncation(self):
            self.truncation = False

        def enable_truncation(self, *, max_length):
            assert max_length == 256
            self.truncation = True

    encoder = E5OnnxEncoder.__new__(E5OnnxEncoder)
    encoder._tokenizer = TokenizerStub()
    result = encoder.token_lengths("mot " * 300, role="passage")
    assert result == {
        "tokens_before_truncation": 302,
        "tokens_after_truncation": 256,
        "truncated": True,
    }
    assert encoder._tokenizer.truncation is True
