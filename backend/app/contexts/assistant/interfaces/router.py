from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.contexts.assistant.application.ask_assistant import (
    MAX_MEDICATION_CHARS,
    MAX_MEDICATIONS,
    MAX_QUESTION_CHARS,
    MIN_QUESTION_CHARS,
    AskAssistantUseCase,
)
from app.contexts.assistant.domain.knowledge import AssistantAnswer, Severity
from app.contexts.assistant.interfaces.dependencies import get_ask_use_case
from app.core.schemas import ErrorResponse
from app.core.security import CurrentUser

router = APIRouter(prefix="/assistant", tags=["assistant"])

AskDep = Annotated[AskAssistantUseCase, Depends(get_ask_use_case)]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=MIN_QUESTION_CHARS, max_length=MAX_QUESTION_CHARS)
    medications: list[str] = Field(
        default_factory=list,
        max_length=MAX_MEDICATIONS,
        description="Nombres de los medicamentos del paciente. Opcional: la app decide si los comparte",
    )


class SourceResponse(BaseModel):
    id: UUID
    title: str
    severity: Severity
    source: str


class AskResponse(BaseModel):
    answer_text: str
    is_danger_alert: bool
    provider_used: str = Field(description='"groq", "ollama" o "none" (texto fijo o de las fichas)')
    grounded: bool = Field(description="True si la respuesta se apoya en la base de conocimiento")
    sources: list[SourceResponse]

    @classmethod
    def from_domain(cls, answer: AssistantAnswer) -> Self:
        return cls(
            answer_text=answer.answer_text,
            is_danger_alert=answer.is_danger_alert,
            provider_used=answer.provider_used,
            grounded=answer.grounded,
            sources=[
                SourceResponse(id=d.id, title=d.title, severity=d.severity, source=d.source)
                for d in answer.sources
            ],
        )


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Preguntar al asistente sobre medicamentos",
    description=(
        "Respuesta en lenguaje sencillo apoyada en una base de interacciones medicamentosas. "
        "Disponible para pacientes y cuidadores. Máximo 30 preguntas por hora."
    ),
    responses={429: {"model": ErrorResponse, "description": "assistant_quota_exceeded"}},
)
async def ask(body: AskRequest, user: CurrentUser, use_case: AskDep) -> AskResponse:
    medications = [name[:MAX_MEDICATION_CHARS] for name in body.medications]
    answer = await use_case.execute(str(user.user_id), body.question, medications)
    return AskResponse.from_domain(answer)