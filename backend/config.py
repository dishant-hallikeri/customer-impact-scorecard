import os
import base64
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


def _load_private_key():
    """Load RSA private key from file path or base64-encoded env var."""
    # Option 1: Base64-encoded key in SNOWFLAKE_PRIVATE_KEY_B64 or SNOWFLAKE_KEY
    key_b64 = os.getenv("SNOWFLAKE_PRIVATE_KEY_B64") or os.getenv("SNOWFLAKE_KEY", "")
    if key_b64 and not key_b64.startswith("/"):
        # Strip any non-ASCII chars (invisible unicode from editors)
        key_b64 = key_b64.encode("ascii", errors="ignore").decode("ascii").strip()
        key_bytes = base64.b64decode(key_b64)
        return serialization.load_pem_private_key(key_bytes, password=None)

    # Option 2: File path (for local dev)
    key_path = os.getenv("SNOWFLAKE_KEY", "")
    if key_path and key_path.startswith("/") and os.path.exists(key_path):
        with open(key_path, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)

    return None


_private_key = _load_private_key()

SNOWFLAKE_CONFIG = {
    "account": os.getenv("SNOWFLAKE_ACCOUNT"),
    "user": os.getenv("SNOWFLAKE_USER"),
    "warehouse": os.getenv("SNOWFLAKE_WAREHOUSE"),
    "database": os.getenv("SNOWFLAKE_DATABASE"),
    "role": os.getenv("SNOWFLAKE_ROLE"),
}

# Use key-pair auth if available, otherwise fall back to password
if _private_key:
    SNOWFLAKE_CONFIG["private_key"] = _private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
else:
    SNOWFLAKE_CONFIG["password"] = os.getenv("SNOWFLAKE_PASSWORD")
