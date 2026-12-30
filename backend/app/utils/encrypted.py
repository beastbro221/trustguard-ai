"""Database column that is encrypted at rest (used for authenticator secrets)."""
import base64
import hashlib

from cryptography.fernet import Fernet
from sqlalchemy.types import String, TypeDecorator

from app.config import settings


def _cipher() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"mfa-secret:{settings.SECRET_KEY}".encode()).digest()))


class EncryptedString(TypeDecorator):
    impl = String(255)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else "enc:" + _cipher().encrypt(value.encode()).decode()

    def process_result_value(self, value, dialect):
        if value is None or not value.startswith("enc:"):
            return value                       # row written before encryption
        return _cipher().decrypt(value[4:].encode()).decode()
