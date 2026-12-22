"""Vérifications structurelles du contrat v1 sans dépendance externe."""

from __future__ import annotations

from typing import Any

MODES = {"auto", "technique", "recit"}
REASONS = {
    "simple_mention",
    "recently_shown",
    "too_close",
    "out_of_context",
    "weak_trigger",
    "ambiguity",
    "user_blocked",
    "force_conflict",
    "quota_reached",
}


def validate_case(case: dict[str, Any]) -> None:
    """Lève ValueError sur les incohérences structurantes les plus importantes."""
    if case.get("schema_version") != "1.0":
        raise ValueError("schema_version doit être 1.0")
    data = case.get("input")
    result = case.get("output")
    if not isinstance(data, dict) or not isinstance(result, dict):
        raise TypeError("input et output doivent être des objets")
    if not isinstance(data.get("text"), str) or data.get("context_mode") not in MODES:
        raise ValueError("texte ou mode de contexte invalide")
    for key in ("candidates", "manual_decisions"):
        if not isinstance(data.get(key), list):
            raise TypeError(f"input.{key} doit être une liste")
    for key in ("placements", "abstentions", "conflicts"):
        if not isinstance(result.get(key), list):
            raise TypeError(f"output.{key} doit être une liste")
    for abstention in result["abstentions"]:
        if (
            abstention.get("reason_code") not in REASONS
            or not abstention.get("reason_text", "").strip()
        ):
            raise ValueError("toute abstention doit avoir un code et une raison lisible")
    for placement in result["placements"]:
        if placement.get("start", -1) > placement.get("end", -1):
            raise ValueError("start doit être inférieur ou égal à end")
        if not 0 <= placement.get("score", -1) <= 1:
            raise ValueError("score doit être dans [0, 1]")
    if not result.get("model_version") or not result.get("signature"):
        raise ValueError("version du modèle et signature requises")
