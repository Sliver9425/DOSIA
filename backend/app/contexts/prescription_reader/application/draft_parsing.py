import json
import re
from datetime import time
from typing import Any

from app.contexts.prescription_reader.domain.exceptions import UnreadablePhotoError
from app.contexts.prescription_reader.domain.models import Confidence, DraftMedication

MAX_MEDICATIONS = 12
MAX_NAME_CHARS = 80
MAX_STRENGTH_CHARS = 30
ALL_DAYS = (0, 1, 2, 3, 4, 5, 6)
# Horas propuestas cuando solo se lee "N veces al día" (la persona las ajusta)
DEFAULT_TIMES = {
    1: (8,),
    2: (8, 20),
    3: (8, 14, 20),
    4: (8, 12, 16, 20),
    5: (8, 11, 14, 17, 20),
    6: (2, 6, 10, 14, 18, 22),
}

_TIME = re.compile(r"^(\d{1,2}):(\d{2})$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")
_RANK = {Confidence.LOW: 0, Confidence.MEDIUM: 1, Confidence.HIGH: 2}


def _text(value: Any, max_chars: int, *, truncate: bool = False) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(_CONTROL.sub(" ", value).split())
    if not cleaned:
        return None
    if len(cleaned) > max_chars:
        return cleaned[:max_chars].rstrip() if truncate else None
    return cleaned


def _int(value: Any, low: int, high: int) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not isinstance(value, int):
        return None
    return value if low <= value <= high else None


def _confidence(value: Any) -> Confidence:
    try:
        return Confidence(value)
    except ValueError:
        return Confidence.LOW


def _parse_times(raw: Any) -> tuple[tuple[time, ...], bool]:
    """Devuelve las horas válidas y si se descartó alguna ilegible."""
    if not isinstance(raw, list):
        return (), False
    found: set[time] = set()
    dropped = False
    for item in raw:
        match = _TIME.match(item.strip()) if isinstance(item, str) else None
        if match is None or int(match[1]) > 23 or int(match[2]) > 59:
            dropped = True
            continue
        found.add(time(int(match[1]), int(match[2])))
    return tuple(sorted(found))[:12], dropped


def _parse_days(raw: Any, notes: list[str]) -> tuple[int, ...]:
    if raw is None:
        return ALL_DAYS
    if isinstance(raw, list) and raw and all(_int(day, 0, 6) is not None for day in raw):
        return tuple(sorted({int(day) for day in raw}))
    notes.append("Los días de la semana no estaban claros: se proponen todos. Revísalos.")
    return ALL_DAYS


def _parse_medication(item: Any, kind: str) -> DraftMedication | None:
    if not isinstance(item, dict):
        return None
    name = _text(item.get("name"), MAX_NAME_CHARS, truncate=True)
    if name is None:
        return None
    strength = _text(item.get("strength"), MAX_STRENGTH_CHARS)
    confidence = _confidence(item.get("confidence"))
    if kind == "box":
        return DraftMedication(name, strength, None, (), ALL_DAYS, None, confidence, ())

    notes: list[str] = []
    pills = _int(item.get("pills_per_dose"), 1, 10)
    if pills is None:
        pills = 1
        notes.append("No se leyó bien la cantidad por toma: se propone 1 pastilla. Revísala.")
    times, dropped = _parse_times(item.get("times"))
    if dropped:
        notes.append("Algunas horas no se pudieron leer. Revisa los horarios.")
    if not times:
        per_day = _int(item.get("times_per_day"), 1, 6)
        if per_day is not None:
            times = tuple(time(hour) for hour in DEFAULT_TIMES[per_day])
            notes.append("Las horas son una propuesta según las veces al día. Ajústalas a tu rutina.")
        else:
            notes.append("No se leyeron los horarios. Añádelos a mano.")
    days = _parse_days(item.get("days_of_week"), notes)
    if notes:  # un dato supuesto nunca puede figurar como "confianza alta"
        confidence = min(confidence, Confidence.MEDIUM, key=_RANK.__getitem__)
    return DraftMedication(
        name=name,
        strength=strength,
        pills=pills,
        times=times,
        days=days,
        duration_days=_int(item.get("duration_days"), 1, 365),
        confidence=confidence,
        notes=tuple(notes),
    )


def _load_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    candidates = [_FENCE.sub("", cleaned)]
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:  # tolera texto antes o después del JSON
        candidates.append(cleaned[start : end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    raise UnreadablePhotoError("The photo could not be read")


def parse_draft(text: str, kind: str) -> tuple[DraftMedication, ...]:
    """Valida y limpia la respuesta del modelo. Lanza UnreadablePhotoError si no hay nada útil."""
    data = _load_json(text)
    items = data.get("medications")
    if data.get("is_medication_document") is not True or not isinstance(items, list):
        raise UnreadablePhotoError("The photo does not look like a prescription or a medication box")
    medications: list[DraftMedication] = []
    seen: set[tuple[str, str | None]] = set()
    for item in items:
        medication = _parse_medication(item, kind)
        if medication is None:
            continue
        key = (medication.name.casefold(), medication.strength)
        if key in seen:
            continue
        seen.add(key)
        medications.append(medication)
        if len(medications) == MAX_MEDICATIONS:
            break
    if not medications:
        raise UnreadablePhotoError("No medication could be read from the photo")
    return tuple(medications)