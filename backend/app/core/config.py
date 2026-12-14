from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Dosia API"
    environment: str = "development"
    database_url: str

    supabase_url: str = ""
    supabase_jwt_secret: str = ""  # solo proyectos con Legacy JWT Secret (HS256)
    supabase_jwt_audience: str = "authenticated"

    background_tasks_enabled: bool = True
    telemetry_retention_days: int = 14
    telemetry_purge_interval_seconds: int = 3600
    missed_check_interval_seconds: int = 300

    cors_origins: list[str] = [
        "http://localhost:5173",  # gemelo digital (Vite)
        "http://127.0.0.1:5173",
        "http://localhost:8081",  # Expo Web (Metro)
        "http://localhost:19006",  # Expo Web (legacy)
    ]

    @property
    def supabase_issuer(self) -> str | None:
        if not self.supabase_url:
            return None
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def supabase_jwks_url(self) -> str | None:
        issuer = self.supabase_issuer
        return f"{issuer}/.well-known/jwks.json" if issuer else None


@lru_cache
def get_settings() -> Settings:
    return Settings()