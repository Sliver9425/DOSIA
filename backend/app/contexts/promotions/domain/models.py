import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from app.core.errors import DomainError


class InvalidPromotionError(DomainError):
    """La promoción del catálogo no es válida."""


def normalize(text: str) -> str:
    """Minúsculas, sin tildes ni signos: 'Losartán-POTÁSICO, 50 mg.' -> 'losartan potasico 50 mg'."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", without_marks).split())


@dataclass(frozen=True, slots=True)
class Promotion:
    id: str
    pharmacy_name: str
    title: str  # no debe nombrar medicamentos: el cruce se hace por `keywords`
    description: str
    keywords: tuple[str, ...]  # principios activos con los que se cruza (se normalizan)
    discount_percent: int | None = None
    valid_from: date | None = None
    valid_until: date | None = None

    def __post_init__(self) -> None:
        keywords = tuple(dict.fromkeys(k for k in map(normalize, self.keywords) if k))
        if not keywords:
            raise InvalidPromotionError("A promotion needs at least one keyword")
        if not (self.id and self.pharmacy_name and self.title):
            raise InvalidPromotionError("A promotion needs an id, a pharmacy and a title")
        if self.discount_percent is not None and not 1 <= self.discount_percent <= 90:
            raise InvalidPromotionError("The discount must be between 1 and 90")
        if self.valid_from and self.valid_until and self.valid_until < self.valid_from:
            raise InvalidPromotionError("valid_until cannot be before valid_from")
        object.__setattr__(self, "keywords", keywords)

    def is_valid_on(self, day: date) -> bool:
        return (self.valid_from is None or day >= self.valid_from) and (
            self.valid_until is None or day <= self.valid_until
        )

    def matches(self, medication_name: str) -> bool:
        """Coincidencia por palabras completas: 'losartan' no coincide con 'losartanol'."""
        padded = f" {normalize(medication_name)} "
        return any(f" {keyword} " in padded for keyword in self.keywords)


@dataclass(frozen=True, slots=True)
class ActiveMedication:
    name: str  # nombre del medicamento, para el cruce
    display_name: str  # cómo lo llama la persona (su alias), para mostrarlo


@dataclass(frozen=True, slots=True)
class PromotionMatch:
    promotion: Promotion
    medications: tuple[str, ...]  # nombres para mostrar de los medicamentos a los que aplica