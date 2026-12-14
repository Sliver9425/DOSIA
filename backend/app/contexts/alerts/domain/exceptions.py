from app.core.errors import DomainError


class AlertNotFoundError(DomainError):
    """La alerta no existe o no pertenece al paciente."""