from cerveau.catalogue_triage import (
    CatalogueLabel,
    Coverage,
    NegativeReason,
    TriageEvidence,
    classify_catalogue_status,
)


def test_explicit_negative_reason_yields_non():
    result = classify_catalogue_status(
        TriageEvidence(negative_reason=NegativeReason.SIMPLE_MENTION)
    )
    assert result.label is CatalogueLabel.NON
    assert result.rule_id == "non:simple_mention"
    assert result.evidence_codes == ("simple_mention",)


def test_explicit_weak_trigger_is_negative_evidence():
    result = classify_catalogue_status(
        TriageEvidence(negative_reason=NegativeReason.WEAK_TRIGGER)
    )
    assert result.label is CatalogueLabel.NON
    assert result.rule_id == "non:weak_trigger"


def test_topic_plus_confirmed_atlas_gap_yields_backlog():
    result = classify_catalogue_status(
        TriageEvidence(topic_evidence="expository_trigger", coverage=Coverage.CONFIRMED_ABSENT)
    )
    assert result.label is CatalogueLabel.BACKLOG_CATALOGUE
    assert "atlas_coverage_confirmed_absent" in result.evidence_codes


def test_similarity_or_unknown_coverage_cannot_prove_backlog():
    # No similarity score is accepted by the API; unknown coverage abstains.
    result = classify_catalogue_status(TriageEvidence(topic_evidence="expository_trigger"))
    assert result.label is CatalogueLabel.A_VERIFIER


def test_confirmed_gap_without_topic_abstains():
    result = classify_catalogue_status(TriageEvidence(coverage=Coverage.CONFIRMED_ABSENT))
    assert result.label is CatalogueLabel.A_VERIFIER


def test_explicit_none_topic_code_does_not_prove_backlog():
    result = classify_catalogue_status(
        TriageEvidence(topic_evidence="none", coverage=Coverage.CONFIRMED_ABSENT)
    )
    assert result.label is CatalogueLabel.A_VERIFIER


def test_confirmed_atlas_match_abstains_for_placement_decision():
    result = classify_catalogue_status(
        TriageEvidence(
            topic_evidence="expository_trigger",
            coverage=Coverage.CONFIRMED_PRESENT,
            matching_atlas_ids=("fiche-123",),
        )
    )
    assert result.label is CatalogueLabel.A_VERIFIER


def test_conflicting_coverage_abstains():
    result = classify_catalogue_status(
        TriageEvidence(
            topic_evidence="expository_trigger",
            coverage=Coverage.CONFIRMED_ABSENT,
            matching_atlas_ids=("fiche-123",),
        )
    )
    assert result.label is CatalogueLabel.A_VERIFIER
