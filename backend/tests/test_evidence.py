from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core.evidence import DataOrigin, EvidenceClass, Provenance

NOW = datetime.now(UTC) - timedelta(days=1)


def real(**kw):
    base = dict(
        dataset_id="x",
        evidence_class=EvidenceClass.CONTEXT,
        origin=DataOrigin.REAL_OBSERVATION,
        source="provider",
        retrieved_at=NOW,
        licence="licence",
    )
    return Provenance(**{**base, **kw})


def test_real_observation_requires_source_date_licence():
    with pytest.raises(ValidationError, match="source"):
        Provenance(
            dataset_id="x",
            evidence_class=EvidenceClass.CONTEXT,
            origin=DataOrigin.REAL_OBSERVATION,
        )


def test_retrieved_at_must_be_timezone_aware_and_not_future():
    with pytest.raises(ValidationError, match="timezone-aware"):
        real(retrieved_at=datetime(2026, 1, 1))
    with pytest.raises(ValidationError, match="future"):
        real(retrieved_at=datetime.now(UTC) + timedelta(days=1))


def test_synthetic_can_never_be_observed_flood():
    with pytest.raises(ValidationError, match="synthetic"):
        Provenance(
            dataset_id="x",
            evidence_class=EvidenceClass.OBSERVED_FLOOD,
            origin=DataOrigin.SYNTHETIC,
        )


def test_susceptibility_and_simulation_are_never_raw_observations():
    for cls in (EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY, EvidenceClass.SIMULATED_DISRUPTION):
        with pytest.raises(ValidationError, match="derived"):
            real(evidence_class=cls)


def test_derived_requires_method_and_inputs():
    with pytest.raises(ValidationError, match="method"):
        Provenance(
            dataset_id="x",
            evidence_class=EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY,
            origin=DataOrigin.DERIVED,
        )


def test_derived_susceptibility_is_valid_but_not_presentable_as_observed():
    p = Provenance(
        dataset_id="susc",
        evidence_class=EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY,
        origin=DataOrigin.DERIVED,
        method="documented method",
        inputs=("dem",),
    )
    assert not p.presentable_as_observed
    assert "not observed" in p.display_label


def test_real_observed_flood_is_presentable_as_observed():
    assert real(evidence_class=EvidenceClass.OBSERVED_FLOOD).presentable_as_observed


def test_synthetic_label_is_explicit():
    p = Provenance(
        dataset_id="fx",
        evidence_class=EvidenceClass.SIMULATED_DISRUPTION,
        origin=DataOrigin.SYNTHETIC,
    )
    assert p.display_label.startswith("SYNTHETIC")
    assert not p.presentable_as_observed
