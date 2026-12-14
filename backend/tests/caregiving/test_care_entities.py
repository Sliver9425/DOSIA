from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.contexts.caregiving.domain.codes import (
    ALPHABET,
    CODE_LENGTH,
    format_code,
    generate_code,
    hash_code,
    normalize_code,
)
from app.contexts.caregiving.domain.entities import INVITATION_TTL, CareInvitation, CareLink
from app.contexts.caregiving.domain.exceptions import (
    InvalidCareDataError,
    InvalidInvitationError,
)
from app.contexts.caregiving.domain.value_objects import (
    MAX_NAME_LENGTH,
    CaregiverId,
    DisplayName,
    PatientId,
)

T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
PATIENT = PatientId(uuid4())


def test_codes_are_unambiguous_and_normalized() -> None:
    code = generate_code()
    assert len(code) == CODE_LENGTH
    assert set(code) <= set(ALPHABET)
    assert generate_code() != generate_code()
    assert format_code("ABCDEFGHJK") == "ABCDE-FGHJK"
    assert normalize_code(" abcde-fghjk ") == "ABCDEFGHJK"
    assert hash_code("abcde-fghjk") == hash_code("ABCDEFGHJK")


def test_invitation_is_single_use_and_expires() -> None:
    invitation, code = CareInvitation.create(
        patient_id=PATIENT, patient_name=DisplayName("Abuela Rosa"), now=T0
    )
    assert invitation.code_hash == hash_code(code)
    assert invitation.is_usable(T0)
    assert invitation.is_usable(T0 + INVITATION_TTL - timedelta(seconds=1))
    assert not invitation.is_usable(T0 + INVITATION_TTL)

    invitation.accept(T0 + timedelta(hours=1))
    assert not invitation.is_usable(T0 + timedelta(hours=2))
    with pytest.raises(InvalidInvitationError):
        invitation.accept(T0 + timedelta(hours=2))

    expired, _ = CareInvitation.create(
        patient_id=PATIENT, patient_name=DisplayName("Abuela"), now=T0
    )
    with pytest.raises(InvalidInvitationError):
        expired.accept(T0 + INVITATION_TTL)


def test_names_are_validated_and_links_can_be_revoked_once() -> None:
    assert DisplayName("  Abuela   Rosa ").value == "Abuela Rosa"
    for bad in ("", "   ", "x" * (MAX_NAME_LENGTH + 1)):
        with pytest.raises(InvalidCareDataError):
            DisplayName(bad)

    link = CareLink.create(
        patient_id=PATIENT,
        caregiver_id=CaregiverId(uuid4()),
        patient_name=DisplayName("Abuela"),
        caregiver_name=DisplayName("María"),
        now=T0,
    )
    assert link.is_active
    link.revoke(T0 + timedelta(hours=1))
    link.revoke(T0 + timedelta(hours=5))  # idempotente: conserva la primera fecha
    assert not link.is_active
    assert link.revoked_at == T0 + timedelta(hours=1)