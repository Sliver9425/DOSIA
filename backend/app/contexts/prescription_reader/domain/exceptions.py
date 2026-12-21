from app.core.errors import DomainError


class ConsentRequiredError(DomainError):
    """La persona debe aceptar que la foto sea analizada por IA."""


class PhotoNotFoundError(DomainError):
    """La foto no existe o no pertenece al paciente (mismo código que en fotos)."""


class UnreadablePhotoError(DomainError):
    """La foto no se pudo leer como receta o caja de medicamento."""


class DraftUnavailableError(DomainError):
    """Ningún proveedor de IA pudo leer la foto."""


class DraftQuotaExceededError(DomainError):
    """El usuario superó el máximo de lecturas por hora."""