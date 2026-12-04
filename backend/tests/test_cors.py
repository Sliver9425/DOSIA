from httpx import AsyncClient


def preflight_headers(origin: str) -> dict[str, str]:
    return {
        "Origin": origin,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }


async def test_cors_preflight_allows_vite_origin(client: AsyncClient) -> None:
    response = await client.options(
        "/api/v1/me", headers=preflight_headers("http://localhost:5173")
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


async def test_cors_preflight_rejects_unknown_origin(client: AsyncClient) -> None:
    response = await client.options(
        "/api/v1/me", headers=preflight_headers("https://evil.example.com")
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers