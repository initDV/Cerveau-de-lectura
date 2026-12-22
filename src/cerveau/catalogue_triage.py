"""Règle explicable et conservative pour NON vs manque de catalogue.

Prototype de recherche uniquement : ne décide jamais OUI et ne remplace pas
le moteur Lectura ni sa validation humaine.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class CatalogueLabel(str, Enum):
    NON = "NON"
    BACKLOG_CATALOGUE = "BACKLOG_CATALOGUE"
    A_VERIFIER = "à vérifier"


class NegativeReason(str, Enum):
    """Signaux factuels de non-placement; temporaires/ambigus ne sont pas inclus."""

    SIMPLE_MENTION = "simple_mention"
    OUT_OF_CONTEXT = "out_of_context"
    WEAK_TRIGGER = "weak_trigger"
    NARRATIVE_EXCLUSION = "narrative_exclusion"
    QUOTED_ONLY = "quoted_only"
    NEGATED_TRIGGER = "negated_trigger"
    EMOTION_GATE = "emotion_gate"


class Coverage(str, Enum):
    CONFIRMED_PRESENT = "confirmed_present"
    CONFIRMED_ABSENT = "confirmed_absent"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class TriageEvidence:
    """Signals required from the decision engine and a versioned Atlas audit.

    ``topic_evidence`` is a stable code (not generated prose), such as
    ``expository_trigger``. ``coverage`` must come from a deterministic Atlas
    coverage check or reviewed catalogue audit; E5 similarity is not coverage.
    """

    negative_reason: NegativeReason | None = None
    topic_evidence: str | None = None
    coverage: Coverage = Coverage.UNKNOWN
    matching_atlas_ids: tuple[str, ...] = ()
    atlas_sha256: str | None = None


@dataclass(frozen=True)
class TriageResult:
    label: CatalogueLabel
    rule_id: str
    reason_fr: str
    evidence_codes: tuple[str, ...]


_NEGATIVE_REASONS = {
    NegativeReason.SIMPLE_MENTION: "Le déclencheur est une simple mention, sans explication pertinente.",
    NegativeReason.OUT_OF_CONTEXT: "Le moteur établit que le passage est hors contexte de placement.",
    NegativeReason.WEAK_TRIGGER: "Le déclencheur observé est trop faible pour justifier un placement.",
    NegativeReason.NARRATIVE_EXCLUSION: "Le moteur a exclu ce passage comme narration.",
    NegativeReason.QUOTED_ONLY: "Le déclencheur apparaît uniquement dans une citation.",
    NegativeReason.NEGATED_TRIGGER: "Le déclencheur est nié dans le contexte local.",
    NegativeReason.EMOTION_GATE: "Le passage est exclu par le gate de contexte émotionnel.",
}


def backlog_proof_is_current(evidence: TriageEvidence, current_atlas_sha256: str | None) -> bool:
    """A confirmed absence is usable only for the exact Atlas content revision."""
    return bool(
        evidence.coverage is Coverage.CONFIRMED_ABSENT
        and evidence.atlas_sha256
        and current_atlas_sha256
        and evidence.atlas_sha256 == current_atlas_sha256
    )


def classify_catalogue_status(
    evidence: TriageEvidence, *, current_atlas_sha256: str | None = None
) -> TriageResult:
    """Emit NON/BACKLOG only with direct, auditable evidence; otherwise abstain.

    Similarity scores, E5 top-k rank and low confidence are deliberately not
    accepted as inputs: they retrieve proposals, but prove neither a refusal
    reason nor absence from the catalogue.
    """
    if evidence.negative_reason is not None:
        return TriageResult(
            label=CatalogueLabel.NON,
            rule_id=f"non:{evidence.negative_reason.value}",
            reason_fr=_NEGATIVE_REASONS[evidence.negative_reason],
            evidence_codes=(evidence.negative_reason.value,),
        )

    topic_code = (evidence.topic_evidence or "").strip()
    has_topic = bool(topic_code and topic_code != "none")
    if evidence.coverage is Coverage.CONFIRMED_ABSENT and not backlog_proof_is_current(
        evidence, current_atlas_sha256
    ):
        return TriageResult(
            label=CatalogueLabel.A_VERIFIER,
            rule_id="abstain:stale-atlas-coverage",
            reason_fr="La preuve d'absence Atlas est absente, périmée ou liée à une autre version.",
            evidence_codes=("atlas_coverage_stale_or_unversioned",),
        )
    if has_topic and evidence.coverage is Coverage.CONFIRMED_ABSENT and not evidence.matching_atlas_ids:
        return TriageResult(
            label=CatalogueLabel.BACKLOG_CATALOGUE,
            rule_id="backlog:topic-in-scope-atlas-gap-confirmed",
            reason_fr="Un signal thématique pertinent existe et l'absence de fiche Atlas a été confirmée.",
            evidence_codes=(evidence.topic_evidence.strip(), "atlas_coverage_confirmed_absent"),
        )

    if evidence.coverage is Coverage.CONFIRMED_PRESENT and evidence.matching_atlas_ids:
        reason = "Des fiches Atlas candidates existent; leur pertinence de placement doit être décidée séparément."
        codes = ("atlas_coverage_confirmed_present",)
    elif evidence.coverage is Coverage.CONFIRMED_ABSENT and evidence.matching_atlas_ids:
        reason = "Les signaux de couverture sont contradictoires; revue requise."
        codes = ("coverage_conflict",)
    else:
        reason = "La preuve ne permet pas de distinguer un refus d'un manque de catalogue."
        codes = ("insufficient_or_unverified_evidence",)
    return TriageResult(
        label=CatalogueLabel.A_VERIFIER,
        rule_id="abstain:insufficient-evidence",
        reason_fr=reason,
        evidence_codes=codes,
    )
