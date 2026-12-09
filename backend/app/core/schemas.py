from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    """Errores de negocio. Los errores de formato y de autenticación usan `detail` (FastAPI)."""

    error: ErrorBody