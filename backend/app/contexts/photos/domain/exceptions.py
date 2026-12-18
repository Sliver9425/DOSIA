from app.core.errors import DomainError


class InvalidImageError(DomainError):
    """El archivo no es una imagen JPEG, PNG o WebP válida, o es demasiado grande en píxeles."""


class PhotoTooLargeError(DomainError):
    """El archivo supera el tamaño máximo permitido."""


class PhotoNotFoundError(DomainError):
    """La foto no existe o no pertenece al paciente."""


class PrescriptionNotFoundError(DomainError):
    """La receta no existe o no pertenece al paciente (mismo código que en recetas)."""


class PhotoLimitReachedError(DomainError):
    """El paciente alcanzó el máximo de fotos."""


class StorageUnavailableError(DomainError):
    """El almacenamiento de fotos no está disponible o no está configurado."""