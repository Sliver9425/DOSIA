from app.core.errors import DomainError


class InvalidDeviceDataError(DomainError):
    """Un dato del dispositivo no cumple las reglas del dominio."""


class DispenserUnavailableError(DomainError):
    """El pastillero no puede dispensar ahora (desconectado, atascado u ocupado)."""


class InvalidStateTransitionError(DomainError):
    """La transición de estado solicitada no es válida desde el estado actual."""


class DeviceNotConnectedError(DomainError):
    """No hay conexión activa con el pastillero, o el envío falló."""