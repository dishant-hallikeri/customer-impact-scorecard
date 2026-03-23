import os
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

# Load RSA private key if path is provided
_key_path = os.getenv("SNOWFLAKE_KEY")
_private_key = None
if _key_path and os.path.exists(_key_path):
    with open(_key_path, "rb") as f:
        _private_key = serialization.load_pem_private_key(f.read(), password=None)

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
