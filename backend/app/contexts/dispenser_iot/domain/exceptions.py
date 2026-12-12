from app.core.errors import DomainError


class InvalidDeviceDataError(DomainError):
    """Un dato del dispositivo no cumple las reglas del dominio."""


class DispenserUnavailableError(DomainError):
    """El pastillero no puede dispensar ahora (desconectado, atascado u ocupado)."""


class InvalidStateTransitionError(DomainError):
    """La transición de estado solicitada no es válida desde el estado actual."""


class DeviceNotConnectedError(DomainError):
    """No hay conexión activa con el pastillero, o el envío falló."""

class DispenserNotFoundError(DomainError):
    """El pastillero no existe, fue dado de baja o no pertenece al usuario."""


class DispenserLimitReachedError(DomainError):
    """El propietario alcanzó el máximo de pastilleros activos."""


class DeviceAlreadyRegisteredError(DomainError):
    """El identificador del dispositivo ya está registrado."""


class InvalidDeviceCredentialError(DomainError):
    """Credencial inválida, dispositivo desconocido o dado de baja."""