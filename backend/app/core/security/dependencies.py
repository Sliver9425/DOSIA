from collections.abc import Awaitable, Callable
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.security.models import AuthenticatedUser, Role
from app.core.security.verifier import SupabaseTokenVerifier, TokenVerificationError

bearer_scheme = HTTPBearer(auto_error=False, description="JWT de Supabase Auth")


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache
def get_token_verifier() -> SupabaseTokenVerifier:
    settings = get_settings()
    return SupabaseTokenVerifier(
        jwks_url=settings.supabase_jwks_url,
        hs256_secret=settings.supabase_jwt_secret or None,
        audience=settings.supabase_jwt_audience,
        issuer=settings.supabase_issuer,
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[SupabaseTokenVerifier, Depends(get_token_verifier)],
) -> AuthenticatedUser:
    if credentials is None:
        raise _unauthorized()
    try:
        # PyJWKClient usa I/O bloqueante: se ejecuta fuera del event loop
        claims = await run_in_threadpool(verifier.verify, credentials.credentials)
        user_id = UUID(claims["sub"])
    except (TokenVerificationError, KeyError, ValueError) as exc:
        raise _unauthorized() from exc

    app_metadata = claims.get("app_metadata")
    raw_role = app_metadata.get("role") if isinstance(app_metadata, dict) else None
    try:
        role = Role(raw_role)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No valid role assigned to this account",
        ) from exc

    return AuthenticatedUser(user_id=user_id, email=claims.get("email"), role=role)


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]


def require_roles(*allowed: Role) -> Callable[..., Awaitable[AuthenticatedUser]]:
    async def checker(user: CurrentUser) -> AuthenticatedUser:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
            )
        return user

    return checker


PatientUser = Annotated[AuthenticatedUser, Depends(require_roles(Role.PATIENT))]
CaregiverUser = Annotated[AuthenticatedUser, Depends(require_roles(Role.CAREGIVER))]


def ensure_own_patient(patient_id: UUID, user: AuthenticatedUser) -> None:
    if patient_id != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another patient's data"
        )