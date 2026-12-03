from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.security import CurrentUser, Role

router = APIRouter(tags=["auth"])


class MeResponse(BaseModel):
    user_id: UUID
    email: str | None
    role: Role


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Usuario autenticado",
    responses={
        401: {"description": "Token ausente o inválido"},
        403: {"description": "Sin rol asignado"},
    },
)
async def read_me(user: CurrentUser) -> MeResponse:
    return MeResponse(user_id=user.user_id, email=user.email, role=user.role)