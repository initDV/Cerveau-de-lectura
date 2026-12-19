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


def _vocabulary(model: dict[str, Any]) -> dict[str, int]:
    """Normalize BPE/WordPiece maps and Unigram [piece, score] arrays to piece -> ID."""
    vocab = model.get("vocab", {})
    if isinstance(vocab, dict):
        return {str(piece): int(token_id) for piece, token_id in vocab.items()}
    if isinstance(vocab, list):
        return {
            str(pair[0]): index
            for index, pair in enumerate(vocab)
            if isinstance(pair, (list, tuple)) and pair and isinstance(pair[0], str)
        }
    raise ValueError("model.vocab doit être un objet BPE/WordPiece ou une liste Unigram")


def _tokenizer_header(tokenizer_json: dict[str, Any], tokenizer: Any, sha: str) -> dict[str, Any]:
    model = tokenizer_json.get("model") or {}
    vocab = _vocabulary(model)
    specials: list[dict[str, Any]] = []
    special_ids: dict[str, int] = {}

    def register(content: Any, token_id: Any, source: str, **metadata: Any) -> None:
        if not isinstance(content, str):
            return
        if token_id is None:
            token_id = vocab.get(content)
        if isinstance(token_id, int):
            special_ids[content] = token_id
        existing = next((entry for entry in specials if entry["content"] == content), None)
        if existing is None:
            specials.append({"content": content, "id": token_id, "special": True, "source": source, **metadata})

    for token in tokenizer_json.get("added_tokens", []):
        if isinstance(token, dict) and token.get("special"):
            register(
                token.get("content"), token.get("id"), "added_tokens",
                single_word=token.get("single_word"), lstrip=token.get("lstrip"),
                rstrip=token.get("rstrip"), normalized=token.get("normalized"),
            )

    unknown_token = model.get("unk_token")
    unknown_id = model.get("unk_id")
    if isinstance(unknown_id, str):
        unknown_id = vocab.get(unknown_id)
    elif unknown_id is None and isinstance(unknown_token, str):
        unknown_id = vocab.get(unknown_token)
    if isinstance(unknown_id, int) and not isinstance(unknown_token, str):
        unknown_token = next((piece for piece, token_id in vocab.items() if token_id == unknown_id), None)
    if isinstance(unknown_token, str):
        register(unknown_token, unknown_id, "model.unk_token")

    # Record post-processor special tokens in the configured sequence as well.
    processor = tokenizer_json.get("post_processor") or {}
    processor_specials = processor.get("special_tokens", {}) if isinstance(processor, dict) else {}
    if isinstance(processor_specials, dict):
        for content, info in processor_specials.items():
            token_id = None
            if isinstance(info, dict):
                ids = info.get("ids")
                token_id = ids[0] if isinstance(ids, list) and ids else info.get("id")
            register(content, token_id, "post_processor")
    if isinstance(processor, dict):
        for name in ("cls", "sep"):
            pair = processor.get(name)
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                register(pair[0], pair[1], f"post_processor.{name}")

    effective = json.loads(tokenizer.to_str())
    config = {
        "normalizer": effective.get("normalizer"),
        "pre_tokenizer": effective.get("pre_tokenizer"),
        "post_processor": effective.get("post_processor"),
    }
    vocab_size = len(vocab)
    return {
        "record_type": "header",
        "format": "cerveau-token-reference-v1",
        "tokenizer_sha256": sha,
        "model_type": model.get("type"),
        "vocabulary_size": vocab_size,
        "unk_token": unknown_token,
        "unk_id": unknown_id if isinstance(unknown_id, int) else None,
        "max_length": MAX_LENGTH,
        "truncation": {"direction": "Right", "strategy": "LongestFirst", "stride": 0},
        "add_special_tokens": True,
        "tokenizer_configuration": config,
        "special_tokens": specials,
        "special_token_ids": special_ids,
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
