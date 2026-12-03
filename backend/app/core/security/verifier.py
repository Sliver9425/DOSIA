from typing import Any

import jwt
from jwt import PyJWKClient


class TokenVerificationError(Exception):
    """Token inválido, expirado o que incumple la política de seguridad."""


class SupabaseTokenVerifier:
    _ASYMMETRIC_ALGS = ("ES256", "RS256")

    def __init__(
        self,
        *,
        jwks_url: str | None,
        hs256_secret: str | None,
        audience: str,
        issuer: str | None,
    ) -> None:
        self._hs256_secret = hs256_secret
        self._audience = audience
        self._issuer = issuer
        self._jwks_client = (
            PyJWKClient(jwks_url, cache_keys=True, lifespan=600) if jwks_url else None
        )

    def verify(self, token: str) -> dict[str, Any]:
        try:
            alg = jwt.get_unverified_header(token).get("alg")
            key: Any
            if alg == "HS256" and self._hs256_secret:
                key = self._hs256_secret
            elif alg in self._ASYMMETRIC_ALGS and self._jwks_client:
                key = self._jwks_client.get_signing_key_from_jwt(token).key
            else:
                raise TokenVerificationError(f"Unsupported or unconfigured algorithm: {alg}")
            return jwt.decode(
                token,
                key,
                algorithms=[alg],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenVerificationError(str(exc)) from exc