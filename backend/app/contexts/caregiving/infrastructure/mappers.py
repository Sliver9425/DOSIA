from app.contexts.caregiving.domain.entities import CareInvitation, CareLink
from app.contexts.caregiving.domain.value_objects import CaregiverId, DisplayName, PatientId
from app.contexts.caregiving.infrastructure.models import CareInvitationRow, CareLinkRow


def invitation_to_row(invitation: CareInvitation) -> CareInvitationRow:
    return CareInvitationRow(
        id=invitation.id,
        patient_id=invitation.patient_id,
        patient_name=invitation.patient_name.value,
        code_hash=invitation.code_hash,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
    )


def invitation_to_domain(row: CareInvitationRow) -> CareInvitation:
    return CareInvitation(
        id=row.id,
        patient_id=PatientId(row.patient_id),
        patient_name=DisplayName(row.patient_name),
        code_hash=row.code_hash,
        created_at=row.created_at,
        expires_at=row.expires_at,
        accepted_at=row.accepted_at,
    )


def link_to_row(link: CareLink) -> CareLinkRow:
    return CareLinkRow(
        id=link.id,
        patient_id=link.patient_id,
        caregiver_id=link.caregiver_id,
        patient_name=link.patient_name.value,
        caregiver_name=link.caregiver_name.value,
        created_at=link.created_at,
        revoked_at=link.revoked_at,
    )


def link_to_domain(row: CareLinkRow) -> CareLink:
    return CareLink(
        id=row.id,
        patient_id=PatientId(row.patient_id),
        caregiver_id=CaregiverId(row.caregiver_id),
        patient_name=DisplayName(row.patient_name),
        caregiver_name=DisplayName(row.caregiver_name),
        created_at=row.created_at,
        revoked_at=row.revoked_at,
    )