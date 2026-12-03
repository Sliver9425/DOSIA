from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI
from httpx import AsyncClient

from app.core.security import AuthenticatedUser, Role, require_roles

TokenFactory = Callable[..., str]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_me_without_token_returns_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_with_invalid_signature_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(secret="another-secret-another-secret-another-1")
    response = await client.get("/api/v1/me", headers=bearer(token))
    assert response.status_code == 401


async def test_me_with_expired_token_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    response = await client.get("/api/v1/me", headers=bearer(make_token(exp_delta=-10)))
    assert response.status_code == 401


async def test_me_with_wrong_audience_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    response = await client.get("/api/v1/me", headers=bearer(make_token(aud="other")))
    assert response.status_code == 401


async def test_me_with_unsupported_algorithm_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    response = await client.get("/api/v1/me", headers=bearer(make_token(alg="HS512")))
    assert response.status_code == 401


async def test_me_returns_patient_profile(client: AsyncClient, make_token: TokenFactory) -> None:
    response = await client.get("/api/v1/me", headers=bearer(make_token(role="patient")))
    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "patient"
    assert body["email"] == "paciente@test.com"


async def test_me_without_assigned_role_returns_403(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    response = await client.get("/api/v1/me", headers=bearer(make_token(with_role=False)))
    assert response.status_code == 403


async def test_require_roles_allows_matching_role_and_blocks_others(
    fastapi_app: FastAPI, client: AsyncClient, make_token: TokenFactory
) -> None:
    CaregiverUser = Annotated[AuthenticatedUser, Depends(require_roles(Role.CAREGIVER))]

    async def caregiver_only(user: CaregiverUser) -> dict[str, str]:
        return {"role": user.role.value}

    fastapi_app.add_api_route("/_test/caregiver-only", caregiver_only)

    blocked = await client.get("/_test/caregiver-only", headers=bearer(make_token(role="patient")))
    allowed = await client.get(
        "/_test/caregiver-only", headers=bearer(make_token(role="caregiver"))
    )
    assert blocked.status_code == 403
    assert allowed.status_code == 200