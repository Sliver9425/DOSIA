from app.contexts.prescription_reader.application.read_prescription import (
    ReadPrescriptionPhotoUseCase,
)
from app.core.deps import SessionDep
from app.integrations.prescription_reader import build_reader_use_case


def get_reader_use_case(session: SessionDep) -> ReadPrescriptionPhotoUseCase:
    return build_reader_use_case(session)