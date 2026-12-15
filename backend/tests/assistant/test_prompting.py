import pytest

from app.contexts.assistant.application.prompting import (
    SYSTEM_PROMPT,
    ModelOutputError,
    build_messages,
    parse_model_output,
)
from app.contexts.assistant.domain.knowledge import Severity
from app.contexts.assistant.domain.models import ChatRole
from tests.assistant.fakes import retrieved


def test_the_prompt_contains_rules_numbered_sources_medications_and_the_question() -> None:
    messages = build_messages(
        "¿Puedo tomar ibuprofeno?",
        ["Warfarina 5 mg"],
        [retrieved("Ficha A", Severity.SEVERE), retrieved("Ficha B", Severity.MINOR)],
    )
    system, user = messages
    assert system.role is ChatRole.SYSTEM
    assert system.content == SYSTEM_PROMPT
    assert "Nunca indiques dosis" in system.content
    assert "[1] (gravedad: grave) Ficha A" in user.content
    assert "[2] (gravedad: leve) Ficha B" in user.content
    assert "MEDICAMENTOS DEL PACIENTE: Warfarina 5 mg" in user.content
    assert "PREGUNTA: ¿Puedo tomar ibuprofeno?" in user.content
    assert "no indicados" in build_messages("hola", [], [retrieved()])[1].content


def test_model_output_is_parsed_strictly_but_tolerates_code_fences() -> None:
    assert parse_model_output('{"answer_text": " Hola ", "is_danger_alert": true}') == ("Hola", True)
    fenced = '```json\n{"answer_text": "Hola", "is_danger_alert": false}\n```'
    assert parse_model_output(fenced) == ("Hola", False)

    invalid = (
        "no es json",
        "[]",
        '{"answer_text": "Hola"}',
        '{"answer_text": "Hola", "is_danger_alert": "si"}',
        '{"answer_text": "", "is_danger_alert": false}',
        '{"answer_text": 5, "is_danger_alert": false}',
        '{"answer_text": "' + "x" * 1501 + '", "is_danger_alert": false}',
    )
    for text in invalid:
        with pytest.raises(ModelOutputError):
            parse_model_output(text)