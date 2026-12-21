import json
from datetime import time
from typing import Any

import pytest

from app.contexts.prescription_reader.application.draft_parsing import ALL_DAYS, parse_draft
from app.contexts.prescription_reader.domain.exceptions import UnreadablePhotoError
from app.contexts.prescription_reader.domain.models import Confidence


def med(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "name": "Losartán",
        "strength": "50 mg",
        "pills_per_dose": 1,
        "times_per_day": None,
        "times": ["08:00", "20:00"],
        "days_of_week": None,
        "duration_days": 30,
        "confidence": "high",
    }
    return base | overrides


def doc(*medications: Any, is_doc: bool = True) -> dict[str, Any]:
    return {"is_medication_document": is_doc, "medications": list(medications)}


def parse(payload: dict[str, Any], kind: str = "prescription") -> tuple:
    return parse_draft(json.dumps(payload), kind)


def test_a_clean_answer_becomes_a_draft_even_with_fences_or_surrounding_text() -> None:
    [m] = parse(doc(med()))
    assert (m.name, m.strength, m.pills) == ("Losartán", "50 mg", 1)
    assert m.times == (time(8, 0), time(20, 0))
    assert m.days == ALL_DAYS
    assert m.duration_days == 30
    assert m.confidence is Confidence.HIGH
    assert m.notes == ()

    wrapped = f"Claro, aquí está:\n```json\n{json.dumps(doc(med()))}\n```\nEspero que sirva."
    assert parse_draft(wrapped, "prescription") == (m,)


def test_missing_data_is_proposed_with_notes_and_lower_confidence() -> None:
    [m] = parse(doc(med(times=[], times_per_day=3, pills_per_dose=None)))
    assert m.pills == 1
    assert m.times == (time(8, 0), time(14, 0), time(20, 0))
    assert len(m.notes) == 2
    assert m.confidence is Confidence.MEDIUM  # "high" baja porque hay datos supuestos

    [bare] = parse(doc(med(times=[], times_per_day=None)))
    assert bare.times == ()
    assert "horarios" in bare.notes[0]


def test_every_field_is_sanitized() -> None:
    dirty = med(
        name="  Losartán\x00  \n potásico ",
        strength="x" * 50,
        pills_per_dose=0,
        times=["25:00", "8:30", "08:30", "abc"],
        days_of_week=[6, "x", 2],
        duration_days=9999,
        confidence="seguro",
    )
    [m] = parse(doc(dirty))
    assert m.name == "Losartán potásico"
    assert m.strength is None
    assert m.pills == 1
    assert m.times == (time(8, 30),)
    assert m.days == ALL_DAYS
    assert m.duration_days is None
    assert m.confidence is Confidence.LOW  # una confianza inválida cuenta como baja
    assert len(m.notes) == 3  # cantidad, horas descartadas y días dudosos


def test_box_photos_return_only_name_and_strength_and_duplicates_are_removed() -> None:
    [m] = parse(doc(med(pills_per_dose=3, times=["08:00"], duration_days=5)), "box")
    assert (m.name, m.strength, m.pills, m.times, m.duration_days, m.notes) == (
        "Losartán", "50 mg", None, (), None, (),
    )

    twins = doc(med(), med(name="LOSARTÁN"), med(name="Metformina", strength="850 mg"))
    assert [x.name for x in parse(twins)] == ["Losartán", "Metformina"]

    many = doc(*[med(name=f"Medicamento {i}") for i in range(20)])
    assert len(parse(many)) == 12

    [with_days] = parse(doc(med(days_of_week=[6, 0, 2.0])))
    assert with_days.days == (0, 2, 6)


def test_unreadable_answers_are_rejected() -> None:
    invalid = (
        "",
        "no puedo leer la imagen",
        "[]",
        "{}",
        json.dumps(doc(med(), is_doc=False)),
        json.dumps(doc()),
        json.dumps({"is_medication_document": True, "medications": "x"}),
        json.dumps(doc({"name": ""}, "texto", None)),
    )
    for text in invalid:
        with pytest.raises(UnreadablePhotoError):
            parse_draft(text, "prescription")