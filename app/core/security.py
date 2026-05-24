from app.config import get_settings


def validate_api_key(key: str) -> bool:
    """Return True if the provided key matches the configured API key."""
    settings = get_settings()
    return key == settings.api_key.get_secret_value()
