from app.core.errors import DomainError


class InvalidValueError(DomainError):
    """Un valor no cumple las reglas de su value object."""


class BusinessRuleViolationError(DomainError):
    """Se intentó una operación que rompe un invariante del agregado."""


class ScheduleConflictError(DomainError):
    """Dos horarios coinciden en hora y en algún día de la semana."""


class ScheduleNotFoundError(DomainError):
    """El horario no pertenece a la receta."""