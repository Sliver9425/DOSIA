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

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"  # Groq retiró los llama-3.x en agosto de 2026
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_timeout_seconds: float = 8.0
    groq_reasoning_effort: str = "low"  # vacío si el modelo elegido no lo admite
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_timeout_seconds: float = 60.0
    llm_circuit_failures: int = 3
    llm_circuit_cooldown_seconds: int = 60

    embedding_model: str = "nomic-embed-text"
    embedding_timeout_seconds: float = 30.0
    rag_top_k: int = 4
    rag_min_similarity: float = 0.55  # ajustar con tus datos reales (ver prueba manual)
    assistant_questions_per_hour: int = 30

    b2_endpoint_url: str = ""  # https://s3.<región>.backblazeb2.com
    b2_region: str = ""
    b2_key_id: str = ""
    b2_application_key: str = ""
    b2_bucket: str = ""
    photo_url_ttl_seconds: int = 300
    photo_max_upload_bytes: int = 8_000_000
    photo_max_per_patient: int = 60
    photo_orphan_days: int = 7
    photo_purge_interval_seconds: int = 21600

    groq_vision_model: str = ""  # vacío = no usar Groq para imágenes (la foto no sale de tu servidor)
    groq_vision_timeout_seconds: float = 20.0
    ollama_vision_model: str = "qwen2.5vl:7b"
    ollama_vision_timeout_seconds: float = 120.0
    prescription_reader_per_hour: int = 10

    push_enabled: bool = True
    expo_access_token: str = ""  # solo si el proyecto de Expo tiene "Enhanced Push Security"
    push_timeout_seconds: float = 10.0
    push_max_tokens_per_user: int = 10

    promotions_enabled: bool = False  # solo demostración: no activar con pacientes reales
    promotions_file: str = "data/promotions_demo.json"
    promotions_max_results: int = 5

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