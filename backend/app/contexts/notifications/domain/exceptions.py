from app.core.errors import DomainError


class InvalidPushTokenError(DomainError):
    """El token no tiene el formato de un token de notificaciones de Expo."""