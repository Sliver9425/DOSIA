from datetime import UTC, date, datetime
from uuid import uuid4

from app.contexts.promotions.application.find_promotions import FindPromotionsUseCase
from app.contexts.promotions.domain.models import ActiveMedication, Promotion
from tests.prescription.in_memory import FixedClock
from tests.promotions.fakes import FakeCatalog, FakeMedications, promo

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
PATIENT = uuid4()


def make(
    promotions: list[Promotion], medications: list[ActiveMedication], **kwargs: int
) -> FindPromotionsUseCase:
    return FindPromotionsUseCase(
        FakeCatalog(promotions), FakeMedications(medications), FixedClock(NOW), **kwargs
    )


async def test_a_promotion_appears_once_with_all_the_medications_it_applies_to() -> None:
    medications = [
        ActiveMedication("Losartán 50 mg", "La de la presión"),
        ActiveMedication("Metformina 850 mg", "Metformina 850 mg"),
    ]
    both = promo(id="both", keywords=("losartan", "metformina"), discount_percent=15)
    only_losartan = promo(id="l", keywords=("losartan",), discount_percent=20)
    unrelated = promo(id="u", keywords=("atorvastatina",), discount_percent=50)

    result = await make([both, only_losartan, unrelated], medications).execute(PATIENT)

    assert [(m.promotion.id, m.medications) for m in result] == [
        ("l", ("La de la presión",)),
        ("both", ("La de la presión", "Metformina 850 mg")),  # una sola vez, con ambos
    ]


async def test_expired_and_future_promotions_are_excluded_and_results_are_ranked_and_limited() -> None:
    medications = [ActiveMedication("Losartán 50 mg", "Losartán 50 mg")]
    promotions = [
        promo(id="expired", discount_percent=90, valid_until=date(2026, 12, 31)),
        promo(id="future", discount_percent=80, valid_from=date(2027, 1, 2)),
        promo(id="none", pharmacy_name="Zeta Demo"),
        promo(id="ten", discount_percent=10, valid_until=date(2027, 6, 1)),
        promo(id="ten-later", discount_percent=10, valid_until=date(2027, 12, 1)),
        promo(id="five", discount_percent=5),
    ]

    result = await make(promotions, medications, max_results=3).execute(PATIENT)

    # mayor descuento primero; a igualdad, vence antes; vencida y futura fuera; máximo 3
    assert [m.promotion.id for m in result] == ["ten", "ten-later", "five"]


async def test_no_active_medications_or_no_match_means_no_promotions() -> None:
    catalog = [promo(keywords=("losartan",))]
    assert await make(catalog, []).execute(PATIENT) == []
    other = [ActiveMedication("Omeprazol 20 mg", "Omeprazol 20 mg")]
    assert await make(catalog, other).execute(PATIENT) == []