import os

from dotenv import load_dotenv
from flask import Flask

from app.config import BASE_DIR, CONFIG_MAP
from app.extensions import db, migrate


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for Wish Master."""
    load_dotenv(BASE_DIR / ".env", override=False)

    selected_config = (config_name or os.getenv("FLASK_CONFIG") or "development").lower()
    config_cls = CONFIG_MAP.get(selected_config)
    if config_cls is None:
        valid = ", ".join(sorted(CONFIG_MAP))
        raise ValueError(
            f"Unknown config_name '{selected_config}'. Expected one of: {valid}"
        )

    app = Flask(__name__)
    # Loads SECRET_KEY and SQLALCHEMY_DATABASE_URI before binding SQLAlchemy
    app.config.from_object(config_cls())

    db.init_app(app)
    migrate.init_app(app, db)

    # Import models package so Flask-Migrate / Alembic detects every model
    from app import models  # noqa: F401
    from app.blueprints.auth import auth_bp
    from app.blueprints.wishlist import wishlist_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(wishlist_bp)

    return app