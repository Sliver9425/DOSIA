import hashlib
import secrets

# Sin I, L, O, 0 ni 1: se pueden dictar sin confusión
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 10


def generate_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def format_code(code: str) -> str:
    return f"{code[:5]}-{code[5:]}"


def normalize_code(text: str) -> str:
    """Acepta minúsculas, espacios y guion: 'k7qx2-m9pdt' == 'K7QX2M9PDT'."""
    return "".join(char for char in text.upper() if char.isalnum())


def hash_code(text: str) -> str:
    return hashlib.sha256(normalize_code(text).encode("utf-8")).hexdigest()