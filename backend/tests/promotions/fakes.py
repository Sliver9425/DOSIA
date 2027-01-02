from typing import Any
from uuid import UUID

from app.contexts.promotions.domain.models import ActiveMedication, Promotion


def promo(**overrides: Any) -> Promotion:
    params: dict[str, Any] = {
        "id": "demo-1",
        "pharmacy_name": "Farmacia Demo",
        "title": "Descuento al surtir tu receta",
        "description": "Texto de ejemplo",
        "keywords": ("losartan",),
    }
    return Promotion(**(params | overrides))


class FakeCatalog:
    def __init__(self, promotions: list[Promotion]) -> None:
        self.promotions = promotions

    async def list_all(self) -> list[Promotion]:
        return list(self.promotions)


class FakeMedications:
    def __init__(self, medications: list[ActiveMedication]) -> None:
        self.medications = medications

    async def list_active(self, patient_id: UUID) -> list[ActiveMedication]:
        return list(self.medications)