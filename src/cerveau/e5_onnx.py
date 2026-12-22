"""Adaptateur ONNX pour multilingual-e5-small; les artefacts restent externes."""
from __future__ import annotations

import os
from pathlib import Path

from cerveau.atlas_index import sha256_file

MODEL_SHA256 = "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88"
TOKENIZER_SHA256 = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
MODEL_REVISION = "6a0d452a575215f80b8f66276dd4ee5d504942c6"
TOKENIZER_REVISION = "ffdcc22a9a5c973ef0470385cef91e1ecb461d9f"


class E5OnnxEncoder:
    """Validates pinned local artifacts and exposes normalized query/passage vectors."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        tokenizer_path: str | Path | None = None,
        *,
        expected_model_sha256: str = MODEL_SHA256,
        expected_tokenizer_sha256: str = TOKENIZER_SHA256,
        tokenizer_version: str = TOKENIZER_REVISION,
    ) -> None:
        model_path = model_path or os.environ.get("CERVEAU_E5_MODEL_PATH")
        tokenizer_path = tokenizer_path or os.environ.get("CERVEAU_E5_TOKENIZER_PATH")
        if not model_path or not tokenizer_path:
            raise ValueError("Définir CERVEAU_E5_MODEL_PATH et CERVEAU_E5_TOKENIZER_PATH")
        self.model_path = Path(model_path).expanduser()
        self.tokenizer_path = Path(tokenizer_path).expanduser()
        self.model_sha256 = sha256_file(self.model_path)
        self.tokenizer_sha256 = sha256_file(self.tokenizer_path)
        if self.model_sha256 != expected_model_sha256:
            raise ValueError(f"SHA-256 poids E5 inattendu: {self.model_sha256}")
        if self.tokenizer_sha256 != expected_tokenizer_sha256:
            raise ValueError(f"SHA-256 tokenizer inattendu: {self.tokenizer_sha256}")
        if not tokenizer_version:
            raise ValueError("La version du tokenizer est obligatoire")
        self.tokenizer_version = tokenizer_version

        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as error:
            raise RuntimeError("Installer l'extra cerveau-de-lectura[e5]") from error
        self._np = np
        self._tokenizer = Tokenizer.from_file(str(self.tokenizer_path))
        self._tokenizer.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self._session = ort.InferenceSession(
            str(self.model_path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {item.name for item in self._session.get_inputs()}
        if not {"input_ids", "attention_mask"}.issubset(self._inputs):
            raise ValueError(f"Entrées ONNX E5 inattendues: {sorted(self._inputs)}")
        self._output_name = self._session.get_outputs()[0].name

    def token_lengths(self, text: str, *, role: str) -> dict[str, int | bool]:
        """Counts role-prefixed tokens before and after the pinned 256-token truncation."""
        if role not in {"query", "passage"}:
            raise ValueError("role doit être query ou passage")
        prefixed = f"{role}: {text}"
        truncated_count = len(self._tokenizer.encode(prefixed).ids)
        try:
            self._tokenizer.no_truncation()
            full_count = len(self._tokenizer.encode(prefixed).ids)
        finally:
            self._tokenizer.enable_truncation(max_length=256)
        return {
            "tokens_before_truncation": full_count,
            "tokens_after_truncation": truncated_count,
            "truncated": full_count > truncated_count,
        }

    def embed(self, text: str, *, role: str) -> list[float]:
        if role not in {"query", "passage"}:
            raise ValueError("role doit être query ou passage")
        encoded = self._tokenizer.encode(f"{role}: {text}")
        np = self._np
        feed = {
            "input_ids": np.asarray([encoded.ids], dtype=np.int64),
            "attention_mask": np.asarray([encoded.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in self._inputs:
            feed["token_type_ids"] = np.asarray([encoded.type_ids], dtype=np.int64)
        raw = np.asarray(self._session.run([self._output_name], feed)[0], dtype=np.float32)
        if raw.ndim == 3:
            mask = feed["attention_mask"].astype(np.float32)[..., None]
            vector = (raw * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
        elif raw.ndim == 2:
            vector = raw
        else:
            raise ValueError(f"Sortie ONNX E5 inattendue: {raw.shape}")
        vector = vector.reshape(-1)
        if vector.size != 384 or not np.isfinite(vector).all():
            raise ValueError(f"Vecteur E5 invalide: dimension={vector.size}")
        norm = float(np.linalg.norm(vector))
        if norm <= 1e-12:
            raise ValueError("Vecteur E5 nul")
        return (vector / norm).tolist()
