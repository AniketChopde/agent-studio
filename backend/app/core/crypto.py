from cryptography.fernet import Fernet
from app.core.config import settings
import logging

logger = logging.getLogger("agent_studio.crypto")

def _get_fernet() -> Fernet:
    try:
        return Fernet(settings.SECRETS_FERNET_KEY.encode("utf-8"))
    except Exception as e:
        logger.warning(f"Invalid Fernet key in settings, generating a temporary key: {e}")
        key = Fernet.generate_key()
        return Fernet(key)

fernet = _get_fernet()

def encrypt_secret(plain_text: str) -> bytes:
    if not plain_text:
        return b""
    return fernet.encrypt(plain_text.encode("utf-8"))

def decrypt_secret(cipher_bytes: bytes) -> str:
    if not cipher_bytes:
        return ""
    return fernet.decrypt(cipher_bytes).decode("utf-8")
