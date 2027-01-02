import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.contexts.notifications.domain.exceptions import InvalidPushTokenError

_TOKEN = re.compile(r"^(?:Exponent|Expo)PushToken\[[A-Za-z0-9_-]{8,100}\]$")


class Platform(StrEnum):
    IOS = "ios"
    ANDROID = "android"


@dataclass(frozen=True, slots=True)
class PushToken:
    id: UUID
    user_id: UUID
    token: str
    platform: Platform
    device_name: str | None
    created_at: datetime
    last_seen_at: datetime


@dataclass(frozen=True, slots=True)
class PushMessage:
    to: str
    title: str
    body: str
    data: dict[str, str]


@dataclass(frozen=True, slots=True)
class PushOutcome:
    token: str
    delivered: bool  # Expo aceptó el mensaje (no garantiza que llegue al teléfono)
    token_is_dead: bool = False  # DeviceNotRegistered: hay que borrar el token


def validate_push_token(raw: str) -> str:
    token = raw.strip()
    if not _TOKEN.match(token):
        raise InvalidPushTokenError("The value is not a valid Expo push token")
    return token