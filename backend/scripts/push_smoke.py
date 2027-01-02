"""Envía una notificación de prueba a un token de Expo.

Uso (desde /backend):  python -m scripts.push_smoke "ExponentPushToken[...]"
El token lo obtiene la app mobile en un dispositivo físico con getExpoPushTokenAsync.
"""

import argparse
import asyncio
import logging


async def run(token: str) -> None:
    from app.contexts.notifications.domain.models import PushMessage, validate_push_token
    from app.contexts.notifications.infrastructure.expo_sender import ExpoPushSender
    from app.core.config import get_settings

    settings = get_settings()
    sender = ExpoPushSender(
        access_token=settings.expo_access_token, timeout=settings.push_timeout_seconds
    )
    message = PushMessage(
        to=validate_push_token(token),
        title="Dosia",
        body="Notificación de prueba del backend.",
        data={"type": "test"},
    )
    [outcome] = await sender.send([message])
    if outcome.delivered:
        print("Expo aceptó el mensaje (revisa que llegue al teléfono).")
    elif outcome.token_is_dead:
        print("Token muerto (DeviceNotRegistered): la app se desinstaló o se revocaron los permisos.")
    else:
        print("Expo NO aceptó el mensaje: revisa la red, el token y los logs.")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Notificación de prueba con Expo Push")
    parser.add_argument("token")
    asyncio.run(run(parser.parse_args().token))


if __name__ == "__main__":
    main()