from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field

from app.contexts.notifications.domain.models import Platform
from app.contexts.notifications.interfaces.dependencies import (
    PushTokenUseCases,
    get_push_token_use_cases,
)
from app.core.schemas import ErrorResponse
from app.core.security import CurrentUser

router = APIRouter(prefix="/push-tokens", tags=["notifications"])

UseCasesDep = Annotated[PushTokenUseCases, Depends(get_push_token_use_cases)]


class RegisterPushTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(
        description="Token de Expo (`ExponentPushToken[...]`) que obtiene la app con getExpoPushTokenAsync"
    )
    platform: Platform
    device_name: str | None = Field(default=None, description="Opcional, ej. 'Samsung de María'")


@router.put(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Registrar el token de notificaciones de este dispositivo",
    description=(
        "Idempotente: llámalo al iniciar sesión y cuando cambie el token. Si el token estaba "
        "asociado a otro usuario (otra cuenta en el mismo teléfono) pasa al usuario actual. "
        "Máximo 10 dispositivos por usuario: se descartan los más antiguos. Los cuidadores "
        "reciben un aviso cuando un paciente vinculado deja una toma sin registrar."
    ),
    responses={422: {"model": ErrorResponse, "description": "invalid_push_token"}},
)
async def register_push_token(
    body: RegisterPushTokenRequest, user: CurrentUser, use_cases: UseCasesDep
) -> Response:
    await use_cases.register.execute(
        user_id=user.user_id,
        token=body.token,
        platform=body.platform,
        device_name=body.device_name,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Quitar el token de este dispositivo (al cerrar sesión)",
    description="Idempotente. Solo borra tokens del propio usuario.",
)
async def unregister_push_token(
    token: Annotated[str, Query(min_length=1, max_length=200)],
    user: CurrentUser,
    use_cases: UseCasesDep,
) -> Response:
    await use_cases.unregister.execute(user_id=user.user_id, token=token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)