from fastapi import HTTPException, status

from app.contexts.prescription.application.register_dose import RegisterDoseUseCase


def get_register_dose_use_case() -> RegisterDoseUseCase:
    # Se conecta a los repositorios SQLAlchemy en DOS-18; los tests lo sobrescriben
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Persistence not wired yet"
    )