from datetime import UTC, date
from uuid import UUID

from app.contexts.promotions.domain.models import PromotionMatch
from app.contexts.promotions.domain.ports import ActiveMedicationsPort, PromotionCatalogPort
from app.core.clock import Clock


def _rank(match: PromotionMatch) -> tuple[int, date, str, str]:
    promotion = match.promotion
    return (
        -(promotion.discount_percent or 0),  # mayor descuento primero
        promotion.valid_until or date.max,  # a igualdad, la que vence antes
        promotion.pharmacy_name,
        promotion.id,
    )


class FindPromotionsUseCase:
    """Cruza en el servidor las recetas vigentes del paciente con el catálogo. Nada sale al catálogo."""

    def __init__(
        self,
        catalog: PromotionCatalogPort,
        medications: ActiveMedicationsPort,
        clock: Clock,
        *,
        max_results: int = 5,
    ) -> None:
        self._catalog = catalog
        self._medications = medications
        self._clock = clock
        self._max_results = max_results

    async def execute(self, patient_id: UUID) -> list[PromotionMatch]:
        active = await self._medications.list_active(patient_id)
        if not active:
            return []
        today = self._clock.now().astimezone(UTC).date()
        matches: list[PromotionMatch] = []
        for promotion in await self._catalog.list_all():
            if not promotion.is_valid_on(today):
                continue
            names = tuple(m.display_name for m in active if promotion.matches(m.name))
            if names:  # una promoción que aplica a varios medicamentos sale una sola vez
                matches.append(PromotionMatch(promotion, names))
        matches.sort(key=_rank)
        return matches[: self._max_results]