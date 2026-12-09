from app.core.errors import DomainError


class InvalidValueError(DomainError):
    """Un valor no cumple las reglas de su value object."""


class BusinessRuleViolationError(DomainError):
    """Se intentó una operación que rompe un invariante del agregado."""


class ScheduleConflictError(DomainError):
    """Dos horarios coinciden en hora y en algún día de la semana."""


class ScheduleNotFoundError(DomainError):
    """El horario no pertenece a la receta."""

class PrescriptionNotFoundError(DomainError):
    """La receta no existe o no pertenece al paciente."""


class InvalidOccurrenceError(DomainError):
    """scheduled_for no coincide con ninguna toma real del horario."""


class FutureTimestampError(DomainError):
    """recorded_at está en el futuro más allá de la tolerancia de reloj."""


class IdempotencyConflictError(DomainError):
    """client_event_id ya se usó con un contenido distinto."""


class DoseAlreadyRegisteredError(DomainError):
    """La franja ya tiene un registro con otro client_event_id."""


class DuplicateClientEventError(DomainError):
    """Violación de unicidad de client_event_id (la lanzan los repositorios)."""