"""Export reproducible E5 tokenizer reference records from a pinned tokenizer.json."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

EXPECTED_TOKENIZER_SHA256 = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
MAX_LENGTH = 256


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_phrases(path: Path) -> list[dict[str, str]]:
    records = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Phrase JSONL invalide, ligne {line_number}: {error}") from error
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("text"), str):
            raise TypeError(f"Chaque ligne doit contenir des chaînes id et text (ligne {line_number})")
        records.append({"id": item["id"], "text": item["text"]})
    if not records:
        raise ValueError("Le fichier ne contient aucune phrase")
    if len({row["id"] for row in records}) != len(records):
        raise ValueError("Les identifiants de phrase doivent être uniques")
    return records


def _tokenizer_header(tokenizer_json: dict[str, Any], tokenizer: Any, sha: str) -> dict[str, Any]:
    specials = []
    for token in tokenizer_json.get("added_tokens", []):
        if token.get("special"):
            specials.append({
                "id": token.get("id"),
                "content": token.get("content"),
                "single_word": token.get("single_word"),
                "lstrip": token.get("lstrip"),
                "rstrip": token.get("rstrip"),
                "normalized": token.get("normalized"),
                "special": True,
            })
    # Include special tokens used by the post-processor even if not flagged in added_tokens.
    effective = json.loads(tokenizer.to_str())
    config = {
        "normalizer": effective.get("normalizer"),
        "pre_tokenizer": effective.get("pre_tokenizer"),
        "post_processor": effective.get("post_processor"),
    }
    ids = {}
    for item in specials:
        ids[item["content"]] = item["id"]
    for name, value in (tokenizer_json.get("model") or {}).get("vocab", {}).items():
        # Deliberately avoid walking the full vocabulary; special token ids come from the file config.
        if name in ids:
            ids[name] = value
    return {
        "record_type": "header",
        "format": "cerveau-token-reference-v1",
        "tokenizer_sha256": sha,
        "max_length": MAX_LENGTH,
        "truncation": {"direction": "Right", "strategy": "LongestFirst", "stride": 0},
        "add_special_tokens": True,
        "tokenizer_configuration": config,
        "special_tokens": specials,
        "special_token_ids": ids,
    }


def export_reference(tokenizer_path: Path, phrases_path: Path, output_path: Path) -> dict[str, Any]:
    tokenizer_path = tokenizer_path.expanduser().resolve()
    phrases_path = phrases_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()
    actual_sha = _sha256(tokenizer_path)
    if actual_sha != EXPECTED_TOKENIZER_SHA256:
        raise ValueError(
            f"SHA-256 tokenizer incorrect: {actual_sha}; attendu {EXPECTED_TOKENIZER_SHA256}. Aucun fichier écrit."
        )
    phrases = _load_phrases(phrases_path)
    try:
        from tokenizers import Tokenizer
    except ImportError as error:
        raise RuntimeError("Installer cerveau-de-lectura[e5] pour utiliser tokenizers") from error

    raw_config = json.loads(tokenizer_path.read_text(encoding="utf-8"))
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    full_tokenizer = Tokenizer.from_str(tokenizer.to_str())
    full_tokenizer.no_truncation()
    tokenizer.enable_truncation(max_length=MAX_LENGTH, stride=0, strategy="longest_first", direction="right")
    header = _tokenizer_header(raw_config, tokenizer, actual_sha)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{output_path.name}.", dir=output_path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
            for phrase in phrases:
                for prefix in ("query: ", "passage: "):
                    input_text = prefix + phrase["text"]
                    full = full_tokenizer.encode(input_text, add_special_tokens=True)
                    encoded = tokenizer.encode(input_text, add_special_tokens=True)
                    stream.write(json.dumps({
                        "record_type": "encoding",
                        "id": phrase["id"],
                        "text": phrase["text"],
                        "prefix": prefix,
                        "ids": encoded.ids,
                        "tokens": encoded.tokens,
                        "attention_mask": encoded.attention_mask,
                        "token_count_before_truncation": len(full.ids),
                        "truncated_at_256": len(full.ids) > MAX_LENGTH,
                    }, ensure_ascii=False, separators=(",", ":")) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {"tokenizer_sha256": actual_sha, "phrases": len(phrases), "encodings": len(phrases) * 2, "output": str(output_path)}
