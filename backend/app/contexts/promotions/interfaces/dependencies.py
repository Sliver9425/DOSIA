from functools import lru_cache
from pathlib import Path

from app.contexts.promotions.application.find_promotions import FindPromotionsUseCase
from app.contexts.promotions.domain.ports import PromotionCatalogPort
from app.contexts.promotions.infrastructure.json_catalog import (
    EmptyPromotionCatalog,
    JsonPromotionCatalog,
)
from app.core.config import get_settings
from app.core.deps import ClockDep, SessionDep
from app.integrations.promotions import build_active_medications


@lru_cache
def get_promotion_catalog() -> PromotionCatalogPort:
    settings = get_settings()
    if not settings.promotions_enabled:
        return EmptyPromotionCatalog()
    return JsonPromotionCatalog(Path(settings.promotions_file))


def get_find_promotions_use_case(session: SessionDep, clock: ClockDep) -> FindPromotionsUseCase:
    return FindPromotionsUseCase(
        get_promotion_catalog(),
        build_active_medications(session, clock),
        clock,
        max_results=get_settings().promotions_max_results,
    )