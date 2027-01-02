from datetime import date
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.contexts.promotions.application.find_promotions import FindPromotionsUseCase
from app.contexts.promotions.domain.models import PromotionMatch
from app.contexts.promotions.interfaces.dependencies import get_find_promotions_use_case
from app.integrations.access import PathPatient

router = APIRouter(prefix="/patients", tags=["promotions"])

DISCLOSURE = (
    "Publicidad de demostración con datos ficticios. "
    "Dosia no comparte tus datos ni tus medicamentos con las farmacias."
)

UseCaseDep = Annotated[FindPromotionsUseCase, Depends(get_find_promotions_use_case)]


class PromotionResponse(BaseModel):
    id: str
    pharmacy_name: str
    title: str
    description: str
    discount_percent: int | None
    valid_until: date | None
    matched_medications: list[str] = Field(
        description="Tus medicamentos (con el nombre que tú les pusiste) a los que aplica"
    )
    is_advertisement: Literal[True] = True
    is_demo: Literal[True] = True
    disclosure: str = DISCLOSURE

    @classmethod
    def from_domain(cls, match: PromotionMatch) -> Self:
        promotion = match.promotion
        return cls(
            id=promotion.id,
            pharmacy_name=promotion.pharmacy_name,
            title=promotion.title,
            description=promotion.description,
            discount_percent=promotion.discount_percent,
            valid_until=promotion.valid_until,
            matched_medications=list(match.medications),
        )


@router.get(
    "/{patient_id}/promotions",
    response_model=list[PromotionResponse],
    summary="Promociones de demostración que aplican a las recetas vigentes del paciente",
    description=(
        "**Solo demostración, con datos ficticios.** El cruce con las recetas se calcula en nuestro "
        "servidor: las farmacias no reciben ningún dato del paciente. Devuelve una lista vacía si "
        "las promociones están desactivadas (`PROMOTIONS_ENABLED=false`, valor por defecto) o si "
        "nada aplica. La app debe mostrarlas siempre como publicidad (`is_advertisement`, "
        "`disclosure`). Máximo 5, primero las de mayor descuento."
    ),
)
async def list_promotions(patient_id: PathPatient, use_case: UseCaseDep) -> list[PromotionResponse]:
    return [PromotionResponse.from_domain(match) for match in await use_case.execute(patient_id)]