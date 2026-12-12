import hashlib
import hmac
import secrets

CREDENTIAL_PREFIX = "dsk_"  # facilita detectar la credencial en escáneres de secretos


def generate_credential() -> str:
    return CREDENTIAL_PREFIX + secrets.token_urlsafe(32)


def hash_credential(credential: str) -> str:
    # SHA-256 basta: la credencial es un secreto aleatorio de 256 bits, no una contraseña humana
    return hashlib.sha256(credential.encode("utf-8")).hexdigest()


def credential_matches(credential: str, credential_hash: str) -> bool:
    return hmac.compare_digest(hash_credential(credential), credential_hash)