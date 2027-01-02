import json
import logging
from datetime import date
from pathlib import Path
from typing import Any

from app.contexts.promotions.domain.models import InvalidPromotionError, Promotion

logger = logging.getLogger(__name__)


def _text(value: Any, max_chars: int, *, required: bool = True) -> str:
    if not isinstance(value, str):
        raise TypeError("expected a string")
    cleaned = " ".join(value.split())
    if required and not cleaned:
        raise ValueError("empty text")
    if len(cleaned) > max_chars:
        raise ValueError(f"text longer than {max_chars} characters")
    return cleaned


def _date(value: Any) -> date | None:
    return None if value is None else date.fromisoformat(_text(value, 10))


def _parse(item: Any) -> Promotion:
    if not isinstance(item, dict):
        raise TypeError("the promotion is not an object")
    keywords = item["keywords"]
    if not isinstance(keywords, list) or not all(isinstance(word, str) for word in keywords):
        raise TypeError("keywords must be a list of strings")
    discount = item.get("discount_percent")
    if discount is not None and (isinstance(discount, bool) or not isinstance(discount, int)):
        raise TypeError("discount_percent must be an integer")
    return Promotion(
        id=_text(item["id"], 40),
        pharmacy_name=_text(item["pharmacy_name"], 60),
        title=_text(item["title"], 80),
        description=_text(item.get("description", ""), 200, required=False),
        keywords=tuple(keywords),
        discount_percent=discount,
        valid_from=_date(item.get("valid_from")),
        valid_until=_date(item.get("valid_until")),
    )


def load_promotions(path: Path) -> list[Promotion]:
    """Lee el archivo. Las entradas inválidas se omiten con un aviso; nunca lanza."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("The promotions file %s could not be read", path)
        return []
    items = raw.get("promotions") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        logger.warning("The promotions file %s has no 'promotions' list", path)
        return []
    promotions: list[Promotion] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        try:
            promotion = _parse(item)
        except (InvalidPromotionError, KeyError, TypeError, ValueError) as exc:
            logger.warning("Skipping invalid promotion #%d: %s", index, exc)
            continue
        if promotion.id in seen:
            logger.warning("Skipping duplicated promotion id %s", promotion.id)
            continue
        seen.add(promotion.id)
        promotions.append(promotion)
    logger.info("Loaded %d demo promotions", len(promotions))
    return promotions


class JsonPromotionCatalog:
    def __init__(self, path: Path) -> None:
        self._promotions = load_promotions(path)

    async def list_all(self) -> list[Promotion]:
        return list(self._promotions)


class EmptyPromotionCatalog:
    """Con PROMOTIONS_ENABLED=false."""

    async def list_all(self) -> list[Promotion]:
        return []