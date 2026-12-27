import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    """Shared settings loaded from environment variables."""

    ENV_NAME = "base"
    DEBUG = False
    TESTING = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    def __init__(self) -> None:
        load_dotenv(BASE_DIR / ".env", override=False)
        self.SECRET_KEY = os.getenv("SECRET_KEY", "dev-fallback-secret-key")
        # Temporary SQLite URI fallback so SQLAlchemy always has a valid URI before init_app()
        self.SQLALCHEMY_DATABASE_URI = os.getenv(
            "DATABASE_URL",
            "sqlite:///wish_master.db",
        )
        self.SQLALCHEMY_ECHO = _as_bool(os.getenv("SQLALCHEMY_ECHO"), default=False)


class DevelopmentConfig(BaseConfig):
    """Local development settings."""

    ENV_NAME = "development"
    DEBUG = True


class TestingConfig(BaseConfig):
    """Isolated settings for automated pytest runs."""

    ENV_NAME = "testing"
    TESTING = True

    def __init__(self) -> None:
        super().__init__()
        self.SQLALCHEMY_DATABASE_URI = os.getenv(
            "TEST_DATABASE_URL",
            "sqlite:///:memory:",
        )
        self.SQLALCHEMY_ECHO = False


CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
}