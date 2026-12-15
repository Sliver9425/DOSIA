from datetime import UTC, datetime, timedelta

import pytest

from app.contexts.assistant.application.ask_assistant import AskAssistantUseCase
from app.contexts.assistant.application.prompting import (
    DISCLAIMER,
    NO_INFO_TEXT,
    UNAVAILABLE_TEXT,
)
from app.contexts.assistant.domain.exceptions import (
    AssistantQuotaExceededError,
    AssistantUnavailableError,
    EmbeddingUnavailableError,
    InvalidQuestionError,
)
from app.contexts.assistant.domain.knowledge import Severity
from app.core.rate_limit import FailureRateLimiter
from tests.assistant.fakes import FakeCompleter, FakeEmbedder, FakeRepository, retrieved
from tests.dispenser_iot.fakes import MutableClock

T0 = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
QUESTION = "¿Puedo tomar ibuprofeno?"


def make_use_case(
    found=(), completer: FakeCompleter | None = None, embedder: FakeEmbedder | None = None, quota: int = 30
) -> tuple[AskAssistantUseCase, FakeCompleter, FakeEmbedder]:
    completer = completer or FakeCompleter()
    embedder = embedder or FakeEmbedder()
    limiter = FailureRateLimiter(MutableClock(T0), max_failures=quota, window=timedelta(hours=1))
    use_case = AskAssistantUseCase(FakeRepository(found), embedder, completer, limiter)
    return use_case, completer, embedder


async def test_grounded_answer_uses_the_sources_adds_the_disclaimer_and_reports_the_provider() -> None:
    source = retrieved("Warfarina con antiinflamatorios", Severity.MODERATE)
    use_case, completer, embedder = make_use_case([source])

    answer = await use_case.execute("user-1", QUESTION, ["Warfarina 5 mg", "  "])

    assert answer.grounded is True
    assert answer.provider_used == "groq"
    assert answer.is_danger_alert is False
    assert answer.sources == (source,)
    assert answer.answer_text.startswith("Puede aumentar el sangrado.")
    assert DISCLAIMER in answer.answer_text
    assert embedder.queries == [f"{QUESTION} Warfarina 5 mg"]  # los medicamentos vacíos se descartan
    prompt = completer.requests[0].messages[1].content
    assert "Warfarina con antiinflamatorios" in prompt
    assert QUESTION in prompt


async def test_a_severe_source_forces_the_alert_even_if_the_model_says_no() -> None:
    severe = retrieved("Sildenafilo con nitratos", Severity.SEVERE)
    use_case, _, _ = make_use_case([severe])
    answer = await use_case.execute("user-1", QUESTION)
    assert answer.is_danger_alert is True  # el modelo respondió false

    use_case, _, _ = make_use_case([retrieved(severity=Severity.MINOR)])
    assert (await use_case.execute("user-1", QUESTION)).is_danger_alert is False


async def test_without_relevant_sources_or_embeddings_fixed_texts_are_returned_without_ai() -> None:
    weak = retrieved(similarity=0.2)  # por debajo del umbral
    use_case, completer, _ = make_use_case([weak])
    answer = await use_case.execute("user-1", QUESTION)
    assert (answer.answer_text, answer.provider_used, answer.grounded) == (NO_INFO_TEXT, "none", False)
    assert completer.requests == []

    use_case, completer, _ = make_use_case(
        [retrieved()], embedder=FakeEmbedder(EmbeddingUnavailableError("down"))
    )
    answer = await use_case.execute("user-1", QUESTION)
    assert (answer.answer_text, answer.provider_used, answer.grounded) == (UNAVAILABLE_TEXT, "none", False)
    assert completer.requests == []


async def test_if_the_ai_is_down_or_answers_garbage_the_sources_are_shown_directly() -> None:
    severe = retrieved("Sildenafilo con nitratos", Severity.SEVERE)
    for completer in (
        FakeCompleter(error=AssistantUnavailableError("both down")),
        FakeCompleter(text="esto no es JSON"),
    ):
        use_case, _, _ = make_use_case([severe], completer=completer)
        answer = await use_case.execute("user-1", QUESTION)
        assert answer.provider_used == "none"
        assert answer.grounded is True
        assert answer.is_danger_alert is True
        assert "Sildenafilo con nitratos" in answer.answer_text
        assert DISCLAIMER in answer.answer_text


async def test_questions_are_validated_and_limited_per_user() -> None:
    use_case, _, _ = make_use_case([retrieved()], quota=2)
    for bad in ("", "  ", "ab", "x" * 501):
        with pytest.raises(InvalidQuestionError):
            await use_case.execute("user-bad", bad)

    use_case, _, _ = make_use_case([retrieved()], quota=2)
    await use_case.execute("user-1", QUESTION)
    await use_case.execute("user-1", QUESTION)
    with pytest.raises(AssistantQuotaExceededError):
        await use_case.execute("user-1", QUESTION)
    await use_case.execute("user-2", QUESTION)  # la cuota es por usuario