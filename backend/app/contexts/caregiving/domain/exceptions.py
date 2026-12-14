from app.core.errors import DomainError


class InvalidCareDataError(DomainError):
    """Un dato del vínculo no cumple las reglas del dominio."""


class InvalidInvitationError(DomainError):
    """El código no existe, ya se usó o expiró (no se distingue a propósito)."""


class AlreadyLinkedError(DomainError):
    """El cuidador ya está vinculado con ese paciente."""


class CareLimitReachedError(DomainError):
    """Se alcanzó el máximo de invitaciones pendientes o de cuidadores."""


class CareLinkNotFoundError(DomainError):
    """No hay un vínculo activo entre ese paciente y ese cuidador."""


class TooManyAttemptsError(DomainError):
    """Demasiados códigos incorrectos seguidos."""