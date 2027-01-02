from typing import Protocol
from uuid import UUID

from app.contexts.promotions.domain.models import ActiveMedication, Promotion


class PromotionCatalogPort(Protocol):
    """Sin parámetros de paciente a propósito: el catálogo nunca recibe datos de salud."""

    async def list_all(self) -> list[Promotion]: ...


class ActiveMedicationsPort(Protocol):
    """Pregunta al contexto de recetas (adaptador en app/integrations)."""

    async def list_active(self, patient_id: UUID) -> list[ActiveMedication]: ...